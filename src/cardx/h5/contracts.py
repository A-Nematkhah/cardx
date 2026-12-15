"""H5-v0.1 frozen contracts: versions, thresholds, decision codes (offline only)."""
from __future__ import annotations

from enum import Enum

H5_VERSION = "h5_selective_refinement_v0.1"
DECISION_SPEC_VERSION = "h5_decision_v0.1_uncalibrated"
FEEDBACK_SCHEMA_VERSION = "h5_feedback_evidence_v0.1"
LINEAGE_SCHEMA_VERSION = "h5_lineage_v0.1"
THRESHOLD_UNITS = {
    "clean_count": "episodes_out_of_20",
    "unsafe_count": "episodes_out_of_20",
    "median_normalized_goal_progress": "unitless_normalized_goal_progress",
    "safe_timeout_count": "episodes_out_of_20",
    "negative_safe_timeout_fraction": "fraction_of_safe_timeout_episodes",
}

# Frozen design thresholds — not tuned against historical results after freeze.
LOOK_SIZE = 20
SEVERE_UNSAFE_MIN = 16
ELIGIBLE_CLEAN_MIN = 9
ELIGIBLE_UNSAFE_MAX = 2
IMPROVE_CLEAN_DELTA = 2
IMPROVE_UNSAFE_DELTA = 2
IMPROVE_MEDIAN_PROGRESS_DELTA = 0.1
NARROW_CLEAN_MAX = 2
NARROW_UNSAFE_MAX = 2
NARROW_SAFE_TIMEOUT_MIN = 10

GOAL_COMPONENTS = frozenset(
    {"progress_delta@1", "progress_clip@1", "goal_distance_penalty@1"}
)
APPROVED_SELECTIVE_ADD = "progress_clip@1"
APPROVED_SELECTIVE_ADD_PARAMS = {"clip_m": 0.25}
APPROVED_SELECTIVE_ADD_WEIGHT = 2.0

# Patch ops supported as infrastructure; selective gate enables only ADD of approved goal term.
PATCH_OPS = frozenset({"ADD", "REMOVE", "REPLACE", "CHANGE_WEIGHT", "CHANGE_PARAM"})


class H5Error(ValueError):
    """Fail-closed H5 offline contract violation."""


class DecisionCode(str, Enum):
    HOLD_INCOMPARABLE_EVIDENCE = "HOLD_INCOMPARABLE_EVIDENCE"
    HOLD_MISSING_OR_STALE = "HOLD_MISSING_OR_STALE"
    HOLD_INTEGRITY = "HOLD_INTEGRITY"
    HOLD_SEVERE_UNSAFE = "HOLD_SEVERE_UNSAFE"
    NO_EDIT_EMPIRICALLY_ELIGIBLE = "NO_EDIT_EMPIRICALLY_ELIGIBLE"
    CONTINUE_OR_DEFER_IMPROVING = "CONTINUE_OR_DEFER_IMPROVING"
    ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION = "ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION"
    DEFER_UNRESOLVED = "DEFER_UNRESOLVED"


# Explicit rejects / deferred mechanisms (documented freeze).
REJECTED_OR_DEFERRED = (
    "SD-KRE_correlational_component_importance_as_causal",
    "URDP_nested_bayesian_optimization",
    "RF-Agent_full_MCTS",
    "RDA_VLM_feedback",
    "LaRes_elite_policy_critic_optimizer_transfer",
    "PEBBLE_in_place_reward_model_updates",
    "MLREF_population_evolution",
    "offline_reward_quality_ranking",
    "H3_unfreeze",
)
