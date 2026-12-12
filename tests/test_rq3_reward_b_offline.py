"""Offline qualification for Reward B (no simulator spend)."""
from __future__ import annotations

import numpy as np
import pytest

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CLEARANCE_COEFF,
    CLEARANCE_MARGIN_M,
    REFERENCE_REWARD_ID,
    CanonicalEvents,
    candidate_b_reward_identity,
    clearance_shaping,
    compose_candidate_b_reward,
    compose_total_reward,
    fixed_task_reward,
    make_event_aware_reward,
    progress_shaping,
    reference_reward_identity,
)
from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import RelabelCache, event_aware_candidate_b_spec, event_aware_reference_spec
from cardx.reward import compile_numeric_reward

ENV = "crowdnav-h10-obs116-act2"
PROGRESS = "handover/phase_02b/candidates/ctrl_dense_progress.py"
KNOWN_A_SHA = "7544cdd475c4d77610938a0ba862e5820045e7157cc52a5b55b73bd5ce351809"


def _obs(d_robot_goal=1.0, clear_idx=0.5):
    o = np.zeros(116, dtype=np.float32)
    o[0:2] = [0.0, 0.0]
    o[4:6] = [d_robot_goal, 0.0]
    o[6] = 0.3
    o[7] = clear_idx
    return o


def _events(**kwargs):
    base = dict(
        success=False, native_collision=False, geometric_overlap=False,
        timeout=False, terminated=False, truncated=False, minimum_clearance=0.5,
        unsafe_event=False, step_safe_success=False,
    )
    base.update(kwargs)
    unsafe = base["native_collision"] or base["geometric_overlap"]
    base["unsafe_event"] = unsafe
    base["step_safe_success"] = bool(base["success"] and not unsafe)
    return CanonicalEvents(**base)


def test_reward_a_identity_unchanged():
    identity = reference_reward_identity()
    assert identity["reward_id"] == REFERENCE_REWARD_ID
    assert identity["composer_sha256"] == KNOWN_A_SHA
    a = make_event_aware_reward(REFERENCE_REWARD_ID)
    assert a.identity["composer_sha256"] == KNOWN_A_SHA


def test_reward_b_distinct_identity():
    b = candidate_b_reward_identity()
    a = reference_reward_identity()
    assert b["reward_id"] == CANDIDATE_B_REWARD_ID
    assert b["composer_sha256"] != a["composer_sha256"]
    assert b["clearance_margin_m"] == str(CLEARANCE_MARGIN_M)
    assert b["clearance_coeff"] == str(CLEARANCE_COEFF)


def test_fixed_task_precedence_shared():
    assert fixed_task_reward(_events(native_collision=True))[0] == -20.0
    assert fixed_task_reward(_events(success=True, geometric_overlap=True, minimum_clearance=-0.05))[0] == -20.0
    assert fixed_task_reward(_events(success=True))[0] == 10.0


def test_clearance_shaping_bounded_and_gated():
    # Far clearance → zero
    assert clearance_shaping(_events(minimum_clearance=1.0)) == 0.0
    # At margin boundary → zero
    assert clearance_shaping(_events(minimum_clearance=0.25)) == 0.0
    # Zero clearance → full penalty -0.25
    assert clearance_shaping(_events(minimum_clearance=0.0)) == pytest.approx(-0.25)
    # Mid band
    assert clearance_shaping(_events(minimum_clearance=0.125)) == pytest.approx(-0.125)
    # Below zero would be unsafe via geometric_overlap in canonical path; raw call still clips to -0.25
    assert clearance_shaping(_events(minimum_clearance=-1.0)) == pytest.approx(-0.25)
    # Gated off
    assert clearance_shaping(_events(success=True, minimum_clearance=0.0)) == 0.0
    assert clearance_shaping(_events(native_collision=True, minimum_clearance=0.0)) == 0.0
    # Safe timeout retains shaping
    assert clearance_shaping(_events(timeout=True, truncated=True, minimum_clearance=0.0)) == pytest.approx(-0.25)
    vals = [clearance_shaping(_events(minimum_clearance=c)) for c in (-1.0, 0.0, 0.1, 0.25, 1.0)]
    assert all(np.isfinite(v) for v in vals)
    assert min(vals) >= -CLEARANCE_COEFF and max(vals) <= 0.0


def test_b_equals_a_plus_clearance_on_ordinary_safe():
    pre, nxt = _obs(1.0), _obs(0.7)
    events = _events(minimum_clearance=0.1)
    a_total, _ = compose_total_reward(pre, np.zeros(2), nxt, events)
    b_total, b_comp = compose_candidate_b_reward(pre, np.zeros(2), nxt, events)
    assert b_comp["clearance_shaping"] == pytest.approx(-0.15)
    assert b_total == pytest.approx(a_total + b_comp["clearance_shaping"])
    # Progress shared
    assert progress_shaping(pre, nxt, events) == b_comp["progress_shaping"]


def test_b_matches_a_on_unsafe_and_success():
    pre, nxt = _obs(1.0), _obs(0.5)
    for events in (
        _events(native_collision=True, minimum_clearance=0.0),
        _events(success=True, minimum_clearance=0.0),
    ):
        a_total, _ = compose_total_reward(pre, np.zeros(2), nxt, events)
        b_total, b_comp = compose_candidate_b_reward(pre, np.zeros(2), nxt, events)
        assert b_comp["clearance_shaping"] == 0.0
        assert b_total == a_total


def test_cache_identities_distinct_and_relabel_finite():
    a_spec = event_aware_reference_spec()
    b_spec = event_aware_candidate_b_spec()
    assert a_spec.source_sha256 == KNOWN_A_SHA
    assert b_spec.source_sha256 != a_spec.source_sha256
    assert a_spec.reward_id != b_spec.reward_id
    bank = ExperienceBank.from_arrays(
        bank_id="evb", replicate_id="r", partition="training", env_contract=ENV,
        pre_obs=np.stack([_obs(1.0), _obs(1.0)]),
        actions=np.zeros((2, 2), np.float32),
        next_obs=np.stack([_obs(0.7), _obs(0.7)]),
        terminated=np.array([False, True]),
        truncated=np.array([False, False]),
        timeout=np.array([False, False]),
        success=np.array([False, False]),
        sim_collision=np.array([False, False]),
        geometric_overlap=np.array([False, False]),
        minimum_clearance=np.array([0.1, 0.5], dtype=np.float64),
    )
    a_cache = RelabelCache(a_spec)
    b_cache = RelabelCache(b_spec)
    a_vals = a_cache.label_batch(bank, np.array([0, 1]))
    b_vals = b_cache.label_batch(bank, np.array([0, 1]))
    assert np.all(np.isfinite(a_vals)) and np.all(np.isfinite(b_vals))
    assert a_vals[0] != b_vals[0]
    assert a_cache.reward_sha256 != b_cache.reward_sha256


def test_native_and_legacy_numeric_untouched():
    from cardx.run import _resolve_reward

    native, digest, kind, meta = _resolve_reward(None, None, None)
    assert native is None and kind == "native" and meta["reward_abi"] == "native"
    source = open(PROGRESS, encoding="utf-8").read()
    reward, digest2, kind2, meta2 = _resolve_reward(source, None, None)
    assert kind2 == "numeric" and meta2["reward_abi"] == "numeric_flat_v1"
    assert callable(reward)
    # Compile path still works
    assert np.isfinite(compile_numeric_reward(source)(_obs(), np.zeros(2), _obs(0.5)))
