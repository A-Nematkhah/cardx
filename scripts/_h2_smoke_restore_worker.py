"""Fresh-process restore + continue for H2 shared switching smoke (S_A 2000→4000)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.config import Config  # noqa: E402
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter, SharedBindingIdentity  # noqa: E402
from cardx.h2.contracts import ArmSpec, Lifecycle, ReplayRegime, TaskMode  # noqa: E402
from cardx.h2.registry import admit_search  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.resources import BudgetJournal  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--target", type=int, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)

    auth = json.loads(args.authorization.read_text(encoding="utf-8"))
    if auth.get("execution_mode") != "LIVE_SMOKE":
        raise SystemExit("worker requires LIVE_SMOKE authorization")

    donor = bind_existing_frozen_donor(verify_filesystem=False)
    # Rebuild minimal search state for binding validation / adapter auth.
    cfgs = auth["candidate_configs"]
    arms = []
    for cid, cfg in cfgs.items():
        scen = cfg["scenario"]
        arms.append(
            ArmSpec(
                cid,
                "fixed_task_v0__progress_clip025_clearance025_v0"
                if cid.endswith("_A") or cid == "R_A" or cid == "S_A"
                else "fixed_task_v0__progress_clip025_quadclear03_stall005_v0",
                cfg.get("reward_sha256")
                or (
                    "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"
                    if cid.endswith("_A") or cid in ("R_A", "S_A")
                    else "1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2"
                ),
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
    # Fix reward ids properly from auth protocol recipients
    from cardx.event_reward import CANDIDATE_B_REWARD_ID, CANDIDATE_C_REWARD_ID, event_aware_reward_identity

    fixed = []
    for a in arms:
        rid = CANDIDATE_B_REWARD_ID if a.candidate_id in ("R_A", "S_A") else CANDIDATE_C_REWARD_ID
        fixed.append(
            ArmSpec(
                a.candidate_id,
                rid,
                event_aware_reward_identity(rid)["composer_sha256"],
                a.lineage,
                a.ordinal,
                a.network_seed,
                a.learner_seed,
                a.train_env_seed,
                regime=a.regime,
                shared_ratio=a.shared_ratio,
                donor_digest=a.donor_digest,
            )
        )
    state = admit_search(
        search_id="h2-smoke-shared-switching-v1",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=fixed,
        donor=donor,
        live_execution_enabled=False,
    )
    state.live_execution_enabled = True
    # Seed age from durable binding / checkpoint
    cand = args.candidate_id
    bind_path = args.run_root / "candidates" / cand / "h2_binding.json"
    stored = read_json(bind_path)
    state.arms[cand].age = int(stored.get("absolute_committed_fidelity") or 2000)
    # Fresh worker reconstructs SearchState; mark paused so restore_candidate can resume.
    state.arms[cand].paused = True
    state.arms[cand].lifecycle = Lifecycle.PAUSED

    adapter = LiveExecutionAdapter(
        state,
        args.run_root,
        LiveAdapterConfig(
            authorization_path=args.authorization,
            require_live_flag=True,
            repo_root=ROOT,
        ),
    )
    expected = SharedBindingIdentity(**{
        **stored,
        "absolute_committed_fidelity": int(stored.get("absolute_committed_fidelity") or state.arms[cand].age),
    })
    adapter.bindings[cand] = expected
    adapter.restore_candidate(cand, expected=expected)

    limits = dict(auth["interaction_limits"])
    journal = BudgetJournal(args.run_root / "budget", limits, create=False)
    snap = journal.snapshot()
    remaining = snap["remaining"]
    # Need enough remaining for continuation + reconstruction headroom
    need_train = max(0, int(args.target) - int(state.arms[cand].age))
    if remaining["train_probe"] < need_train:
        raise RuntimeError(f"Insufficient remaining train_probe: {remaining} need {need_train}")
    if remaining["reconstruction"] < 1:
        raise RuntimeError("No reconstruction budget remaining for restore")

    t0 = perf_counter()
    with deterministic_cpu(1):
        with journal.reserve(
            f"restore-{cand}-{os.getpid()}",
            maxima={
                "train_probe": need_train,
                "development": 0,
                "reconstruction": remaining["reconstruction"],
            },
            metadata={"purpose": "h2_smoke_restore_continue", "candidate": cand, "pid": os.getpid()},
            scratch=args.run_root / "candidates" / cand,
            durable_progress=True,
        ) as attempt:
            result = adapter.train_until(cand, int(args.target))
            adapter.pause_active("worker_complete")

    receipt = {
        "pid": os.getpid(),
        "candidate_id": cand,
        "step": result["result"]["step"],
        "target": int(args.target),
        "updates": result["result"]["updates"],
        "fingerprints": result["result"]["fingerprints"],
        "shared_diag": result["result"].get("shared_diag"),
        "wall_seconds": perf_counter() - t0,
        "accounting": {
            "attempt_used": attempt.used,
            "attempt_committed": attempt.committed,
            "updates_started": attempt.update_iterations_started,
            "updates_completed": attempt.update_iterations_completed,
            "journal_after": journal.snapshot(),
        },
        "binding": expected.as_dict(),
    }
    write_json(args.receipt, receipt)
    print(json.dumps({"ok": True, "step": receipt["step"], "pid": receipt["pid"]}))


if __name__ == "__main__":
    main()
