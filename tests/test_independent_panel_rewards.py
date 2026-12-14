"""Offline qualification for independent H2 event_aware panel adapters."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from cardx.event_reward import (
    bootstrap_continuation_mask,
    compose_event_aware_reward,
    effective_replay_done,
    event_aware_reward_identity,
    fixed_task_reward,
    make_event_aware_reward,
)
from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import RelabelCache, event_aware_spec_for
from cardx.h2.live_train import reward_spec_for
from cardx.independent_panel_rewards import (
    CATALOG_LINEAGE,
    IV_A_REWARD_ID,
    IV_B_REWARD_ID,
    IV_C_REWARD_ID,
    IV_D_REWARD_ID,
)
from cardx.reward import RewardEvaluationError, compile_numeric_reward
from cardx.event_reward import CanonicalEvents

ENV = "crowdnav-h10-obs116-act2"
PANEL = (IV_A_REWARD_ID, IV_B_REWARD_ID, IV_C_REWARD_ID, IV_D_REWARD_ID)
CATALOG_FILES = {
    "ctrl_dense_progress": Path("handover/phase_02b/candidates/ctrl_dense_progress.py"),
    "ctrl_goal_oriented": Path("handover/phase_02b/candidates/ctrl_goal_oriented.py"),
    "ctrl_safety_oriented": Path("handover/phase_02b/candidates/ctrl_safety_oriented.py"),
    "hist_llm_r94a8d024": Path("handover/phase_02b/candidates/hist_llm_r94a8d024.reward.py.txt"),
}


def _obs(goal_dist=1.0, clear=0.5, radius=0.3, speed=0.2):
    o = np.zeros(116, dtype=np.float32)
    o[0:2] = [0.0, 0.0]
    o[2:4] = [speed, 0.0]
    o[4:6] = [goal_dist, 0.0]
    o[6] = radius
    o[7] = clear
    return o


def _events(**kwargs):
    base = dict(
        success=False,
        native_collision=False,
        geometric_overlap=False,
        timeout=False,
        terminated=False,
        truncated=False,
        minimum_clearance=0.5,
        unsafe_event=False,
        step_safe_success=False,
    )
    base.update(kwargs)
    unsafe = base["native_collision"] or base["geometric_overlap"]
    base["unsafe_event"] = unsafe
    base["step_safe_success"] = bool(base["success"] and not unsafe)
    if "minimum_clearance" in kwargs and kwargs.get("geometric_overlap") is None and kwargs["minimum_clearance"] < 0:
        base["geometric_overlap"] = True
        base["unsafe_event"] = True
        base["step_safe_success"] = False
    return CanonicalEvents(**base)


def test_catalog_source_hashes_match_lineage():
    import hashlib

    for rid, meta in CATALOG_LINEAGE.items():
        path = CATALOG_FILES[meta["catalog_reward_id"]]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == meta["catalog_source_sha256"], (rid, digest)


@pytest.mark.parametrize("reward_id", PANEL)
def test_immutable_identities_stable(reward_id):
    a = event_aware_reward_identity(reward_id)
    b = event_aware_reward_identity(reward_id)
    assert a == b
    assert a["composer_sha256"]
    assert a["reward_id"] == reward_id
    assert len({event_aware_reward_identity(r)["composer_sha256"] for r in PANEL}) == 4


@pytest.mark.parametrize("reward_id", PANEL)
def test_unsafe_precedence_and_no_duplicate_terminal(reward_id):
    pre, nxt = _obs(1.0), _obs(0.5)
    act = np.zeros(2, np.float32)
    unsafe = _events(native_collision=True, minimum_clearance=-0.05, geometric_overlap=True)
    total, comps = compose_event_aware_reward(pre, act, nxt, unsafe, reward_id=reward_id)
    assert total == -20.0
    assert comps["fixed_task"] == -20.0
    # Dense components must be zero on unsafe (no second collision/success bonus).
    dense = {k: v for k, v in comps.items() if k.startswith("iv_")}
    assert all(v == 0.0 for v in dense.values())
    success = _events(success=True)
    total_s, comps_s = compose_event_aware_reward(pre, act, nxt, success, reward_id=reward_id)
    assert total_s == 10.0
    assert comps_s["fixed_task"] == 10.0
    assert all(v == 0.0 for k, v in comps_s.items() if k.startswith("iv_"))


def test_iv_a_progress_sign_and_stationary():
    pre, nxt = _obs(1.0), _obs(0.6)
    total, comps = compose_event_aware_reward(
        pre, np.zeros(2), nxt, _events(), reward_id=IV_A_REWARD_ID
    )
    assert comps["iv_a_progress_shaping"] == pytest.approx(0.4)
    assert total == pytest.approx(0.4)
    same = compose_event_aware_reward(pre, np.zeros(2), pre, _events(), reward_id=IV_A_REWARD_ID)[1]
    assert same["iv_a_progress_shaping"] == pytest.approx(0.0)


def test_iv_a_rejects_missing_pre_obs():
    with pytest.raises(RewardEvaluationError):
        compose_event_aware_reward(None, np.zeros(2), _obs(), _events(), reward_id=IV_A_REWARD_ID)


def test_iv_b_distance_only_no_geometric_success_bonus():
    # Near goal geometrically but no native success event → distance shaping only.
    nxt = _obs(goal_dist=0.1, radius=0.3)
    total, comps = compose_event_aware_reward(
        _obs(), np.zeros(2), nxt, _events(), reward_id=IV_B_REWARD_ID
    )
    assert comps["fixed_task"] == 0.0
    assert comps["iv_b_distance_shaping"] == pytest.approx(-0.01)
    assert total == pytest.approx(-0.01)


def test_iv_c_discomfort_boundary():
    e = _events(minimum_clearance=0.2)
    total, comps = compose_event_aware_reward(
        _obs(), np.zeros(2), _obs(clear=0.2), e, reward_id=IV_C_REWARD_ID
    )
    assert comps["iv_c_discomfort_shaping"] == pytest.approx((0.2 - 0.25) * 2.5)
    safe = _events(minimum_clearance=0.5)
    assert compose_event_aware_reward(_obs(), np.zeros(2), _obs(), safe, reward_id=IV_C_REWARD_ID)[1][
        "iv_c_discomfort_shaping"
    ] == 0.0


def test_iv_d_dense_terms_and_removed_terminals():
    # Stall requires goal distance > 1.0 at next_obs; progress uses Δdistance.
    pre, nxt = _obs(2.0, clear=0.1, speed=0.05), _obs(1.5, clear=0.1, speed=0.05)
    total, comps = compose_event_aware_reward(
        pre, np.zeros(2), nxt, _events(minimum_clearance=0.1), reward_id=IV_D_REWARD_ID
    )
    assert comps["iv_d_progress_shaping"] == pytest.approx(1.5 * 0.5)
    assert comps["iv_d_clearance_shaping"] == pytest.approx(-4.0 * (0.25 - 0.1))
    assert comps["iv_d_stall_shaping"] == pytest.approx(-0.05)
    # No archived +25 / -15 layered on fixed_task.
    assert comps["fixed_task"] == 0.0


def test_timeout_masks_finite():
    pre, nxt = _obs(1.0), _obs(0.7)
    events = _events(timeout=True, truncated=True)
    for rid in PANEL:
        total, _ = compose_event_aware_reward(pre, np.zeros(2), nxt, events, reward_id=rid)
        assert np.isfinite(total)
    assert effective_replay_done(terminated=False, truncated=True) == 0.0
    assert bootstrap_continuation_mask(terminated=False, truncated=True) == 1.0


@pytest.mark.parametrize("reward_id", PANEL)
def test_online_offline_parity_and_relabel_cache(reward_id):
    reward = make_event_aware_reward(reward_id)
    pre = np.stack([_obs(1.0), _obs(1.2)])
    nxt = np.stack([_obs(0.8, clear=0.2), _obs(0.9, clear=0.4)])
    actions = np.zeros((2, 2), np.float32)
    events_rows = [
        dict(
            success=False,
            native_collision=False,
            geometric_overlap=False,
            timeout=False,
            terminated=False,
            truncated=False,
            minimum_clearance=0.2,
        ),
        dict(
            success=True,
            native_collision=False,
            geometric_overlap=False,
            timeout=False,
            terminated=True,
            truncated=False,
            minimum_clearance=0.4,
        ),
    ]
    online = []
    for i in range(2):
        ev = _events(**{**events_rows[i], "minimum_clearance": events_rows[i]["minimum_clearance"]})
        online.append(float(reward.evaluate_scalar(pre[i], actions[i], nxt[i], ev)))
    bank = ExperienceBank.from_arrays(
        bank_id="iv",
        replicate_id="r",
        partition="training",
        env_contract=ENV,
        pre_obs=pre,
        actions=actions,
        next_obs=nxt,
        terminated=np.array([False, True]),
        truncated=np.array([False, False]),
        timeout=np.array([False, False]),
        success=np.array([False, True]),
        sim_collision=np.array([False, False]),
        geometric_overlap=np.array([False, False]),
        minimum_clearance=np.array([0.2, 0.4], dtype=np.float32),
    )
    cache = RelabelCache(event_aware_spec_for(reward_id))
    offline = [float(cache.label_batch(bank, np.array([0, 1], dtype=np.int64))[i]) for i in range(2)]
    assert offline == pytest.approx(online)
    assert reward_spec_for(reward_id).reward_id == reward_id


def test_archived_numeric_dense_differs_from_adapted_on_terminals():
    """Document that adapters are not exact archived equivalence after event semantics change."""
    src = CATALOG_FILES["ctrl_goal_oriented"].read_text(encoding="utf-8")
    archived = compile_numeric_reward(src)
    pre = _obs(1.0)
    # Geometric success in archive (+10) vs adapted fixed_task only when events.success.
    nxt = _obs(goal_dist=0.1, radius=0.3)
    arch_val = archived(pre, np.zeros(2), nxt)
    if isinstance(arch_val, tuple):
        arch_val = arch_val[0]
    adapted, _ = compose_event_aware_reward(
        pre, np.zeros(2), nxt, _events(), reward_id=IV_B_REWARD_ID
    )
    assert float(arch_val) == pytest.approx(10.0)
    assert adapted != pytest.approx(10.0)
