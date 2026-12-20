"""Fresh-process integrated live train segment worker."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
import shutil
import sys
from os import getpid
from pathlib import Path
from time import perf_counter, process_time, time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.auth_seal import verify_authorization_digest  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter  # noqa: E402
from cardx.h2.contracts import ArmSpec, Lifecycle, ReplayRegime, TaskMode  # noqa: E402
from cardx.h2.registry import admit_search  # noqa: E402
from cardx.h2.source import bind_campaign_donor  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.recording import checkpoint_link  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, _disk_bytes, memory_bytes  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

MIN_AVAIL_RAM_GIB = 3
MIN_DISK_GIB = 50


class WallGuard:
    def __init__(self, started_wall: float, authorization: dict, run_root: Path):
        self.started_wall = started_wall
        self.wall_ceiling = float(authorization["wall_ceiling_seconds"])
        self.cpu_ceiling = float(authorization["cpu_ceiling_seconds"])
        self.min_ram = int(authorization["min_available_ram_bytes"])
        self.max_rss = int(authorization["peak_process_tree_ram_bytes"])
        self.min_disk = int(authorization["min_free_disk_bytes"])
        self.expiry = float(authorization["expires_epoch_seconds"])
        self.run_root = run_root
        self.campaign_disk_root = run_root.parent if authorization.get("xai_generation_child") else run_root
        self.peak_rss = 0
        self.minimum_available_ram = None
        self.disk_ceiling = int(authorization["max_additional_disk_bytes"])
        self.last_disk_check = 0.0
        self.peak_disk = 0
        journal_path = run_root / "budget" / "attempts.jsonl"
        if journal_path.exists():
            snapshot = BudgetJournal(run_root / "budget", authorization["interaction_limits"], create=False,
                                     sealed_authorization=authorization).snapshot()
            if snapshot["unknown_reserved"] or any(
                row["status"] != "complete" or row.get("cpu_seconds") is None
                for row in snapshot["settlements"].values()
            ):
                raise BudgetExceeded("Prior worker consumption is unresolved")
            self.wall_ceiling -= snapshot["wall_seconds"]
            self.cpu_ceiling -= sum(row["cpu_seconds"] for row in snapshot["settlements"].values())

    def __call__(self, *args, **kwargs):
        if time() >= self.expiry:
            raise BudgetExceeded("Campaign grant expired")
        elapsed = perf_counter() - self.started_wall
        if elapsed > self.wall_ceiling:
            raise BudgetExceeded(f"Wall ceiling exceeded: {elapsed:.1f}s")
        if process_time() > self.cpu_ceiling:
            raise BudgetExceeded("Campaign CPU allowance exhausted")
        avail, working, peak = memory_bytes()
        if avail is not None:
            self.minimum_available_ram = (
                avail if self.minimum_available_ram is None else min(avail, self.minimum_available_ram)
            )
        rss = process_tree_rss_bytes() or working or 0
        self.peak_rss = max(self.peak_rss, int(rss or 0), int(peak or 0))
        if avail is None or avail < self.min_ram:
            raise BudgetExceeded("Available RAM below minimum")
        if not rss or self.peak_rss > self.max_rss:
            raise BudgetExceeded("Process RSS exceeded ceiling")
        if shutil.disk_usage(self.run_root).free < self.min_disk:
            raise BudgetExceeded("Free disk below authorization floor")
        now = perf_counter()
        if now - self.last_disk_check >= 5:
            self.check_disk()

    def check_disk(self):
        used = _disk_bytes(self.campaign_disk_root)
        self.last_disk_check = perf_counter()
        self.peak_disk = max(self.peak_disk, used)
        if used > self.disk_ceiling:
            raise BudgetExceeded("Campaign disk allowance exhausted")

    def receipt(self):
        return {"minimum_sampled_available_ram_bytes": self.minimum_available_ram,
                "peak_sampled_process_tree_rss_bytes": self.peak_rss,
                "peak_sampled_artifact_bytes": self.peak_disk}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--target", type=int, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--search-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--train-budget", type=int, required=True)
    parser.add_argument("--recon-budget", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--preflight-admission-only",
        action="store_true",
        help="Verify authorization/donor/H4 binding then exit without simulator work",
    )
    args = parser.parse_args(argv)

    started = perf_counter()
    cpu_started = process_time()
    auth = json.loads(args.authorization.read_text(encoding="utf-8"))
    verify_authorization_digest(auth)
    if auth.get("fixture_only") is True and not args.preflight_admission_only:
        raise SystemExit("offline fixture cannot authorize live training")
    mode = auth.get("execution_mode")
    if mode not in ("LIVE_SMOKE", "LIVE_SCIENTIFIC_PILOT"):
        raise SystemExit("worker requires LIVE_SMOKE or LIVE_SCIENTIFIC_PILOT authorization")
    if auth.get("scope") != "H2_LIVE_OR_SMOKE":
        raise SystemExit("worker requires scope=H2_LIVE_OR_SMOKE")
    if auth.get("authorized") is not True:
        raise SystemExit("worker requires authorized=true")
    if auth.get("live_execution_enabled") is not True:
        raise SystemExit("worker requires live_execution_enabled=true")
    if auth.get("h4_qualification") != "H4_LIVE_ENGINEERING_QUALIFICATION":
        raise SystemExit("worker requires h4_qualification=H4_LIVE_ENGINEERING_QUALIFICATION")
    if auth.get("allow_physical_operation_retries") is True:
        raise SystemExit("worker refuses allow_physical_operation_retries")
    if int(auth.get("provider_calls") if auth.get("provider_calls") is not None else 0) != 0:
        raise SystemExit("worker requires provider_calls=0")

    if not args.preflight_admission_only:
        from cardx.integrated.live_driver import claim_worker_dispatch, require_gen1_worker_launch

        require_gen1_worker_launch(auth, args.run_root)
        claim_worker_dispatch(args.run_root, args.attempt_id, {
            "candidate_id": args.candidate_id, "step": args.target,
        }, {
            "train_probe": args.train_budget, "development": 0, "reconstruction": args.recon_budget,
        })
        avail, _, _ = memory_bytes()
        if avail is not None and avail < int(auth.get("min_available_ram_bytes") or (MIN_AVAIL_RAM_GIB << 30)):
            raise SystemExit(f"INSUFFICIENT_AVAILABLE_RAM:{avail}")
        if shutil.disk_usage(ROOT).free < int(auth.get("min_free_disk_bytes") or (MIN_DISK_GIB << 30)):
            raise SystemExit("INSUFFICIENT_DISK")

    donor = bind_campaign_donor(auth.get("donor") or {}, verify_filesystem=True,
                                smoke_digest=auth.get("h15_qualification_parent"))
    arms = []
    for cid, cfg in auth["candidate_configs"].items():
        scen = cfg["scenario"]
        arms.append(
            ArmSpec(
                cid,
                cfg["reward_id"],
                cfg["reward_sha256"],
                f"L_{cid}",
                len(arms),
                int(scen["network_seed"]),
                int(scen["learner_seed"]),
                int(scen["train_env_seed"]),
                regime=ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.5,
                donor_digest=donor.donor_digest,
            )
        )
    # Worker admission uses a non-Thin policy; Thin decisions stay in the orchestrator.
    state = admit_search(
        search_id=args.search_id,
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=arms,
        donor=donor,
        live_execution_enabled=False,
    )
    state.live_execution_enabled = True
    cand = args.candidate_id
    if cand not in state.arms:
        raise SystemExit(f"unknown candidate {cand}")

    repo_root = Path(auth["donor"]["evidence_repo_root"]) if auth.get("xai_generation_child") else ROOT
    adapter = LiveExecutionAdapter(
        state,
        args.run_root,
        LiveAdapterConfig(authorization_path=args.authorization, require_live_flag=True, repo_root=repo_root),
    )
    # Fail-closed admission through the same adapter contract used for live dispatch.
    adapter._require_authorization(preflight_only=args.preflight_admission_only)

    if args.preflight_admission_only:
        by = (auth.get("modular_by_candidate") or {}).get(cand) or {}
        write_json(
            args.receipt,
            {
                "ok": True,
                "preflight_admission_only": True,
                "execution_mode": mode,
                "candidate_id": cand,
                "donor_digest": donor.donor_digest,
                "reward_id": auth["candidate_configs"][cand]["reward_id"],
                "reward_sha256": auth["candidate_configs"][cand]["reward_sha256"],
                "modular_spec_sha256": by.get("spec_sha256"),
                "h4_qualification": auth.get("h4_qualification"),
                "simulator_interactions": 0,
            },
        )
        print(json.dumps({"ok": True, "preflight_admission_only": True, "candidate_id": cand}, indent=2))
        return 0

    binding = adapter.register_binding(cand, authorization_id=str(auth.get("authorization_id") or "unknown"))
    if args.resume:
        candidate_root = args.run_root / "candidates" / cand
        stored = read_json(candidate_root / "h2_binding.json")
        _, cursor = checkpoint_link(candidate_root)
        age = cursor["step"]
        expected = replace(binding, absolute_committed_fidelity=age)
        if not 0 < age < args.target or stored != expected.as_dict():
            raise SystemExit("restore binding disagrees with the authorized arm or checkpoint cursor")
        state.arms[cand].age = age
        state.arms[cand].paused = True
        state.arms[cand].lifecycle = Lifecycle.PAUSED
        adapter.bindings[cand] = expected
        adapter.restore_candidate(cand, expected=expected)

    limits = dict(auth["interaction_limits"])
    journal_path = args.run_root / "budget" / "attempts.jsonl"
    create_journal = not (journal_path.is_file() and journal_path.stat().st_size > 0)
    journal = BudgetJournal(
        args.run_root / "budget",
        limits,
        create=create_journal,
        sealed_authorization=auth,
    )
    guard = WallGuard(started, auth, args.run_root)
    guard()
    attempt_id = str(args.attempt_id)
    snap = journal.snapshot()
    # No automatic physical retries. Dispatcher may recover a complete receipt only.
    if attempt_id in snap.get("settlements", {}) or attempt_id in snap.get("unknown_reserved", {}):
        raise SystemExit(
            f"attempt already present in journal (no automatic physical retry): {attempt_id}"
        )
    if not bool(auth.get("allow_physical_operation_retries")):
        # Explicitly refuse -rN style re-execution even if caller rewrites attempt_id.
        suffix = attempt_id.rsplit("-", 1)[-1]
        if suffix.startswith("r") and suffix[1:].isdigit():
            base = attempt_id.rsplit("-", 1)[0]
            if base in snap.get("settlements", {}) or base in snap.get("unknown_reserved", {}):
                raise SystemExit(
                    f"physical retry suffix refused without allow_physical_operation_retries: {attempt_id}"
                )
    with deterministic_cpu(1):
        with journal.reserve(
            attempt_id,
            maxima={
                "train_probe": int(args.train_budget),
                "development": 0,
                "reconstruction": args.recon_budget,
            },
            metadata={
                "purpose": "integrated_live_smoke_train",
                "segment": attempt_id,
                "candidate": cand,
                "target": args.target,
                "authorization_id": auth.get("authorization_id"),
            },
            scratch=args.run_root,
            runtime_guard=guard,
            startup_wall=perf_counter() - started,
            startup_cpu=process_time() - cpu_started,
            durable_progress=True,
        ) as attempt:
            result = adapter.train_until(cand, int(args.target))
            adapter.pause_active(f"{cand}_segment_complete")
            directory, cursor = checkpoint_link(args.run_root / "candidates" / cand)
            step = int(result["result"]["step"])
            if cursor["step"] != step or step != args.target:
                raise ValueError("Trainer finished without the requested checkpoint")
            guard()
            guard.check_disk()
            receipt = {
                "pid": getpid(),
                "candidate_id": cand, "step": step,
                "train_charged": attempt.used["train_probe"],
                "train_committed": attempt.committed["train_probe"],
                "recon_charged": attempt.used["reconstruction"],
                "checkpoint_directory": str(directory),
                "checkpoint_digest": file_sha256(directory / "checkpoint.json"),
                "shared_manifest_sha256": file_sha256(directory / "shared_checkpoint_complete.json"),
                "updates": int(result["result"].get("updates") or 0),
                "peak_rss_bytes": guard.peak_rss, "disk_bytes": guard.peak_disk, "resume": args.resume,
                "attempt_id": attempt_id, "execution_mode": mode,
            }
            write_json(args.receipt, receipt)
            attempt.receipt_sha256 = file_sha256(args.receipt)
    print(json.dumps({"ok": True, "step": step, "candidate_id": cand}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
