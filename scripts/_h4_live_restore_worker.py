"""Fresh-process restore + continue for H4 Arm C (2000→4000)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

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
    parser.add_argument("--search-id", required=True)
    args = parser.parse_args(argv)

    auth = json.loads(args.authorization.read_text(encoding="utf-8"))
    if auth.get("execution_mode") != "LIVE_SMOKE":
        raise SystemExit("worker requires LIVE_SMOKE authorization")
    if auth.get("h4_qualification") != "H4_LIVE_ENGINEERING_QUALIFICATION":
        raise SystemExit("worker requires h4_qualification")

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
    bind_path = args.run_root / "candidates" / cand / "h2_binding.json"
    stored = read_json(bind_path)
    state.arms[cand].age = int(stored.get("absolute_committed_fidelity") or 2000)
    state.arms[cand].paused = True
    state.arms[cand].lifecycle = Lifecycle.PAUSED

    adapter = LiveExecutionAdapter(
        state,
        args.run_root,
        LiveAdapterConfig(authorization_path=args.authorization, require_live_flag=True, repo_root=ROOT),
    )
    expected = SharedBindingIdentity(
        **{
            **stored,
            "absolute_committed_fidelity": int(stored.get("absolute_committed_fidelity") or state.arms[cand].age),
        }
    )
    adapter.bindings[cand] = expected
    adapter.restore_candidate(cand, expected=expected)

    limits = dict(auth["interaction_limits"])
    journal = BudgetJournal(args.run_root / "budget", limits, create=False)
    t0 = perf_counter()
    with deterministic_cpu(1):
        need = max(0, int(args.target) - int(state.arms[cand].age))
        with journal.reserve(
            f"restore_{cand}_{args.target}",
            maxima={"train_probe": need, "development": 0, "reconstruction": min(200, limits["reconstruction"])},
            metadata={"purpose": "h4_arm_c_restore", "candidate": cand},
            scratch=args.run_root,
            durable_progress=True,
        ):
            result = adapter.train_until(cand, int(args.target))
    receipt = {
        "pid": __import__("os").getpid(),
        "candidate_id": cand,
        "step": result["result"]["step"],
        "updates": result["result"]["updates"],
        "fingerprints": result["result"]["fingerprints"],
        "wall_seconds": perf_counter() - t0,
        "accounting": journal.snapshot(),
        "fresh_process": True,
    }
    write_json(args.receipt, receipt)
    print(json.dumps({"ok": True, "step": receipt["step"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
