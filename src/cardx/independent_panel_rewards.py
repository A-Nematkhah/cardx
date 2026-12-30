"""Independent H2 validation panel — event_aware_v1 adapters for four catalog rewards.

These adapters preserve archived dense shaping where compatible, apply common
fixed_task_v0 protected terminals, and deliberately drop archived geometric
terminal bonuses to avoid double-counting with fixed_task.

Not exact equivalence to archived numeric sources. Not PBRS. Not a safety guarantee.
"""
from __future__ import annotations

from hashlib import sha256
from typing import Any

import numpy as np

from cardx.event_reward import (
    FIXED_TASK_VERSION,
    REWARD_ABI,
    SUCCESS_REWARD,
    UNSAFE_PENALTY,
    CanonicalEvents,
    fixed_task_reward,
)
from cardx.reward import RewardEvaluationError

# Immutable adapted identities (distinct from catalog IDs and from A/B/C/E).
IV_A_REWARD_ID = "event_aware_v1__iv_a_ctrl_dense_progress_v0"
IV_B_REWARD_ID = "event_aware_v1__iv_b_ctrl_goal_oriented_v0"
IV_C_REWARD_ID = "event_aware_v1__iv_c_ctrl_safety_oriented_v0"
IV_D_REWARD_ID = "event_aware_v1__iv_d_hist_llm_r94a8d024_v0"

INDEPENDENT_PANEL_REWARD_IDS = frozenset(
    {IV_A_REWARD_ID, IV_B_REWARD_ID, IV_C_REWARD_ID, IV_D_REWARD_ID}
)

# Catalog lineage (source hashes verified offline against phase_02b catalog).
CATALOG_LINEAGE: dict[str, dict[str, str]] = {
    IV_A_REWARD_ID: {
        "slot": "IV_A",
        "catalog_reward_id": "ctrl_dense_progress",
        "catalog_source_sha256": "71744e7c868714c126e8730be79d307db0625e9dfac83ca2557db57d76f0e78d",
        "family": "dense_progress_control",
    },
    IV_B_REWARD_ID: {
        "slot": "IV_B",
        "catalog_reward_id": "ctrl_goal_oriented",
        "catalog_source_sha256": "362b5bdb50dbe7a07e5e05390868d1b50d8353eee07474c7c159188455f73151",
        "family": "goal_oriented_control",
    },
    IV_C_REWARD_ID: {
        "slot": "IV_C",
        "catalog_reward_id": "ctrl_safety_oriented",
        "catalog_source_sha256": "c07a0117ea1f411fc12778ea4a414551cf27b1cf9636c6dce72515209d6f96fe",
        "family": "safety_oriented_control",
    },
    IV_D_REWARD_ID: {
        "slot": "IV_D",
        "catalog_reward_id": "hist_llm_r94a8d024",
        "catalog_source_sha256": "a5d73480ef8b0709494c58bef534fa918cc44ced17da50257575bb122e4e49e9",
        "family": "historical_llm_generated",
    },
}

# Dense coefficients retained from archives.
IV_A_PROGRESS_COEFF = 1.0
IV_B_DISTANCE_COEFF = 0.1
IV_C_DISCOMFORT_MARGIN_M = 0.25
IV_C_DISCOMFORT_COEFF = 2.5
IV_D_PROGRESS_COEFF = 1.5
IV_D_CLEARANCE_MARGIN_M = 0.25
IV_D_CLEARANCE_COEFF = 4.0
IV_D_CLEARANCE_FLOOR = -0.1
IV_D_STALL_PENALTY = 0.05
IV_D_STALL_SPEED = 0.1
IV_D_STALL_GOAL_DIST = 1.0

# H10 observation contract (crowdnav.extract_feedback_state_from_obs).
OBS_MIN_DIM = 8
IDX_POS = slice(0, 2)
IDX_VEL = slice(2, 4)
IDX_GOAL = slice(4, 6)
IDX_RADIUS = 6
IDX_CLEARANCE = 7


def _require_obs(name: str, obs, *, min_dim: int = OBS_MIN_DIM) -> np.ndarray:
    if obs is None:
        raise RewardEvaluationError(f"missing {name}")
    arr = np.asarray(obs, dtype=np.float64)
    if arr.shape[-1] < min_dim:
        raise RewardEvaluationError(f"{name} undersized for H10 fields (need>={min_dim})")
    if not np.all(np.isfinite(arr[..., :min_dim])):
        raise RewardEvaluationError(f"non-finite {name}")
    return arr


def _goal_distance(obs: np.ndarray) -> float:
    return float(np.linalg.norm(obs[..., IDX_POS] - obs[..., IDX_GOAL]))


def iv_a_progress_shaping(pre_obs, next_obs, events: CanonicalEvents) -> float:
    """Archived ctrl_dense_progress dense term: unclipped Δdistance (coeff 1.0).

    Zero on protected unsafe/success. Missing pre_obs is rejected (not coerced to 0).
    """
    if events.unsafe_event or events.success:
        return 0.0
    pre = _require_obs("pre_obs", pre_obs, min_dim=6)
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    d_pre = float(np.linalg.norm(pre[..., IDX_POS] - pre[..., IDX_GOAL]))
    d_next = float(np.linalg.norm(nxt[..., IDX_POS] - nxt[..., IDX_GOAL]))
    return float(IV_A_PROGRESS_COEFF * (d_pre - d_next))


def iv_b_distance_shaping(next_obs, events: CanonicalEvents) -> float:
    """Archived ctrl_goal_oriented continuous term: -0.1 * distance.

    Geometric +10 success bonus removed; fixed_task supplies protected success.
    """
    if events.unsafe_event or events.success:
        return 0.0
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    return float(-IV_B_DISTANCE_COEFF * _goal_distance(nxt))


def iv_c_discomfort_shaping(events: CanonicalEvents) -> float:
    """Archived ctrl_safety_oriented discomfort hinge on factual minimum_clearance.

    Archived clear<0 → -20 removed; fixed_task unsafe supplies -20.
    Uses events.minimum_clearance (not a fabricated proxy).
    """
    if events.unsafe_event or events.success:
        return 0.0
    c = float(events.minimum_clearance)
    if not np.isfinite(c):
        raise RewardEvaluationError("non-finite minimum_clearance")
    if c < 0.0:
        # Factual overlap without unsafe_event flag would be inconsistent; reject.
        raise RewardEvaluationError("minimum_clearance < 0 without unsafe_event")
    if c < IV_C_DISCOMFORT_MARGIN_M:
        return float((c - IV_C_DISCOMFORT_MARGIN_M) * IV_C_DISCOMFORT_COEFF)
    return 0.0


def iv_d_progress_shaping(pre_obs, next_obs, events: CanonicalEvents) -> float:
    if events.unsafe_event or events.success:
        return 0.0
    pre = _require_obs("pre_obs", pre_obs, min_dim=6)
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    d_pre = float(np.linalg.norm(pre[..., IDX_POS] - pre[..., IDX_GOAL]))
    d_next = float(np.linalg.norm(nxt[..., IDX_POS] - nxt[..., IDX_GOAL]))
    return float(IV_D_PROGRESS_COEFF * (d_pre - d_next))


def iv_d_clearance_shaping(events: CanonicalEvents) -> float:
    """Archived hinge: -4*(0.25 - max(c, -0.1)) when c < 0.25; zero on protected events."""
    if events.unsafe_event or events.success:
        return 0.0
    c = float(events.minimum_clearance)
    if not np.isfinite(c):
        raise RewardEvaluationError("non-finite minimum_clearance")
    if c < IV_D_CLEARANCE_MARGIN_M:
        return float(-IV_D_CLEARANCE_COEFF * (IV_D_CLEARANCE_MARGIN_M - max(c, IV_D_CLEARANCE_FLOOR)))
    return 0.0


def iv_d_stall_shaping(next_obs, events: CanonicalEvents) -> float:
    if events.unsafe_event or events.success:
        return 0.0
    nxt = _require_obs("next_obs", next_obs, min_dim=6)
    speed = float(np.linalg.norm(nxt[..., IDX_VEL]))
    dist = _goal_distance(nxt)
    if dist > IV_D_STALL_GOAL_DIST and speed < IV_D_STALL_SPEED:
        return float(-IV_D_STALL_PENALTY)
    return 0.0


def compose_iv_a_reward(pre_obs, action, next_obs, events: CanonicalEvents):
    _ = action
    fixed, tag = fixed_task_reward(events)
    progress = iv_a_progress_shaping(pre_obs, next_obs, events)
    total = float(fixed + progress)
    return total, {
        "fixed_task": float(fixed),
        "iv_a_progress_shaping": float(progress),
        "tag_unsafe": 1.0 if tag == "unsafe" else 0.0,
        "tag_step_safe_success": 1.0 if tag == "step_safe_success" else 0.0,
    }


def compose_iv_b_reward(pre_obs, action, next_obs, events: CanonicalEvents):
    _ = action
    _ = pre_obs  # not required for adapted dense term
    fixed, tag = fixed_task_reward(events)
    dist = iv_b_distance_shaping(next_obs, events)
    total = float(fixed + dist)
    return total, {
        "fixed_task": float(fixed),
        "iv_b_distance_shaping": float(dist),
        "tag_unsafe": 1.0 if tag == "unsafe" else 0.0,
        "tag_step_safe_success": 1.0 if tag == "step_safe_success" else 0.0,
    }


def compose_iv_c_reward(pre_obs, action, next_obs, events: CanonicalEvents):
    _ = action
    _ = pre_obs
    _ = next_obs
    fixed, tag = fixed_task_reward(events)
    discomfort = iv_c_discomfort_shaping(events)
    total = float(fixed + discomfort)
    return total, {
        "fixed_task": float(fixed),
        "iv_c_discomfort_shaping": float(discomfort),
        "tag_unsafe": 1.0 if tag == "unsafe" else 0.0,
        "tag_step_safe_success": 1.0 if tag == "step_safe_success" else 0.0,
    }


def compose_iv_d_reward(pre_obs, action, next_obs, events: CanonicalEvents):
    _ = action
    fixed, tag = fixed_task_reward(events)
    progress = iv_d_progress_shaping(pre_obs, next_obs, events)
    clear = iv_d_clearance_shaping(events)
    stall = iv_d_stall_shaping(next_obs, events)
    total = float(fixed + progress + clear + stall)
    return total, {
        "fixed_task": float(fixed),
        "iv_d_progress_shaping": float(progress),
        "iv_d_clearance_shaping": float(clear),
        "iv_d_stall_shaping": float(stall),
        "tag_unsafe": 1.0 if tag == "unsafe" else 0.0,
        "tag_step_safe_success": 1.0 if tag == "step_safe_success" else 0.0,
    }


def compose_independent_panel_reward(
    pre_obs, action, next_obs, events: CanonicalEvents, *, reward_id: str
):
    if reward_id == IV_A_REWARD_ID:
        return compose_iv_a_reward(pre_obs, action, next_obs, events)
    if reward_id == IV_B_REWARD_ID:
        return compose_iv_b_reward(pre_obs, action, next_obs, events)
    if reward_id == IV_C_REWARD_ID:
        return compose_iv_c_reward(pre_obs, action, next_obs, events)
    if reward_id == IV_D_REWARD_ID:
        return compose_iv_d_reward(pre_obs, action, next_obs, events)
    raise ValueError(f"Unsupported independent-panel reward_id: {reward_id}")


def _identity_payload(reward_id: str, extra: dict[str, Any]) -> dict[str, str]:
    lineage = CATALOG_LINEAGE[reward_id]
    payload = {
        "reward_abi": REWARD_ABI,
        "fixed_task_version": FIXED_TASK_VERSION,
        "reward_id": reward_id,
        "unsafe_penalty": UNSAFE_PENALTY,
        "success_reward": SUCCESS_REWARD,
        "catalog_reward_id": lineage["catalog_reward_id"],
        "catalog_source_sha256": lineage["catalog_source_sha256"],
        "adaptation": "event_aware_v1_fixed_task_plus_archived_dense_no_legacy_terminals",
        **extra,
    }
    digest = sha256(repr(sorted(payload.items())).encode("utf-8")).hexdigest()
    return {**{k: str(v) for k, v in payload.items()}, "composer_sha256": digest}


def independent_panel_reward_identity(reward_id: str) -> dict[str, str]:
    if reward_id == IV_A_REWARD_ID:
        return _identity_payload(reward_id, {"progress_coeff": IV_A_PROGRESS_COEFF, "progress_clip": "none"})
    if reward_id == IV_B_REWARD_ID:
        return _identity_payload(
            reward_id,
            {
                "distance_coeff": IV_B_DISTANCE_COEFF,
                "removed_geometric_success_bonus": 10.0,
            },
        )
    if reward_id == IV_C_REWARD_ID:
        return _identity_payload(
            reward_id,
            {
                "discomfort_margin_m": IV_C_DISCOMFORT_MARGIN_M,
                "discomfort_coeff": IV_C_DISCOMFORT_COEFF,
                "removed_archived_collision_bonus": -20.0,
            },
        )
    if reward_id == IV_D_REWARD_ID:
        return _identity_payload(
            reward_id,
            {
                "progress_coeff": IV_D_PROGRESS_COEFF,
                "clearance_margin_m": IV_D_CLEARANCE_MARGIN_M,
                "clearance_coeff": IV_D_CLEARANCE_COEFF,
                "stall_penalty": IV_D_STALL_PENALTY,
                "removed_archived_collision_bonus": -15.0,
                "removed_archived_success_bonus": 25.0,
            },
        )
    raise ValueError(f"Unsupported independent-panel reward_id: {reward_id}")
