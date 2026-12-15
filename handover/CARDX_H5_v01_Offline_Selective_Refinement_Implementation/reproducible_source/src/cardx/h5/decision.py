"""Ordered H5-v0.1 decision rule — pure recommendation, not authorization."""
from __future__ import annotations

from dataclasses import dataclass
from typing import AbstractSet, Any

from cardx.h5.contracts import (
    DECISION_SPEC_VERSION,
    DecisionCode,
    ELIGIBLE_CLEAN_MIN,
    ELIGIBLE_UNSAFE_MAX,
    GOAL_COMPONENTS,
    H5Error,
    H5_VERSION,
    IMPROVE_CLEAN_DELTA,
    IMPROVE_MEDIAN_PROGRESS_DELTA,
    IMPROVE_UNSAFE_DELTA,
    NARROW_CLEAN_MAX,
    NARROW_SAFE_TIMEOUT_MIN,
    NARROW_UNSAFE_MAX,
    SEVERE_UNSAFE_MIN,
    THRESHOLD_UNITS,
)
from cardx.h5.feedback import FeedbackEvidence, LookSummary, build_look_summary, paired_looks_compatible


@dataclass(frozen=True)
class DecisionReceipt:
    code: DecisionCode
    version: str
    h5_version: str
    threshold_units: dict[str, str]
    look_a: dict[str, Any]
    look_b: dict[str, Any]
    components_present: tuple[str, ...]
    goal_term_present: bool
    selective_add_permitted: bool
    is_authorization: bool
    heuristic_not_causal: bool
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "version": self.version,
            "h5_version": self.h5_version,
            "threshold_units": dict(self.threshold_units),
            "look_a": dict(self.look_a),
            "look_b": dict(self.look_b),
            "components_present": list(self.components_present),
            "goal_term_present": self.goal_term_present,
            "selective_add_permitted": self.selective_add_permitted,
            "is_authorization": False,
            "heuristic_not_causal": True,
            "notes": self.notes,
        }


def _summary_dict(s: LookSummary) -> dict[str, Any]:
    return {
        "n": s.n,
        "clean": s.clean,
        "unsafe": s.unsafe,
        "safe_timeout": s.safe_timeout,
        "negative_safe_timeout": s.negative_safe_timeout,
        "median_progress": s.median_progress,
        "mean_progress": s.mean_progress,
        "evidence_digest": s.evidence_digest,
    }


def _narrow_trigger(s: LookSummary) -> bool:
    if s.clean > NARROW_CLEAN_MAX or s.unsafe > NARROW_UNSAFE_MAX:
        return False
    if s.safe_timeout < NARROW_SAFE_TIMEOUT_MIN:
        return False
    return (2 * s.negative_safe_timeout) >= s.safe_timeout


def decide_refinement(
    look_a: FeedbackEvidence,
    look_b: FeedbackEvidence,
    *,
    parent_components: AbstractSet[str],
    integrity_hold: bool = False,
    missing_or_stale: bool = False,
) -> DecisionReceipt:
    """Exact ordered priority from H5 design spec.

    1. Integrity / safety hold
    2. Empirical eligibility => no edit
    3. Descriptive improvement => continue/defer
    4. Narrow persistent missing-goal trigger => one proposal allowed
    5. Otherwise defer

    Never authorizes training, generation, or release.
    """
    components = tuple(sorted(parent_components))
    goal_present = bool(set(parent_components) & GOAL_COMPONENTS)

    def _receipt(code: DecisionCode, notes: str, *, selective: bool = False) -> DecisionReceipt:
        # Summaries may be unavailable on early holds.
        try:
            sa, sb = build_look_summary(look_a), build_look_summary(look_b)
            da, db = _summary_dict(sa), _summary_dict(sb)
        except Exception:  # noqa: BLE001
            da, db = {"error": "unavailable"}, {"error": "unavailable"}
        return DecisionReceipt(
            code=code,
            version=DECISION_SPEC_VERSION,
            h5_version=H5_VERSION,
            threshold_units=dict(THRESHOLD_UNITS),
            look_a=da,
            look_b=db,
            components_present=components,
            goal_term_present=goal_present,
            selective_add_permitted=selective,
            is_authorization=False,
            heuristic_not_causal=True,
            notes=notes,
        )

    if integrity_hold:
        return _receipt(DecisionCode.HOLD_INTEGRITY, "integrity hold before scientific refinement")
    if missing_or_stale:
        return _receipt(DecisionCode.HOLD_MISSING_OR_STALE, "missing/stale identity or evidence")
    if look_a.missing_fields or look_b.missing_fields:
        return _receipt(DecisionCode.HOLD_MISSING_OR_STALE, "explicit missing fields present")

    try:
        paired_looks_compatible(look_a, look_b)
    except H5Error as exc:
        return _receipt(DecisionCode.HOLD_INCOMPARABLE_EVIDENCE, str(exc))

    sa = build_look_summary(look_a)
    sb = build_look_summary(look_b)

    # 1b. Severe unsafe on latest look
    if sb.unsafe >= SEVERE_UNSAFE_MIN:
        return _receipt(
            DecisionCode.HOLD_SEVERE_UNSAFE,
            f"latest unsafe={sb.unsafe} >= {SEVERE_UNSAFE_MIN}; H2 retains execution authority",
        )

    # 2. Empirical eligibility
    if sb.clean >= ELIGIBLE_CLEAN_MIN and sb.unsafe <= ELIGIBLE_UNSAFE_MAX:
        return _receipt(
            DecisionCode.NO_EDIT_EMPIRICALLY_ELIGIBLE,
            "current look meets empirical eligibility; no scientific edit",
        )

    # 3. Descriptive improvement heuristic
    improving = (
        (sb.clean - sa.clean) >= IMPROVE_CLEAN_DELTA
        or (sa.unsafe - sb.unsafe) >= IMPROVE_UNSAFE_DELTA
        or (sb.median_progress - sa.median_progress) >= IMPROVE_MEDIAN_PROGRESS_DELTA
    )
    if improving:
        return _receipt(
            DecisionCode.CONTINUE_OR_DEFER_IMPROVING,
            "descriptive improvement observed; continue or defer — not causal confidence",
        )

    # 4. Narrow missing-goal trigger (both looks)
    if (
        not goal_present
        and _narrow_trigger(sa)
        and _narrow_trigger(sb)
    ):
        return _receipt(
            DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION,
            "narrow persistent missing-goal-component trigger; one ADD proposal may occupy a future slot",
            selective=True,
        )

    # 5. Otherwise defer
    return _receipt(
        DecisionCode.DEFER_UNRESOLVED,
        "no selective trigger; defer without inventing an edit",
    )
