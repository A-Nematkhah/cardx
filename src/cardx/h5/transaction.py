"""Operational H5 refinement transaction — binds decision, patch, lineage, generation slot."""
from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from cardx.auth_seal import AuthorizationImmutabilityError, verify_authorization_digest
from cardx.h4.composer import modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec
from cardx.h4.generation import REQUIRED_SLOTS
from cardx.h5.contracts import DecisionCode, H5Error
from cardx.h5.decision import DecisionReceipt, decide_refinement
from cardx.h5.durable_ledger import DurableRefinementLedger
from cardx.h5.feedback import EVIDENCE_OPERATIONAL, FeedbackEvidence
from cardx.h5.generation_adapter import admit_with_optional_h5_child, build_next_generation_envelope
from cardx.h5.lineage import publish_lineage_atomic, seal_lineage
from cardx.h5.patch import PatchResult, apply_typed_patch, make_selective_goal_add_patch

# Process-local fallback only when no durable root is provided (unit tests of decision wiring).
_COMPLETED_REVIEWS: set[str] = set()
_DEFAULT_LEDGER: DurableRefinementLedger | None = None


def reset_operational_review_ledger_for_tests(ledger_root: Path | str | None = None) -> None:
    global _DEFAULT_LEDGER
    _COMPLETED_REVIEWS.clear()
    if ledger_root is not None:
        root = Path(ledger_root)
        if root.exists():
            for p in root.glob("h5_refinement*"):
                p.unlink()
        _DEFAULT_LEDGER = DurableRefinementLedger(root)
    else:
        _DEFAULT_LEDGER = None


def set_default_refinement_ledger(root: Path | str | None) -> DurableRefinementLedger | None:
    global _DEFAULT_LEDGER
    if root is None:
        _DEFAULT_LEDGER = None
        return None
    _DEFAULT_LEDGER = DurableRefinementLedger(root)
    return _DEFAULT_LEDGER


@dataclass(frozen=True)
class RefinementTransaction:
    review_id: str
    generation_id: str
    candidate_slot: str
    authorized_generation_boundary: str
    parent_spec_sha256: str
    parent_executable_sha256: str
    evidence_digest_a: str
    evidence_digest_b: str
    decision_digest: str
    decision_spec_version: str
    approved_operation: Mapping[str, Any]
    registry_sha256: str
    child_spec_sha256: str
    child_executable_sha256: str
    lineage_digest: str
    transaction_digest: str
    authorizes_training: bool
    authorizes_generation: bool
    authorizes_release: bool
    authorization_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "review_id": self.review_id,
            "generation_id": self.generation_id,
            "candidate_slot": self.candidate_slot,
            "authorized_generation_boundary": self.authorized_generation_boundary,
            "parent_spec_sha256": self.parent_spec_sha256,
            "parent_executable_sha256": self.parent_executable_sha256,
            "evidence_digest_a": self.evidence_digest_a,
            "evidence_digest_b": self.evidence_digest_b,
            "decision_digest": self.decision_digest,
            "decision_spec_version": self.decision_spec_version,
            "approved_operation": dict(self.approved_operation),
            "registry_sha256": self.registry_sha256,
            "child_spec_sha256": self.child_spec_sha256,
            "child_executable_sha256": self.child_executable_sha256,
            "lineage_digest": self.lineage_digest,
            "transaction_digest": self.transaction_digest,
            "authorizes_training": False,
            "authorizes_generation": False,
            "authorizes_release": False,
            "authorization_sha256": self.authorization_sha256,
        }


def _tx_digest(body: Mapping[str, Any]) -> str:
    payload = {k: v for k, v in body.items() if k != "transaction_digest"}
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


def verify_generation_authorization(
    authorization: Mapping[str, Any],
    *,
    generation_id: str,
    candidate_slot: str,
    parent_spec_sha256: str,
    child_executable_sha256: str | None,
    review_boundary_id: str,
) -> str:
    """Verify sealed external authorization — not a second resource authority."""
    try:
        digest = verify_authorization_digest(authorization)
    except AuthorizationImmutabilityError as exc:
        raise H5Error(f"generation authorization invalid: {exc}") from exc
    if not authorization.get("generation_authorized"):
        raise H5Error("authorization does not permit generation boundary")
    if str(authorization.get("generation_id") or "") != generation_id:
        raise H5Error("authorization generation_id mismatch")
    permitted = authorization.get("permitted_slots") or ()
    if candidate_slot not in set(permitted):
        raise H5Error("candidate_slot not permitted by authorization")
    if str(authorization.get("parent_spec_sha256") or "") != parent_spec_sha256:
        raise H5Error("authorization parent_spec_sha256 mismatch")
    if str(authorization.get("review_boundary_id") or "") != review_boundary_id:
        raise H5Error("authorization review_boundary_id mismatch")
    expected_child = authorization.get("expected_child_executable_sha256")
    if expected_child is not None and child_executable_sha256 is not None:
        if str(expected_child) != child_executable_sha256:
            raise H5Error("authorization child identity mismatch")
    boundary = str(authorization.get("authorized_generation_boundary") or "")
    if not boundary:
        raise H5Error("authorized_generation_boundary missing from sealed authorization")
    return digest


def execute_operational_refinement_transaction(
    *,
    review_id: str,
    generation_id: str,
    candidate_slot: str,
    parent_spec: ModularRewardSpec,
    look_a: FeedbackEvidence,
    look_b: FeedbackEvidence,
    independent_mock_a: ModularRewardSpec,
    independent_mock_b: ModularRewardSpec,
    generation_authorization: Mapping[str, Any],
    ledger: DurableRefinementLedger | None = None,
    registry_sha256: str | None = None,
) -> dict[str, Any]:
    """Narrow operational path: authentic ALLOW decision → one child occupying one of three slots.

    Never authorizes training, generation creation, or release.
    At most one successful transaction per review_id (durable across processes when ledger set).
    """
    if candidate_slot not in REQUIRED_SLOTS:
        raise H5Error(f"candidate_slot must be one of {REQUIRED_SLOTS}")
    if not generation_id:
        raise H5Error("generation_id required")
    if look_a.evidence_class != EVIDENCE_OPERATIONAL or look_b.evidence_class != EVIDENCE_OPERATIONAL:
        raise H5Error("operational refinement requires operational_verified evidence")
    if look_a.review_boundary_id != look_b.review_boundary_id:
        raise H5Error("paired looks must share review_boundary_id")
    if review_id != look_a.review_boundary_id:
        raise H5Error("review_id must bind to verified review_boundary_id")

    parent_ident = modular_reward_identity(parent_spec)
    parent_exec = parent_ident["composer_sha256"]
    parent_digest = parent_spec.content_digest()
    if look_a.reward_spec_sha256 != parent_digest:
        raise H5Error("evidence reward identity must equal verified parent spec digest")
    if look_a.executable_sha256 != parent_exec:
        raise H5Error("evidence executable identity must equal verified parent identity")

    auth_digest = verify_generation_authorization(
        generation_authorization,
        generation_id=generation_id,
        candidate_slot=candidate_slot,
        parent_spec_sha256=parent_digest,
        child_executable_sha256=None,  # verified after patch
        review_boundary_id=review_id,
    )
    authorized_generation_boundary = str(generation_authorization["authorized_generation_boundary"])

    active_ledger = ledger or _DEFAULT_LEDGER
    if active_ledger is not None:
        active_ledger.begin(
            review_id=review_id,
            review_boundary_id=look_a.review_boundary_id,
            evidence_digest_a=look_a.evidence_digest,
            evidence_digest_b=look_b.evidence_digest,
            generation_id=generation_id,
            candidate_slot=candidate_slot,
            parent_spec_sha256=parent_digest,
        )
    else:
        if review_id in _COMPLETED_REVIEWS:
            raise H5Error("at most one successful refinement transaction per review boundary")

    try:
        decision = decide_refinement(
            look_a,
            look_b,
            parent_spec=parent_spec,
            parent_executable_sha256=parent_exec,
            require_operational=True,
        )
        if decision.code != DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION:
            raise H5Error(
                f"operational child requires ALLOW_ONE_GOAL_TERM decision, got {decision.code.value}"
            )
        if not decision.selective_add_permitted or not decision.operational:
            raise H5Error("decision does not permit operational selective ADD")

        patch_result = apply_typed_patch(
            parent_spec,
            make_selective_goal_add_patch(),
            expected_parent_digest=parent_digest,
            expected_evidence_digest=look_b.evidence_digest,
            bound_evidence_digest=look_b.evidence_digest,
            allow_selective_only=True,
        )
        canon = modular_reward_identity(patch_result.child_spec)
        if dict(patch_result.child_identity) != canon:
            raise H5Error("patch child identity diverges from canonical H4 identity")
        if registry_sha256 is not None and patch_result.registry_sha256 != registry_sha256:
            raise H5Error("registry identity mismatch")

        # Re-verify authorization including child identity when predeclared.
        verify_generation_authorization(
            generation_authorization,
            generation_id=generation_id,
            candidate_slot=candidate_slot,
            parent_spec_sha256=parent_digest,
            child_executable_sha256=canon["composer_sha256"],
            review_boundary_id=review_id,
        )

        lineage = seal_lineage(
            review_id=review_id,
            patch_result=patch_result,
            evidence_digest=look_b.evidence_digest,
            authorization_reference=auth_digest,
            status="PROPOSED_OFFLINE_OPERATIONAL_BOUND",
        )
        if lineage.child_executable_sha256 != canon["composer_sha256"]:
            raise H5Error("lineage child executable identity mismatch")

        envelope = build_next_generation_envelope(
            independent_mock_a=independent_mock_a,
            independent_mock_b=independent_mock_b,
            refined_child=patch_result.child_spec,
            child_slot=candidate_slot,
        )
        admission = admit_with_optional_h5_child(envelope)
        slot_row = next(s for s in admission["receipt"]["slots"] if s["slot"] == candidate_slot)
        if slot_row.get("identity", {}).get("composer_sha256") != canon["composer_sha256"]:
            raise H5Error("generation admission replaced bound H5 child identity")
        if slot_row.get("spec_digest") != patch_result.child_spec.content_digest():
            raise H5Error("generation admission replaced bound H5 child spec")

        body = {
            "review_id": review_id,
            "generation_id": generation_id,
            "candidate_slot": candidate_slot,
            "authorized_generation_boundary": authorized_generation_boundary,
            "parent_spec_sha256": parent_digest,
            "parent_executable_sha256": parent_exec,
            "evidence_digest_a": look_a.evidence_digest,
            "evidence_digest_b": look_b.evidence_digest,
            "decision_digest": decision.decision_digest,
            "decision_spec_version": decision.version,
            "approved_operation": patch_result.patch.to_dict(),
            "registry_sha256": patch_result.registry_sha256,
            "child_spec_sha256": patch_result.child_spec.content_digest(),
            "child_executable_sha256": canon["composer_sha256"],
            "lineage_digest": lineage.lineage_digest,
            "authorization_sha256": auth_digest,
            "authorizes_training": False,
            "authorizes_generation": False,
            "authorizes_release": False,
        }
        digest = _tx_digest(body)
        tx = RefinementTransaction(
            review_id=review_id,
            generation_id=generation_id,
            candidate_slot=candidate_slot,
            authorized_generation_boundary=authorized_generation_boundary,
            parent_spec_sha256=parent_digest,
            parent_executable_sha256=parent_exec,
            evidence_digest_a=look_a.evidence_digest,
            evidence_digest_b=look_b.evidence_digest,
            decision_digest=decision.decision_digest,
            decision_spec_version=decision.version,
            approved_operation=MappingProxyType(patch_result.patch.to_dict()),
            registry_sha256=patch_result.registry_sha256,
            child_spec_sha256=body["child_spec_sha256"],
            child_executable_sha256=canon["composer_sha256"],
            lineage_digest=lineage.lineage_digest,
            transaction_digest=digest,
            authorizes_training=False,
            authorizes_generation=False,
            authorizes_release=False,
            authorization_sha256=auth_digest,
        )
        result = {
            "transaction": tx.to_dict(),
            "decision": decision.to_dict(),
            "patch": patch_result.to_dict(),
            "lineage": lineage.to_dict(),
            "generation_admission": admission,
            "child_identity": canon,
            "parent_unchanged_digest": parent_digest,
        }
        if active_ledger is not None:
            lineage_path = publish_lineage_atomic(lineage, active_ledger.root / "lineage" / lineage.lineage_digest)
            result["lineage_path"] = str(lineage_path)
            active_ledger.complete(review_id=review_id, transaction_digest=digest, payload=result["transaction"])
        else:
            _COMPLETED_REVIEWS.add(review_id)
        return result
    except Exception:
        if active_ledger is not None:
            # Leave claim in_flight for idempotent resume unless explicitly aborted by caller.
            pass
        raise


def reject_generic_patch_as_operational_bypass(decision: DecisionReceipt | None) -> None:
    if decision is None or not decision.selective_add_permitted:
        raise H5Error("generic typed patch is research-only; not an operational bypass")
