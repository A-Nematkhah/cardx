"""H2 runtime admission for independent panel rewards (offline, no training)."""
from __future__ import annotations

from cardx.event_reward import event_aware_reward_identity, make_event_aware_reward
from cardx.experience.relabel import RelabelCache, event_aware_spec_for
from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode
from cardx.h2.live_train import reward_spec_for
from cardx.h2.registry import admit_search
from cardx.h2.source import bind_existing_frozen_donor
from cardx.independent_panel_rewards import (
    IV_A_REWARD_ID,
    IV_B_REWARD_ID,
    IV_C_REWARD_ID,
    IV_D_REWARD_ID,
)

PANEL = [
    ("IV_A", IV_A_REWARD_ID),
    ("IV_B", IV_B_REWARD_ID),
    ("IV_C", IV_C_REWARD_ID),
    ("IV_D", IV_D_REWARD_ID),
]


def test_reward_spec_for_and_make_event_aware():
    for _, rid in PANEL:
        spec = reward_spec_for(rid)
        assert spec.reward_id == rid
        assert spec.relabelable
        reward = make_event_aware_reward(rid)
        assert reward.identity == event_aware_reward_identity(rid)
        assert RelabelCache(event_aware_spec_for(rid)).reward_sha256


def test_admit_search_with_independent_panel_arms():
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = []
    for i, (cid, rid) in enumerate(PANEL):
        ident = event_aware_reward_identity(rid)
        arms.append(
            ArmSpec(
                cid,
                rid,
                ident["composer_sha256"],
                f"L_{cid}",
                i,
                10 + i,
                20 + i,
                30 + i,
                regime=ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.5,
                donor_digest=donor.donor_digest,
            )
        )
    state = admit_search(
        search_id="iv-admit",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=arms,
        donor=donor,
        live_execution_enabled=False,
    )
    assert len(state.arms) == 4
    assert all(abs(a.spec.shared_ratio - 0.5) < 1e-12 for a in state.arms.values())
    assert {a.spec.reward_id for a in state.arms.values()} == {r for _, r in PANEL}


def test_independent_review_export_maps_canonical_fields(tmp_path):
    import json
    from pathlib import Path
    from runpy import run_path
    from unittest.mock import patch

    script = Path(__file__).resolve().parents[1] / "scripts/build_h2_independent_validation_scientific_review.py"
    load = run_path(str(script))["load_by_fidelity"]
    metrics = tmp_path / "METRICS/fid_050000"
    metrics.mkdir(parents=True)
    (metrics / "IV_A.json").write_text(json.dumps({
        "evaluation_receipt": "receipt.json", "reward_id": "test",
    }), encoding="utf-8")
    (tmp_path / "receipt.json").write_text(json.dumps({"episodes": [{
        "unsafe_episode": True, "normalized_goal_progress": 0.75, "success": True,
    }]}), encoding="utf-8")
    with patch.dict(load.__globals__, {"EV": tmp_path, "ROOT": tmp_path, "GRID": (50000,), "CANDS": ("IV_A",)}):
        _, rows = load()
    assert rows[0]["unsafe"] is True
    assert rows[0]["goal_progress"] == 0.75
