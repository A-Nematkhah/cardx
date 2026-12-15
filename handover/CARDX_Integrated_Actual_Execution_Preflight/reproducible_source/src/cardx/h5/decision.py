"""Ordered H5-v0.1 decision rule — pure recommendation, not authorization."""
from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import Any, Mapping

from cardx.h4.contracts import ModularRewardSpec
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
from cardx.h5.feedback import (
    EVIDENCE_OPERATIONAL,
    FeedbackEvidence,
    LookSummary,
    build_look_summary,
    paired_looks_compatible,
)


def _freeze_map(d: Mapping[str, Any]) -> MappingProxyType[str, Any]:
    return MappingProxyType({str(k): v for k, v in d.items()})


@dataclass(frozen=True)
class DecisionReceipt:
    code: DecisionCode
    version: str
    h5_version: str
    threshold_units: Mapping[str, str]
    look_a: Mapping[str, Any]
    look_b: Mapping[str, Any]
    components_present: tuple[str, ...]
    goal_term_present: bool
    selective_add_permitted: bool
    is_authorization: bool
    heuristic_not_causal: bool
    notes: str
    parent_spec_sha256: str
    parent_executable_sha256: str
    evidence_digest_a: str
    evidence_digest_b: str
    operational: bool
    decision_digest: str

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
            "parent_spec_sha256": self.parent_spec_sha256,
            "parent_executable_sha256": self.parent_executable_sha256,
            "evidence_digest_a": self.evidence_digest_a,
            "evidence_digest_b": self.evidence_digest_b,
            "operational": self.operational,
            "decision_digest": self.decision_digest,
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


def _decision_digest(payload: Mapping[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "decision_digest"}
    return sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


def decide_refinement(
    look_a: FeedbackEvidence,
    look_b: FeedbackEvidence,
    *,
    parent_spec: ModularRewardSpec,
    parent_executable_sha256: str,
    integrity_hold: bool = False,
    missing_or_stale: bool = False,
    require_operational: bool = False,
) -> DecisionReceipt:
    """Exact ordered priority. Parent components derived from verified parent_spec only."""
    if parent_spec.content_digest() != look_a.reward_spec_sha256 and require_operational:
        # Operational path: evidence reward identity must match parent content digest.
        raise H5Error("parent_spec digest mismatch vs evidence reward_spec_sha256")
    if require_operational:
        if look_a.executable_sha256 != parent_executable_sha256 or look_b.executable_sha256 != parent_executable_sha256:
            raise H5Error("parent executable identity mismatch vs evidence")
        if look_a.evidence_class != EVIDENCE_OPERATIONAL or look_b.evidence_class != EVIDENCE_OPERATIONAL:
            raise H5Error("retrospective/mock evidence cannot authorize operational refinement")

    components = tuple(t.component for t in parent_spec.components)
    goal_present = bool(set(components) & GOAL_COMPONENTS)
    operational = bool(
        require_operational
        and look_a.allows_operational_refinement
        and look_b.allows_operational_refinement
    )

    def _receipt(code: DecisionCode, notes: str, *, selective: bool = False) -> DecisionReceipt:
        try:
            sa, sb = build_look_summary(look_a), build_look_summary(look_b)
            da, db = _summary_dict(sa), _summary_dict(sb)
        except Exception:  # noqa: BLE001
            da, db = {"error": "unavailable"}, {"error": "unavailable"}
        # Selective permission only when operational AND code allows.
        selective_ok = bool(selective and operational and code == DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION)
        payload = {
            "code": code.value,
            "version": DECISION_SPEC_VERSION,
            "h5_version": H5_VERSION,
            "threshold_units": dict(THRESHOLD_UNITS),
            "look_a": da,
            "look_b": db,
            "components_present": list(components),
            "goal_term_present": goal_present,
            "selective_add_permitted": selective_ok,
            "is_authorization": False,
            "heuristic_not_causal": True,
            "notes": notes,
            "parent_spec_sha256": parent_spec.content_digest(),
            "parent_executable_sha256": parent_executable_sha256,
            "evidence_digest_a": look_a.evidence_digest,
            "evidence_digest_b": look_b.evidence_digest,
            "operational": operational,
        }
        digest = _decision_digest(payload)
        return DecisionReceipt(
            code=code,
            version=DECISION_SPEC_VERSION,
            h5_version=H5_VERSION,
            threshold_units=_freeze_map(THRESHOLD_UNITS),
            look_a=_freeze_map(da),
            look_b=_freeze_map(db),
            components_present=components,
            goal_term_present=goal_present,
            selective_add_permitted=selective_ok,
            is_authorization=False,
            heuristic_not_causal=True,
            notes=notes,
            parent_spec_sha256=parent_spec.content_digest(),
            parent_executable_sha256=parent_executable_sha256,
            evidence_digest_a=look_a.evidence_digest,
            evidence_digest_b=look_b.evidence_digest,
            operational=operational,
            decision_digest=digest,
        )

    if integrity_hold:
        return _receipt(DecisionCode.HOLD_INTEGRITY, "integrity hold before scientific refinement")
    if missing_or_stale:
        return _receipt(DecisionCode.HOLD_MISSING_OR_STALE, "missing/stale identity or evidence")
    if look_a.missing_fields or look_b.missing_fields:
        return _receipt(DecisionCode.HOLD_MISSING_OR_STALE, "explicit missing fields present")

    try:
        paired_looks_compatible(look_a, look_b, require_operational=require_operational)
    except H5Error as exc:
        return _receipt(DecisionCode.HOLD_INCOMPARABLE_EVIDENCE, str(exc))

    sa = build_look_summary(look_a)
    sb = build_look_summary(look_b)

    if sb.unsafe >= SEVERE_UNSAFE_MIN:
        return _receipt(
            DecisionCode.HOLD_SEVERE_UNSAFE,
            f"latest unsafe={sb.unsafe} >= {SEVERE_UNSAFE_MIN}; H2 retains execution authority",
        )

    if sb.clean >= ELIGIBLE_CLEAN_MIN and sb.unsafe <= ELIGIBLE_UNSAFE_MAX:
        return _receipt(
            DecisionCode.NO_EDIT_EMPIRICALLY_ELIGIBLE,
            "current look meets empirical eligibility; no scientific edit",
        )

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

    if not goal_present and _narrow_trigger(sa) and _narrow_trigger(sb):
        return _receipt(
            DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION,
            "narrow persistent missing-goal-component trigger; one ADD proposal may occupy a future slot",
            selective=True,
        )

    return _receipt(
        DecisionCode.DEFER_UNRESOLVED,
        "no selective trigger; defer without inventing an edit",
    )
