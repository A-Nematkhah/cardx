"""H2 search launcher — offline by default; live execution fail-closed."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CARD-X H2 offline search / simulation")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--mode", choices=["offline_sim", "live"], default="offline_sim")
    parser.add_argument("--policy", default=None)
    parser.add_argument("--case", default="fast")
    parser.add_argument("--fixtures", type=Path, default=ROOT / "handover/CARDX_H2_Deep_Research_and_Architecture_Design/A3_SYNTHETIC_INPUTS.csv")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.mode == "live" or cfg.get("live_execution_enabled") or cfg.get("executable"):
        print(json.dumps({"ok": False, "error": "LIVE_EXECUTION_DENIED_WITHOUT_SEPARATE_SIGNED_SCOPE"}))
        return 2

    from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode
    from cardx.h2.engine import OfflineSearchEngine
    from cardx.h2.registry import admit_search
    from cardx.h2.replay import PrefixReplayer, load_a3
    from cardx.h2.source import bind_existing_frozen_donor

    policy = args.policy or cfg.get("policy_primary") or cfg.get("production_default") or "A"
    store = load_a3(args.fixtures)
    # Build a minimal 4-arm isolated pool for Astra offline sim
    arms = [
        ArmSpec(
            candidate_id=cid,
            reward_id=f"synthetic_{cid}",
            reward_sha256=f"{cid}" * 8,
            lineage=f"lin_{cid}",
            ordinal=i,
            network_seed=1000 + i,
            learner_seed=2000 + i,
            train_env_seed=3000 + i,
            regime=ReplayRegime.ISOLATED_REPLAY,
            shared_ratio=0.0,
        )
        for i, cid in enumerate(["a", "b", "c", "d"])
    ]
    donor = None
    if str(policy).startswith("SHARED"):
        donor = bind_existing_frozen_donor(verify_filesystem=False)
        # Expand to shared recipients for demo only when fixtures support; fall back to isolated labels
        arms = [
            ArmSpec(
                candidate_id=cid,
                reward_id=f"synthetic_{cid}",
                reward_sha256=f"{cid}" * 8,
                lineage=f"lin_{cid}",
                ordinal=i,
                network_seed=1000 + i,
                learner_seed=2000 + i,
                train_env_seed=3000 + i,
                regime=ReplayRegime.ISOLATED_REPLAY if i == 0 else ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.0 if i == 0 else 0.5,
                donor_digest=donor.donor_digest,
                is_donor=(i == 0),
            )
            for i, cid in enumerate(["a", "b", "c", "d"])
        ]
        # Shared PPT fixtures for 6-arm are separate; this launcher keeps 4-arm for Astra parity.
        if policy.startswith("SHARED_PPT"):
            print(json.dumps({
                "ok": False,
                "error": "SHARED_PPT offline sim requires dedicated 6-arm fixtures; use tests/test_h2_shared_ppt.py",
            }))
            return 3

    state = admit_search(
        search_id=f"offline-{policy}-{args.case}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy=policy,
        arms=arms,
        donor=donor,
        live_execution_enabled=False,
    )
    engine = OfflineSearchEngine(state, PrefixReplayer(store, args.case))
    result = engine.run()
    payload = {"ok": True, "mode": "offline_sim", "config": str(args.config), "result": result}
    text = json.dumps(payload, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
