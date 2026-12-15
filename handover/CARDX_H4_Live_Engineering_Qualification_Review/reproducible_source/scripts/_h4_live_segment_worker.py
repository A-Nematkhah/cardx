"""Fresh-process H4 live segment worker (train or restore+continue).

Keeps each arm's SAC/env heap out of the orchestrator process so the authorized
3 GiB available-RAM floor remains achievable on constrained hosts.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter, SharedBindingIdentity  # noqa: E402
from cardx.h2.contracts import ArmSpec, Lifecycle, ReplayRegime, TaskMode  # noqa: E402
from cardx.h2.registry import admit_search  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

MIN_AVAIL_RAM_GIB = 3
PEAK_RAM_GIB = 8
MIN_DISK_GIB = 50
WALL_CEILING_S = 5_400


class WallGuard:
    def __init__(self, started_wall: float):
        self.started_wall = started_wall
        self.peak_rss = 0

    def __call__(self, *args, **kwargs):
        elapsed = perf_counter() - self.started_wall
        if elapsed > WALL_CEILING_S:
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
    args = parser.parse_args(argv)

    started = perf_counter()
    auth = json.loads(args.authorization.read_text(encoding="utf-8"))
    if auth.get("execution_mode") != "LIVE_SMOKE":
        raise SystemExit("worker requires LIVE_SMOKE authorization")
    if auth.get("h4_qualification") != "H4_LIVE_ENGINEERING_QUALIFICATION":
        raise SystemExit("worker requires h4_qualification")
    if auth.get("scope") != "H2_LIVE_OR_SMOKE":
        raise SystemExit("worker requires scope=H2_LIVE_OR_SMOKE")

    avail, _, _ = memory_bytes()
    if avail is not None and avail < MIN_AVAIL_RAM_GIB << 30:
        raise SystemExit(f"INSUFFICIENT_AVAILABLE_RAM:{avail}")
    if shutil.disk_usage(ROOT).free < MIN_DISK_GIB << 30:
        raise SystemExit("INSUFFICIENT_DISK")

    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = []
    for cid, cfg in auth["candidate_configs"].items():
        scen = cfg["scenario"]
        rid = cfg["reward_id"]
        arms.append(
            ArmSpec(
                cid,
                rid,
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

    adapter = LiveExecutionAdapter(
        state,
        args.run_root,
        LiveAdapterConfig(authorization_path=args.authorization, require_live_flag=True, repo_root=ROOT),
    )
    adapter.register_binding(cand, authorization_id=str(auth.get("authorization_id") or "unknown"))

    if args.resume:
        bind_path = args.run_root / "candidates" / cand / "h2_binding.json"
        stored = read_json(bind_path)
        age = int(stored.get("absolute_committed_fidelity") or 0)
        state.arms[cand].age = age
        state.arms[cand].paused = True
        state.arms[cand].lifecycle = Lifecycle.PAUSED
        expected = SharedBindingIdentity(
            **{
                **stored,
                "absolute_committed_fidelity": age,
            }
        )
        adapter.bindings[cand] = expected
        adapter.restore_candidate(cand, expected=expected)

    limits = dict(auth["interaction_limits"])
    journal_path = args.run_root / "budget" / "attempts.jsonl"
    # First segment creates the journal; later segments reopen.
    create_journal = not (journal_path.is_file() and journal_path.stat().st_size > 0)
    journal = BudgetJournal(args.run_root / "budget", limits, create=create_journal)
    guard = WallGuard(started)
    t0 = perf_counter()
    with deterministic_cpu(1):
        with journal.reserve(
            args.attempt_id,
            maxima={
                "train_probe": int(args.train_budget),
                "development": 0,
                "reconstruction": int(args.recon_budget),
            },
            metadata={
                "purpose": "h4_live_qualification",
                "segment": args.attempt_id,
                "candidate": cand,
                "authorization_id": auth.get("authorization_id"),
            },
            scratch=args.run_root,
            runtime_guard=guard,
            durable_progress=True,
        ):
            result = adapter.train_until(cand, int(args.target))
        adapter.pause_active(f"{cand}_segment_complete")

    # Persist binding age for a later restore worker.
    bind = adapter.bindings.get(cand)
    if bind is not None:
        payload = bind.as_dict()
        payload["absolute_committed_fidelity"] = int(state.arms[cand].age)
        write_json(args.run_root / "candidates" / cand / "h2_binding.json", payload)

    receipt = {
        "pid": __import__("os").getpid(),
        "candidate_id": cand,
        "step": result["result"]["step"],
        "updates": result["result"]["updates"],
        "fingerprints": result["result"]["fingerprints"],
        "init_fingerprint": result["result"].get("init_fingerprint"),
        "wall_seconds": perf_counter() - t0,
        "peak_rss_bytes": guard.peak_rss,
        "accounting": journal.snapshot(),
        "fresh_process": True,
        "resume": bool(args.resume),
    }
    write_json(args.receipt, receipt)
    print(json.dumps({"ok": True, "step": receipt["step"], "candidate_id": cand}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
