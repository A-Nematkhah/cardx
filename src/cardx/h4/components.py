"""Typed modular reward kernels (H4-v0.1). After fixed_task_v0; float64 scalar path."""
from __future__ import annotations

from typing import Mapping

import numpy as np

from cardx.event_reward import CanonicalEvents
from cardx.reward import RewardEvaluationError

# H10 observation contract (same indices as independent_panel_rewards / event_reward).
OBS_MIN_DIM = 8
IDX_POS = slice(0, 2)
IDX_VEL = slice(2, 4)
IDX_GOAL = slice(4, 6)


def _require_obs(name: str, obs, *, min_dim: int = 6) -> np.ndarray:
    if obs is None:
        raise RewardEvaluationError(f"missing {name}")
    arr = np.asarray(obs, dtype=np.float64)
    if arr.shape[-1] < min_dim:
        raise RewardEvaluationError(f"{name} undersized (need>={min_dim})")
    if not np.all(np.isfinite(arr[..., :min_dim])):
        raise RewardEvaluationError(f"non-finite {name}")
    return arr


def _goal_distance(obs: np.ndarray) -> float:
    return float(np.linalg.norm(obs[..., IDX_POS] - obs[..., IDX_GOAL]))


def progress_delta(pre_obs, next_obs) -> float:
    """formula: d_pre - d_post"""
    pre = _require_obs("pre_obs", pre_obs, min_dim=6)
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    return float(_goal_distance(pre) - _goal_distance(nxt))


def progress_clip(pre_obs, next_obs, *, clip_m: float) -> float:
    """formula: clip(d_pre-d_post, -clip_m, clip_m)"""
    delta = progress_delta(pre_obs, next_obs)
    c = float(clip_m)
    return float(np.clip(delta, -c, c))


def goal_distance_penalty(next_obs) -> float:
    """formula: -d_post"""
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    return float(-_goal_distance(nxt))


def clearance_linear(events: CanonicalEvents, *, margin_m: float, floor_m: float) -> float:
    """formula: -max(0, margin_m - max(c, floor_m))"""
    c = float(events.minimum_clearance)
    if not np.isfinite(c):
        raise RewardEvaluationError("non-finite minimum_clearance")
    return float(-max(0.0, float(margin_m) - max(c, float(floor_m))))


def clearance_normalized(events: CanonicalEvents, *, margin_m: float) -> float:
    """formula: -clip((margin_m - c) / margin_m, 0, 1)"""
    c = float(events.minimum_clearance)
    if not np.isfinite(c):
        raise RewardEvaluationError("non-finite minimum_clearance")
    margin = float(margin_m)
    return float(-np.clip((margin - c) / margin, 0.0, 1.0))


def clearance_quadratic(events: CanonicalEvents, *, margin_m: float) -> float:
    """formula registry: -max(0, margin_m - c)^2

    Compatibility with Reward C legacy: also zero when c < 0 (legacy gate).
    On ordinary non-overlap steps c >= 0; protected unsafe suppresses shaping.
    """
    c = float(events.minimum_clearance)
    if not np.isfinite(c):
        raise RewardEvaluationError("non-finite minimum_clearance")
    margin = float(margin_m)
    if c < 0.0:
        return 0.0
    gap = margin - c
    if gap <= 0.0:
        return 0.0
    return float(-(gap * gap))


def stall(next_obs, *, speed_m_s: float, goal_distance_m: float) -> float:
    """formula: -1 if speed < threshold and d_post > goal_distance else 0"""
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    speed = float(np.linalg.norm(nxt[..., IDX_VEL]))
    dist = _goal_distance(nxt)
    if speed < float(speed_m_s) and dist > float(goal_distance_m):
        return -1.0
    return 0.0


def legacy_absolute_alignment(next_obs) -> float:
    """Archive-only: dot(v, g) / (norm(g) + 1e-6) with absolute goal position."""
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    vel = nxt[..., IDX_VEL]
    goal_pos = nxt[..., IDX_GOAL]
    denom = float(np.linalg.norm(goal_pos) + 1e-6)
    return float(np.dot(vel, goal_pos) / denom)


def eval_component(
    name: str,
    *,
    pre_obs,
    next_obs,
    events: CanonicalEvents,
    params: Mapping[str, float],
) -> float:
    if name == "progress_delta@1":
        return progress_delta(pre_obs, next_obs)
    if name == "progress_clip@1":
        return progress_clip(pre_obs, next_obs, clip_m=params["clip_m"])
    if name == "goal_distance_penalty@1":
        return goal_distance_penalty(next_obs)
    if name == "clearance_linear@1":
        return clearance_linear(
            events, margin_m=params["margin_m"], floor_m=params["floor_m"]
        )
    if name == "clearance_normalized@1":
        return clearance_normalized(events, margin_m=params["margin_m"])
    if name == "clearance_quadratic@1":
        return clearance_quadratic(events, margin_m=params["margin_m"])
    if name == "stall@1":
        return stall(
            next_obs,
            speed_m_s=params["speed_m_s"],
            goal_distance_m=params["goal_distance_m"],
        )
    if name == "legacy_absolute_alignment@1":
        return legacy_absolute_alignment(next_obs)
    raise KeyError(f"unknown component: {name}")
