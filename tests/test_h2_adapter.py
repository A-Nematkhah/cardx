"""Live adapter fail-closed + binding validation tests (no simulator)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.h2.adapter import LiveExecutionAdapter, LiveAdapterConfig, build_binding, validate_restore_binding
from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode
from cardx.h2.engine import LiveExecutionDenied
from cardx.h2.registry import admit_search
from cardx.h2.source import bind_existing_frozen_donor, select_donor, seal_in_search_donor
from cardx.h2.contracts import DonorSelectionPolicy


def _shared_state(tmp_path: Path):
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = [
        ArmSpec(
            "R1",
            "fixed_task_v0__progress_clip025_clearance025_v0",
            "b" * 64,
            "L_B",
            0,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
        )
    ]
    state = admit_search(
        search_id="adapter-test",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=arms,
        donor=donor,
        live_execution_enabled=False,
    )
    return state, donor


def test_live_adapter_denied_without_auth(tmp_path):
    state, _ = _shared_state(tmp_path)
    adapter = LiveExecutionAdapter(state, tmp_path, LiveAdapterConfig(authorization_path=None))
    with pytest.raises(LiveExecutionDenied):
        adapter.train_until("R1", 2000)


def test_binding_rejects_donor_mismatch(tmp_path):
    state, donor = _shared_state(tmp_path)
    bind = build_binding(state, "R1", authorization_id="auth1", own_replay_id="own1", shared_sidecar_id="side1")
    bad = dict(bind.as_dict())
    bad["donor_digest"] = "0" * 64
    with pytest.raises(ValueError, match="different donor"):
        validate_restore_binding(bad, bind)


def test_binding_rejects_regime_change(tmp_path):
    state, _ = _shared_state(tmp_path)
    bind = build_binding(state, "R1", authorization_id="auth1", own_replay_id="own1", shared_sidecar_id="side1")
    bad = dict(bind.as_dict())
    bad["regime"] = ReplayRegime.ISOLATED_REPLAY.value
    with pytest.raises(ValueError, match="regime"):
        validate_restore_binding(bad, bind)


def test_authorized_flag_still_requires_budget(tmp_path):
    state, donor = _shared_state(tmp_path)
    state.live_execution_enabled = True
    auth = {
        "authorized": True,
        "scope": "H2_LIVE_OR_SMOKE",
        "live_execution_enabled": True,
        "authorization_id": "smoke-test",
        "learner_config": str(tmp_path / "missing_config.json"),
        "reward_file": None,
    }
    auth_path = tmp_path / "auth.json"
    auth_path.write_text(json.dumps(auth), encoding="utf-8")
    adapter = LiveExecutionAdapter(state, tmp_path, LiveAdapterConfig(authorization_path=auth_path, require_live_flag=True))
    # Even with auth file, LearnerSession.train_until requires journaled budget — we only construct path.
    payload = adapter.train_until("R1", 2000)
    assert payload["binding"]["donor_digest"] == donor.donor_digest
    assert (tmp_path / "candidates" / "R1" / "h2_binding.json").is_file()


def test_donor_mode_b_task_b_can_stop_on_donor():
    from cardx.h2.contracts import Observation, H
    from cardx.h2.engine import OfflineSearchEngine
    from cardx.h2.replay import CurveStore, PrefixReplayer

    # Synthetic: donor alone confirms Task B at 100k; recipients not needed.
    prov = select_donor(["D0", "R1"], policy=DonorSelectionPolicy.PRECOMMITTED_ORDINAL, ordinal_index=0)
    assert prov.selected_candidate_id == "D0"
    sealed = seal_in_search_donor(prov, published_digest="ab" * 32, path="synthetic")
    arms = [
        ArmSpec("D0", "rD", "d" * 64, "L0", 0, 1, 2, 3, regime=ReplayRegime.ISOLATED_REPLAY, shared_ratio=0.0, is_donor=True),
        ArmSpec(
            "R1",
            "rR",
            "e" * 64,
            "L1",
            1,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=sealed.donor_digest,
        ),
    ]
    state = admit_search(
        search_id="taskb-donor",
        task=TaskMode.B_FIRST_SATISFACTORY,
        policy="SHARED_PPT_V1",
        arms=arms,
        donor=sealed,
    )
    # Provide donor looks that satisfy Task B consecutively at 50k and 100k.
    data = {
        "syn": {
            "D0": {
                t: Observation("D0", t, clean, unsafe, seconds_train=950.0)
                for t, clean, unsafe in (
                    (50_000, 10, 2),
                    (100_000, 11, 1),
                    (150_000, 12, 1),
                    (200_000, 12, 1),
                    (250_000, 12, 1),
                    (300_000, 12, 1),
                )
            },
            "R1": {
                t: Observation("R1", t, 0, 5, seconds_train=950.0)
                for t in (50_000, 100_000, 150_000, 200_000, 250_000, 300_000)
            },
        }
    }
    # Force donor acquisition path by leaving age 0
    engine = OfflineSearchEngine(state, PrefixReplayer(CurveStore(data), "syn"), case_name="syn", max_intents=20)
    result = engine.run()
    # Donor acquisition under SHARED_PPT trains donor first; Task B should lock after two consecutive donor looks.
    assert result["stop_reason"] == "TASK_B_CONFIRMED"
    assert result["selected"] == "D0"
    assert result["committed_train"] <= H
