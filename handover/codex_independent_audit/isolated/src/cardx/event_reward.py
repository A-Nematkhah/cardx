"""Event-aware reward ABI (event_aware_v1) and fixed-task + progress reference.

Independent of Native and legacy flat numeric modes. Not policy-invariant PBRS.
Not a safety guarantee.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Mapping

import numpy as np

from cardx.reward import RewardEvaluationError, _scalar_reward
from cardx.safety import clearance

REWARD_ABI = "event_aware_v1"
FIXED_TASK_VERSION = "fixed_task_v0"
REFERENCE_REWARD_ID = "fixed_task_v0__progress_clip025_v0"
PROGRESS_CLIP = 0.25
PROGRESS_SCALE = 2.0
UNSAFE_PENALTY = -20.0
SUCCESS_REWARD = 10.0


@dataclass(frozen=True)
class CanonicalEvents:
    """Factual transition events for reward evaluation (not policy observations)."""

    success: bool
    native_collision: bool
    geometric_overlap: bool
    timeout: bool
    terminated: bool
    truncated: bool
    minimum_clearance: float
    unsafe_event: bool
    step_safe_success: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "native_collision": self.native_collision,
            "geometric_overlap": self.geometric_overlap,
            "timeout": self.timeout,
            "terminated": self.terminated,
            "truncated": self.truncated,
            "minimum_clearance": float(self.minimum_clearance),
            "unsafe_event": self.unsafe_event,
            "step_safe_success": self.step_safe_success,
        }


def derive_terminated_truncated(done: bool, *, success: bool, native_collision: bool, timeout: bool) -> tuple[bool, bool]:
    """Preserve existing CARD-X termination / truncation semantics."""
    truncated = bool(done and timeout and not (success or native_collision))
    terminated = bool(done and not truncated)
    return terminated, truncated


def effective_replay_done(*, terminated: bool, truncated: bool) -> float:
    """SB3-compatible done used in TD targets after timeout masking."""
    raw_done = float(bool(terminated) or bool(truncated))
    time_limit_truncated = float(bool(truncated))
    return raw_done * (1.0 - time_limit_truncated)


def bootstrap_continuation_mask(*, terminated: bool, truncated: bool) -> float:
    return 1.0 - effective_replay_done(terminated=terminated, truncated=truncated)


def build_canonical_events(
    info: Mapping[str, Any],
    *,
    minimum_clearance: float,
    done: bool,
) -> CanonicalEvents:
    """Build canonical events from simulator info + post-step clearance."""
    success = bool(info.get("success"))
    native_collision = bool(info.get("collided"))
    timeout = bool(info.get("timeout"))
    geometric_overlap = bool(minimum_clearance < 0.0)
    terminated, truncated = derive_terminated_truncated(
        done, success=success, native_collision=native_collision, timeout=timeout
    )
    unsafe = bool(native_collision or geometric_overlap)
    return CanonicalEvents(
        success=success,
        native_collision=native_collision,
        geometric_overlap=geometric_overlap,
        timeout=timeout,
        terminated=terminated,
        truncated=truncated,
        minimum_clearance=float(minimum_clearance),
        unsafe_event=unsafe,
        step_safe_success=bool(success and not unsafe),
    )


def events_from_archive_row(
    *,
    success: bool,
    native_collision: bool,
    geometric_overlap: bool,
    timeout: bool,
    terminated: bool,
    truncated: bool,
    minimum_clearance: float,
) -> CanonicalEvents:
    """Reconstruct canonical events from recorded archive columns."""
    if bool(terminated) and bool(truncated):
        raise ValueError("Invalid archive events: terminated and truncated both true")
    unsafe = bool(native_collision or geometric_overlap)
    success = bool(success)
    return CanonicalEvents(
        success=success,
        native_collision=bool(native_collision),
        geometric_overlap=bool(geometric_overlap),
        timeout=bool(timeout),
        terminated=bool(terminated),
        truncated=bool(truncated),
        minimum_clearance=float(minimum_clearance),
        unsafe_event=unsafe,
        step_safe_success=bool(success and not unsafe),
    )


def fixed_task_reward(events: CanonicalEvents) -> tuple[float, str]:
    """R_fixed_task with unsafe precedence over success."""
    if events.unsafe_event:
        return UNSAFE_PENALTY, "unsafe"
    if events.success:
        return SUCCESS_REWARD, "step_safe_success"
    return 0.0, "else"


def progress_shaping(pre_obs, next_obs, events: CanonicalEvents) -> float:
    """F_progress = 2 * clip(d_pre - d_next, ±0.25); zero on unsafe/success."""
    if events.unsafe_event or events.success:
        return 0.0
    pre = np.asarray(pre_obs, dtype=np.float64)
    nxt = np.asarray(next_obs, dtype=np.float64)
    d_pre = float(np.linalg.norm(pre[0:2] - pre[4:6]))
    d_next = float(np.linalg.norm(nxt[0:2] - nxt[4:6]))
    return float(PROGRESS_SCALE * np.clip(d_pre - d_next, -PROGRESS_CLIP, PROGRESS_CLIP))


def compose_total_reward(pre_obs, action, next_obs, events: CanonicalEvents) -> tuple[float, dict[str, float]]:
    """R_total = R_fixed_task + F_progress. Action unused by the reference composer."""
    _ = action
    fixed, tag = fixed_task_reward(events)
    shaping = progress_shaping(pre_obs, next_obs, events)
    total = float(fixed + shaping)
    components = {
        "fixed_task": float(fixed),
        "progress_shaping": float(shaping),
        "tag_unsafe": 1.0 if tag == "unsafe" else 0.0,
        "tag_step_safe_success": 1.0 if tag == "step_safe_success" else 0.0,
    }
    return total, components


def reference_reward_identity() -> dict[str, str]:
    payload = {
        "reward_abi": REWARD_ABI,
        "fixed_task_version": FIXED_TASK_VERSION,
        "reward_id": REFERENCE_REWARD_ID,
        "unsafe_penalty": UNSAFE_PENALTY,
        "success_reward": SUCCESS_REWARD,
        "progress_scale": PROGRESS_SCALE,
        "progress_clip": PROGRESS_CLIP,
    }
    digest = sha256(repr(sorted(payload.items())).encode("utf-8")).hexdigest()
    return {**{k: str(v) for k, v in payload.items()}, "composer_sha256": digest}


class EventAwareReward:
    """Callable reward used by SACEnvironment when reward_mode == event_aware_v1."""

    def __init__(self, reward_id: str = REFERENCE_REWARD_ID):
        if reward_id != REFERENCE_REWARD_ID:
            raise ValueError(f"Unsupported event-aware reward_id: {reward_id}")
        self.reward_id = reward_id
        self.abi = REWARD_ABI
        self.identity = reference_reward_identity()

    def __call__(self, pre_obs, action, next_obs, events: CanonicalEvents):
        total, components = compose_total_reward(pre_obs, action, next_obs, events)
        return total, components

    def evaluate_scalar(self, pre_obs, action, next_obs, events: CanonicalEvents) -> float:
        return _scalar_reward(self(pre_obs, action, next_obs, events))


def make_event_aware_reward(reward_id: str = REFERENCE_REWARD_ID) -> EventAwareReward:
    return EventAwareReward(reward_id=reward_id)


def sac_td_target(*, reward: float, gamma: float, next_value: float, continuation_mask: float) -> float:
    """One-step soft target used by acceptance tests (not full twin-Q SAC)."""
    return float(reward + gamma * continuation_mask * next_value)


def build_events_from_sim(sim, info: Mapping[str, Any], done: bool) -> CanonicalEvents:
    return build_canonical_events(info, minimum_clearance=float(clearance(sim)), done=done)


class EpisodeCleanSuccessTracker:
    """Independent episode-level aggregation (not used inside the reward)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.episode_success = False
        self.episode_unsafe = False
        self.steps = 0

    def observe(self, events: CanonicalEvents):
        self.steps += 1
        self.episode_unsafe = self.episode_unsafe or events.unsafe_event
        if events.success:
            self.episode_success = True

    @property
    def episode_clean_success(self) -> bool:
        return bool(self.episode_success and not self.episode_unsafe)
