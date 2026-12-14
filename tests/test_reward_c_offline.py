"""Offline qualification for Reward C (deterministic fixtures; no simulator spend)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    QUAD_CLEARANCE_COEFF,
    QUAD_CLEARANCE_MARGIN_M,
    REFERENCE_REWARD_ID,
    STALL_GOAL_DISTANCE_M,
    STALL_PENALTY,
    STALL_SPEED_THRESHOLD,
    CanonicalEvents,
    bootstrap_continuation_mask,
    candidate_b_reward_identity,
    candidate_c_reward_identity,
    clearance_shaping,
    compose_candidate_b_reward,
    compose_candidate_c_reward,
    compose_total_reward,
    effective_replay_done,
    fixed_task_reward,
    make_event_aware_reward,
    progress_shaping,
    quadratic_clearance_shaping,
    reference_reward_identity,
    stall_shaping,
)
from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import (
    RelabelCache,
    RelabelError,
    event_aware_candidate_b_spec,
    event_aware_candidate_c_spec,
    event_aware_reference_spec,
)
from cardx.reward import RewardEvaluationError

ENV = "crowdnav-h10-obs116-act2"
KNOWN_A_SHA = "7544cdd475c4d77610938a0ba862e5820045e7157cc52a5b55b73bd5ce351809"
KNOWN_B_SHA = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"
DONOR = Path("runs/rq2/scout/attempt-fresh-postfrq/transitions")


def _obs(*, goal_dist=1.0, clear_idx=0.5, speed=0.2, pos=(0.0, 0.0)):
    o = np.zeros(116, dtype=np.float32)
    o[0:2] = pos
    o[2:4] = [speed, 0.0]
    o[4:6] = [pos[0] + goal_dist, pos[1]]
    o[6] = 0.3
    o[7] = clear_idx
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
    return CanonicalEvents(**base)


def test_reward_a_b_identities_unchanged():
    assert reference_reward_identity()["composer_sha256"] == KNOWN_A_SHA
    assert candidate_b_reward_identity()["composer_sha256"] == KNOWN_B_SHA


def test_reward_c_identity_distinct_and_bound():
    c = candidate_c_reward_identity()
    assert c["reward_id"] == CANDIDATE_C_REWARD_ID
    assert c["composer_sha256"] != KNOWN_A_SHA
    assert c["composer_sha256"] != KNOWN_B_SHA
    assert c["quad_clearance_margin_m"] == str(QUAD_CLEARANCE_MARGIN_M)
    assert c["quad_clearance_coeff"] == str(QUAD_CLEARANCE_COEFF)
    assert c["stall_penalty"] == str(STALL_PENALTY)
    reward = make_event_aware_reward(CANDIDATE_C_REWARD_ID)
    assert reward.identity["composer_sha256"] == c["composer_sha256"]
    assert len(c["composer_sha256"]) == 64


def test_fixed_task_precedence_shared_with_c():
    pre, nxt = _obs(), _obs(goal_dist=0.5)
    for events in (
        _events(native_collision=True, minimum_clearance=0.0),
        _events(success=True, geometric_overlap=True, minimum_clearance=-0.05),
        _events(success=True, native_collision=True),
    ):
        a_total, _ = compose_total_reward(pre, np.zeros(2), nxt, events)
        c_total, c_comp = compose_candidate_c_reward(pre, np.zeros(2), nxt, events)
        assert fixed_task_reward(events)[0] == -20.0
        assert c_comp["quadratic_clearance_shaping"] == 0.0
        assert c_comp["stall_shaping"] == 0.0
        assert c_comp["progress_shaping"] == 0.0
        assert c_total == a_total == -20.0


def test_safe_success_gates_dense_terms():
    pre, nxt = _obs(goal_dist=1.0, speed=0.0), _obs(goal_dist=0.2, speed=0.0)
    events = _events(success=True, minimum_clearance=0.0)
    total, comp = compose_candidate_c_reward(pre, np.zeros(2), nxt, events)
    assert total == 10.0
    assert comp["progress_shaping"] == 0.0
    assert comp["quadratic_clearance_shaping"] == 0.0
    assert comp["stall_shaping"] == 0.0


def test_progress_positive_negative_and_clip_boundaries():
    # +0.5 progress → clip 0.25 → F=0.5
    pre, nxt = _obs(goal_dist=1.0), _obs(goal_dist=0.5)
    events = _events(minimum_clearance=1.0)
    assert progress_shaping(pre, nxt, events) == pytest.approx(0.5)
    # -0.5 → clip -0.25 → F=-0.5
    assert progress_shaping(nxt, pre, events) == pytest.approx(-0.5)
    # Exact clip edges ±0.25 raw → ±0.5 after scale
    pre2, nxt2 = _obs(goal_dist=1.0), _obs(goal_dist=0.75)
    assert progress_shaping(pre2, nxt2, events) == pytest.approx(0.5)
    assert progress_shaping(nxt2, pre2, events) == pytest.approx(-0.5)
    # Inside clip: +0.1 → 0.2
    pre3, nxt3 = _obs(goal_dist=1.0), _obs(goal_dist=0.9)
    assert progress_shaping(pre3, nxt3, events) == pytest.approx(0.2)


def test_quadratic_clearance_magnitude_and_boundaries():
    # Weaker than B at shared near-zero region
    assert quadratic_clearance_shaping(_events(minimum_clearance=0.0)) == pytest.approx(-0.072)
    assert clearance_shaping(_events(minimum_clearance=0.0)) == pytest.approx(-0.25)
    assert quadratic_clearance_shaping(_events(minimum_clearance=0.1)) == pytest.approx(-0.032)
    assert clearance_shaping(_events(minimum_clearance=0.1)) == pytest.approx(-0.15)
    # Activation boundaries
    assert quadratic_clearance_shaping(_events(minimum_clearance=0.3)) == 0.0
    assert quadratic_clearance_shaping(_events(minimum_clearance=0.299)) == pytest.approx(
        -QUAD_CLEARANCE_COEFF * (0.3 - 0.299) ** 2
    )
    assert quadratic_clearance_shaping(_events(minimum_clearance=1.0)) == 0.0
    # Negative clearance without unsafe flag → 0 (unsafe path charges fixed_task)
    assert quadratic_clearance_shaping(_events(minimum_clearance=-0.05)) == 0.0
    assert quadratic_clearance_shaping(
        _events(geometric_overlap=True, minimum_clearance=-0.05)
    ) == 0.0


def test_stall_threshold_boundaries():
    far_slow = _obs(goal_dist=1.5, speed=0.049)
    far_edge = _obs(goal_dist=1.5, speed=0.05)
    near_slow = _obs(goal_dist=1.0, speed=0.0)
    far_fast = _obs(goal_dist=1.5, speed=0.2)
    events = _events(minimum_clearance=1.0)
    assert stall_shaping(far_slow, events) == pytest.approx(-STALL_PENALTY)
    assert stall_shaping(far_edge, events) == 0.0  # speed < 0.05 strict
    assert stall_shaping(near_slow, events) == 0.0  # goal_dist > 1.0 strict
    assert stall_shaping(far_fast, events) == 0.0
    assert STALL_SPEED_THRESHOLD == 0.05
    assert STALL_GOAL_DISTANCE_M == 1.0


def test_c_equals_a_plus_quad_plus_stall_on_ordinary_safe():
    # Ordinary safe step with regress + stall + mid-band quadratic clearance.
    pre = _obs(goal_dist=1.0, speed=0.2)
    nxt = _obs(goal_dist=1.5, speed=0.0)  # Δd=-0.5 → F_progress=-0.5; stall active
    events = _events(minimum_clearance=0.1)
    a_total, _ = compose_total_reward(pre, np.zeros(2), nxt, events)
    c_total, c_comp = compose_candidate_c_reward(pre, np.zeros(2), nxt, events)
    assert c_comp["progress_shaping"] == pytest.approx(-0.5)
    assert c_comp["quadratic_clearance_shaping"] == pytest.approx(-0.032)
    assert c_comp["stall_shaping"] == pytest.approx(-0.05)
    assert c_total == pytest.approx(
        a_total + c_comp["quadratic_clearance_shaping"] + c_comp["stall_shaping"]
    )


def test_timeout_continuation_masks_unchanged():
    events = _events(timeout=True, truncated=True, terminated=False, minimum_clearance=0.1)
    assert effective_replay_done(terminated=False, truncated=True) == 0.0
    assert bootstrap_continuation_mask(terminated=False, truncated=True) == 1.0
    # Safe timeout retains dense shaping
    pre, nxt = _obs(goal_dist=1.0), _obs(goal_dist=0.5, speed=0.2)
    _, comp = compose_candidate_c_reward(pre, np.zeros(2), nxt, events)
    assert comp["progress_shaping"] == pytest.approx(0.5)
    assert comp["quadratic_clearance_shaping"] == pytest.approx(-0.032)


def test_non_finite_rejection():
    with pytest.raises(RewardEvaluationError):
        quadratic_clearance_shaping(_events(minimum_clearance=float("nan")))
    bad = _obs()
    bad[2] = float("nan")
    with pytest.raises(RewardEvaluationError):
        stall_shaping(bad, _events())


def test_determinism():
    pre, nxt = _obs(goal_dist=1.2, speed=0.01), _obs(goal_dist=1.1, speed=0.01)
    events = _events(minimum_clearance=0.05)
    a = compose_candidate_c_reward(pre, np.zeros(2), nxt, events)
    b = compose_candidate_c_reward(pre, np.zeros(2), nxt, events)
    assert a[0] == b[0]
    assert a[1] == b[1]


def test_relabel_cache_and_a_b_untouched():
    a_spec = event_aware_reference_spec()
    b_spec = event_aware_candidate_b_spec()
    c_spec = event_aware_candidate_c_spec()
    assert a_spec.source_sha256 == KNOWN_A_SHA
    assert b_spec.source_sha256 == KNOWN_B_SHA
    assert c_spec.source_sha256 == candidate_c_reward_identity()["composer_sha256"]
    bank = ExperienceBank.from_arrays(
        bank_id="evc",
        replicate_id="r",
        partition="training",
        env_contract=ENV,
        pre_obs=np.stack([_obs(goal_dist=1.0), _obs(goal_dist=1.0)]),
        actions=np.zeros((2, 2), np.float32),
        next_obs=np.stack([_obs(goal_dist=0.7, speed=0.0), _obs(goal_dist=0.7)]),
        terminated=np.array([False, True]),
        truncated=np.array([False, False]),
        timeout=np.array([False, False]),
        success=np.array([False, False]),
        sim_collision=np.array([False, False]),
        geometric_overlap=np.array([False, False]),
        minimum_clearance=np.array([0.1, 0.5], dtype=np.float64),
    )
    a_vals = RelabelCache(a_spec).label_batch(bank, np.array([0, 1]))
    b_vals = RelabelCache(b_spec).label_batch(bank, np.array([0, 1]))
    c_vals = RelabelCache(c_spec).label_batch(bank, np.array([0, 1]))
    assert np.all(np.isfinite(a_vals)) and np.all(np.isfinite(b_vals)) and np.all(np.isfinite(c_vals))
    assert a_vals[0] != c_vals[0]
    # Serialization round-trip of cache identity
    cache = RelabelCache(c_spec)
    cache.label_batch(bank, np.array([0]))
    state = cache.export_state()
    restored = RelabelCache(c_spec)
    restored.load_state(state)
    assert restored.reward_sha256 == cache.reward_sha256
    with pytest.raises(RelabelError):
        RelabelCache(a_spec).load_state(state)


@pytest.mark.skipif(not DONOR.exists(), reason="donor archive not present")
def test_donor_schema_relabel_sample():
    bank = ExperienceBank.from_transition_archive(
        DONOR,
        bank_id="reward-c-offline",
        replicate_id="diag",
        capacity=512,
        env_contract=ENV,
        ingestion_policy="stride",
    )
    idx = np.arange(len(bank))
    c_vals = RelabelCache(event_aware_candidate_c_spec()).label_batch(bank, idx)
    a_vals = RelabelCache(event_aware_reference_spec()).label_batch(bank, idx)
    b_vals = RelabelCache(event_aware_candidate_b_spec()).label_batch(bank, idx)
    assert np.all(np.isfinite(c_vals))
    assert np.all(np.isfinite(a_vals))
    assert np.all(np.isfinite(b_vals))
    assert len(bank) == 512


def test_write_qualification_sidecar(tmp_path=None):
    """Emit machine-readable offline qualification summary for the handover package."""
    identity = candidate_c_reward_identity()
    payload = {
        "reward_id": CANDIDATE_C_REWARD_ID,
        "composer_sha256": identity["composer_sha256"],
        "reward_a_sha256_unchanged": reference_reward_identity()["composer_sha256"] == KNOWN_A_SHA,
        "reward_b_sha256_unchanged": candidate_b_reward_identity()["composer_sha256"] == KNOWN_B_SHA,
        "clearance_at_zero": {
            "B": float(clearance_shaping(_events(minimum_clearance=0.0))),
            "C": float(quadratic_clearance_shaping(_events(minimum_clearance=0.0))),
        },
        "clearance_at_0_1": {
            "B": float(clearance_shaping(_events(minimum_clearance=0.1))),
            "C": float(quadratic_clearance_shaping(_events(minimum_clearance=0.1))),
        },
        "status": "OFFLINE_IMPLEMENTED",
    }
    out = Path("handover/CARDX_Reward_C_Offline_Qualification")
    out.mkdir(parents=True, exist_ok=True)
    # Keep a live identity hint for packaging scripts; formal JSON written later.
    (out / "_identity_probe.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    assert payload["reward_a_sha256_unchanged"] and payload["reward_b_sha256_unchanged"]
