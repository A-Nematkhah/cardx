"""Fresh-process integrated live train segment worker."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.auth_seal import verify_authorization_digest  # noqa: E402
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter, SharedBindingIdentity  # noqa: E402
from cardx.h2.contracts import ArmSpec, Lifecycle, ReplayRegime, TaskMode  # noqa: E402
from cardx.h2.registry import admit_search  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.integrated.campaign_ledger import conservative_reconstruction_budget  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

MIN_AVAIL_RAM_GIB = 3
PEAK_RAM_GIB = 8
MIN_DISK_GIB = 50


class WallGuard:
    def __init__(self, started_wall: float, wall_ceiling: float):
        self.started_wall = started_wall
        self.wall_ceiling = wall_ceiling
        self.peak_rss = 0

    def __call__(self, *args, **kwargs):
        elapsed = perf_counter() - self.started_wall
        if elapsed > self.wall_ceiling:
            raise BudgetExceeded(f"Wall ceiling exceeded: {elapsed:.1f}s")
        avail, working, peak = memory_bytes()
        rss = process_tree_rss_bytes() or working or 0
        self.peak_rss = max(self.peak_rss, int(rss or 0), int(peak or 0))
        if avail is not None and avail < MIN_AVAIL_RAM_GIB << 30:
            raise BudgetExceeded("Available RAM below minimum")
        if working is not None and working >= PEAK_RAM_GIB << 30:
            raise BudgetExceeded("Process RSS exceeded ceiling")
        if shutil.disk_usage(ROOT).free < MIN_DISK_GIB << 30:
            raise BudgetExceeded("Free disk below 50 GiB")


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
        from cardx.integrated.live_driver import require_gen1_worker_launch

        require_gen1_worker_launch(auth, args.run_root)
        avail, _, _ = memory_bytes()
        if avail is not None and avail < int(auth.get("min_available_ram_bytes") or (MIN_AVAIL_RAM_GIB << 30)):
            raise SystemExit(f"INSUFFICIENT_AVAILABLE_RAM:{avail}")
        if shutil.disk_usage(ROOT).free < int(auth.get("min_free_disk_bytes") or (MIN_DISK_GIB << 30)):
            raise SystemExit("INSUFFICIENT_DISK")

    donor = bind_existing_frozen_donor(
        path=str((auth.get("donor") or {}).get("path") or "runs/rq2/scout/attempt-fresh-postfrq/transitions"),
        expected_digest=str(
            (auth.get("donor") or {}).get("expected_digest")
            or "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
        ),
        verify_filesystem=True,
    )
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

    adapter = LiveExecutionAdapter(
        state,
        args.run_root,
        LiveAdapterConfig(authorization_path=args.authorization, require_live_flag=True, repo_root=ROOT),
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

    adapter.register_binding(cand, authorization_id=str(auth.get("authorization_id") or "unknown"))
    if args.resume:
        bind_path = args.run_root / "candidates" / cand / "h2_binding.json"
        stored = read_json(bind_path)
        age = int(stored.get("absolute_committed_fidelity") or 0)
        state.arms[cand].age = age
        state.arms[cand].paused = True
        state.arms[cand].lifecycle = Lifecycle.PAUSED
        expected = SharedBindingIdentity(**{**stored, "absolute_committed_fidelity": age})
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
    guard = WallGuard(started, float(auth.get("wall_ceiling_seconds") or 7200))
    t0 = perf_counter()
    prior = int(state.arms[cand].age)
    # Prefix reconstruction is bounded by episode length — never by training age.
    remaining_recon = int(journal.snapshot()["remaining"]["reconstruction"])
    episode_bound = int(auth.get("episode_max_steps") or 200)
    recon_need = int(args.recon_budget)
    if args.resume:
        recon_need = max(
            recon_need,
            conservative_reconstruction_budget(
                resume=True,
                episode_max_steps=episode_bound,
                remaining_reconstruction=remaining_recon,
            ),
        )
        recon_need = min(recon_need, remaining_recon)
    attempt_id = str(args.attempt_id)
    snap = journal.snapshot()
    # No automatic physical retries. Dispatcher may recover a complete receipt only.
    if attempt_id in snap.get("settlements", {}) or attempt_id in snap.get("unknown_reserved", {}):
        prior = snap.get("settlements", {}).get(attempt_id)
        if prior is not None and prior.get("status") == "complete" and Path(args.receipt).is_file():
            print(json.dumps({"ok": True, "recovered_receipt": True, "attempt_id": attempt_id}, indent=2))
            return 0
        raise SystemExit(
            f"attempt already present in journal (no automatic physical retry): {attempt_id}"
        )
    if not bool(auth.get("allow_physical_operation_retries")):
        # Explicitly refuse -rN style re-execution even if caller rewrites attempt_id.
        if "-r" in attempt_id.split("-")[-1] and attempt_id.rsplit("-", 1)[-1].startswith("r"):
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
                "reconstruction": int(recon_need),
            },
            metadata={
                "purpose": "integrated_live_smoke_train",
                "segment": attempt_id,
                "candidate": cand,
                "authorization_id": auth.get("authorization_id"),
            },
            scratch=args.run_root,
            runtime_guard=guard,
            durable_progress=True,
        ):
            result = adapter.train_until(cand, int(args.target))
        adapter.pause_active(f"{cand}_segment_complete")

    bind = adapter.bindings.get(cand)
    if bind is not None:
        payload = bind.as_dict()
        payload["absolute_committed_fidelity"] = int(state.arms[cand].age)
        write_json(args.run_root / "candidates" / cand / "h2_binding.json", payload)

    step = int(result["result"]["step"])
    settle = journal.snapshot()["settlements"].get(attempt_id) or {}
    if settle.get("status") != "complete":
        raise SystemExit(f"missing complete BudgetJournal settlement for {attempt_id}")
    used = settle.get("used") or {}
    recon_charged = int(used.get("reconstruction") or 0)
    train_charged = int(used.get("train_probe") or max(0, step - prior))
    updates_started = int(settle.get("updates_started") if settle.get("updates_started") is not None else -1)
    if updates_started < 0:
        raise SystemExit("settlement missing updates_started")
    cpu_seconds = settle.get("cpu_seconds")
    if cpu_seconds is None:
        raise SystemExit("settlement missing cpu_seconds")
    receipt = {
        "pid": __import__("os").getpid(),
        "candidate_id": cand,
        "step": step,
        "train_charged": train_charged,
        "recon_charged": recon_charged,
        "reconstruction_delta": int(result["result"].get("reconstruction_delta") or recon_charged),
        "updates": int(result["result"].get("updates") or 0),
        "updates_started": updates_started,
        "updates_completed": int(settle.get("updates_completed") or 0),
        "wall_seconds": float(settle.get("wall_seconds") or (perf_counter() - t0)),
        "cpu_seconds": float(cpu_seconds),
        "peak_rss_bytes": max(guard.peak_rss, int(settle.get("peak_working_set_bytes") or 0)),
        "fresh_process": True,
        "resume": bool(args.resume),
        "settlement_status": "complete",
        "attempt_id": attempt_id,
        "execution_mode": mode,
    }
    write_json(args.receipt, receipt)
    print(json.dumps({"ok": True, "step": step, "candidate_id": cand, "recon_charged": recon_charged}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
