"""RQ-1 engineering acceptance tests for event_aware_v1 (mostly offline / low-cost)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from cardx.event_reward import (
    REFERENCE_REWARD_ID,
    CanonicalEvents,
    EpisodeCleanSuccessTracker,
    bootstrap_continuation_mask,
    compose_total_reward,
    effective_replay_done,
    events_from_archive_row,
    fixed_task_reward,
    make_event_aware_reward,
    progress_shaping,
    sac_td_target,
)
from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import RelabelCache, event_aware_reference_spec, native_reference_spec
from cardx.experience.sb3_adapter import SharedReplayBuffer
from cardx.reward import compile_numeric_reward

ENV = "crowdnav-h10-obs116-act2"
PROGRESS = Path("handover/phase_02b/candidates/ctrl_dense_progress.py")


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


def test_event_truth_table_fixed_task_precedence():
    cases = [
        (_events(native_collision=True), -20.0, "unsafe"),
        (_events(geometric_overlap=True, minimum_clearance=-0.1), -20.0, "unsafe"),
        (_events(success=True, geometric_overlap=True, minimum_clearance=-0.05), -20.0, "unsafe"),
        (_events(success=True, native_collision=True), -20.0, "unsafe"),
        (_events(success=True), 10.0, "step_safe_success"),
        (_events(), 0.0, "else"),
        (_events(timeout=True, truncated=True), 0.0, "else"),
    ]
    for events, expected, tag in cases:
        value, got_tag = fixed_task_reward(events)
        assert value == expected and got_tag == tag


def test_progress_shaping_zero_on_protected_and_clip():
    pre, nxt = _obs(1.0), _obs(0.5)  # progress +0.5 → clip 0.25 → F=0.5
    assert progress_shaping(pre, nxt, _events()) == pytest.approx(0.5)
    assert progress_shaping(pre, nxt, _events(success=True)) == 0.0
    assert progress_shaping(pre, nxt, _events(geometric_overlap=True, minimum_clearance=-0.1)) == 0.0
    # Safe timeout retains shaping
    assert progress_shaping(pre, nxt, _events(timeout=True, truncated=True)) == pytest.approx(0.5)


def test_geo_only_unsafe_timeout_masks_and_sac_target():
    events = _events(
        geometric_overlap=True, minimum_clearance=-0.05,
        timeout=True, truncated=True, terminated=False,
    )
    total, _ = compose_total_reward(_obs(), np.zeros(2, np.float32), _obs(), events)
    assert total == -20.0
    assert events.terminated is False and events.truncated is True
    eff = effective_replay_done(terminated=False, truncated=True)
    cont = bootstrap_continuation_mask(terminated=False, truncated=True)
    assert eff == 0.0 and cont == 1.0
    target = sac_td_target(reward=-20.0, gamma=0.99, next_value=5.0, continuation_mask=cont)
    assert target == pytest.approx(-15.05)


def test_collision_at_timeout_is_effective_done():
    # terminated=True, truncated=False, timeout=True → done must remain 1
    assert effective_replay_done(terminated=True, truncated=False) == 1.0
    assert bootstrap_continuation_mask(terminated=True, truncated=False) == 0.0


def test_episode_clean_success_vs_step_safe_success():
    tracker = EpisodeCleanSuccessTracker()
    # StepSafeSuccess mid-episode, then later geo overlap → EpisodeCleanSuccess false
    ok = _events(success=True)
    assert ok.step_safe_success
    tracker.observe(ok)
    assert tracker.episode_clean_success
    tracker.observe(_events(geometric_overlap=True, minimum_clearance=-0.1))
    assert not tracker.episode_clean_success


def test_event_aware_cache_identity_invalidation():
    spec = event_aware_reference_spec()
    cache = RelabelCache(spec)
    assert spec.reward_id == REFERENCE_REWARD_ID
    bank = ExperienceBank.from_arrays(
        bank_id="ev", replicate_id="r", partition="training", env_contract=ENV,
        pre_obs=np.stack([_obs(1.0), _obs(1.0)]),
        actions=np.zeros((2, 2), np.float32),
        next_obs=np.stack([_obs(0.7), _obs(0.7)]),
        terminated=np.array([False, True]),
        truncated=np.array([False, False]),
        timeout=np.array([False, False]),
        success=np.array([False, True]),
        sim_collision=np.array([False, False]),
        geometric_overlap=np.array([False, False]),
        minimum_clearance=np.array([0.5, 0.5]),
    )
    v0 = cache.label_batch(bank, np.array([0, 1]))
    assert cache.misses == 2
    v1 = cache.label_batch(bank, np.array([0, 1]))
    assert cache.hits == 2 and np.array_equal(v0, v1)
    assert v1[1] == np.float32(10.0)
    state = cache.export_state()
    cache.invalidate()
    assert len(cache._cache) == 0
    other = RelabelCache(spec)
    other.load_state(state)
    assert other.hits == 2


def test_native_reference_not_relabelable():
    with pytest.raises(Exception):
        RelabelCache(native_reference_spec())


def test_shared_replay_uses_truncated_not_raw_timeout():
    gym = pytest.importorskip("gymnasium")
    # Collision + timeout: terminated, not truncated → effective done must be 1
    n = 4
    bank = ExperienceBank.from_arrays(
        bank_id="mask", replicate_id="r", partition="training", env_contract=ENV,
        pre_obs=np.stack([_obs() for _ in range(n)]),
        actions=np.zeros((n, 2), np.float32),
        next_obs=np.stack([_obs() for _ in range(n)]),
        terminated=np.array([True, False, False, False]),
        truncated=np.array([False, True, False, False]),
        timeout=np.array([True, True, False, False]),  # raw timeout on both terminal rows
        success=np.zeros(n, dtype=bool),
        sim_collision=np.array([True, False, False, False]),
        geometric_overlap=np.array([False, True, False, False]),
        minimum_clearance=np.array([0.1, -0.05, 0.5, 0.5]),
        original_sac_reward=np.array([-20, -20, 0, 0], dtype=np.float32),
    )
    cache = RelabelCache(event_aware_reference_spec())
    buf = SharedReplayBuffer(
        8, gym.spaces.Box(-10, 10, (116,), np.float32), gym.spaces.Box(-1, 1, (2,), np.float32),
        device="cpu", handle_timeout_termination=True,
        shared_bank=bank, shared_ratio=1.0, relabel_cache=cache, sampler_seed=0,
    )
    samples = buf._shared_samples(np.array([0, 1]))
    assert float(samples.dones[0, 0]) == 1.0  # collision terminates
    assert float(samples.dones[1, 0]) == 0.0  # geo-only timeout continues
    assert float(samples.rewards[0, 0]) == -20.0
    assert float(samples.rewards[1, 0]) == -20.0


@pytest.mark.parametrize("path_exists", [True])
def test_legacy_numeric_compile_unchanged(path_exists):
    if not PROGRESS.is_file():
        pytest.skip("progress candidate missing")
    source = PROGRESS.read_text(encoding="utf-8")
    from cardx.reward import _scalar_reward
    reward = compile_numeric_reward(source)
    pre, nxt = _obs(2.0), _obs(1.5)
    action = np.array([0.1, 0.0], np.float32)
    a = np.float32(_scalar_reward(reward(pre, action, nxt)))
    b = np.float32(_scalar_reward(reward(pre, action, nxt)))
    assert a == b and np.isfinite(a)


def test_events_from_archive_rejects_both_terminal_flags():
    with pytest.raises(ValueError):
        events_from_archive_row(
            success=False, native_collision=False, geometric_overlap=False,
            timeout=True, terminated=True, truncated=True, minimum_clearance=0.1,
        )


def test_reference_reward_callable():
    r = make_event_aware_reward()
    total, components = r(_obs(1.0), np.zeros(2, np.float32), _obs(0.5), _events())
    assert components["progress_shaping"] == pytest.approx(0.5)
    assert total == pytest.approx(0.5)
