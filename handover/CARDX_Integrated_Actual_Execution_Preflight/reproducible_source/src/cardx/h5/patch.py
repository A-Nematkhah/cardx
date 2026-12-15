"""Typed single-operation reward patch through H4 parser (offline mock only)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import Any, Mapping

from cardx.h4.composer import modular_reward_identity, registry_digest
from cardx.h4.contracts import (
    ARCHIVE_ONLY,
    MAX_COMPONENTS,
    ModularRewardSpec,
    ModularSpecError,
    SCHEMA_VERSION,
    TermSpec,
    parse_modular_spec,
)
from cardx.h5.contracts import (
    APPROVED_SELECTIVE_ADD,
    APPROVED_SELECTIVE_ADD_PARAMS,
    APPROVED_SELECTIVE_ADD_WEIGHT,
    GOAL_COMPONENTS,
    H5Error,
    PATCH_OPS,
)


@dataclass(frozen=True)
class PatchOp:
    operation: str  # ADD | REMOVE | REPLACE | CHANGE_WEIGHT | CHANGE_PARAM
    component: str
    params: Mapping[str, float] | None = None
    weight: float | None = None
    replace_with: Mapping[str, Any] | None = None

    def __post_init__(self) -> None:
        from types import MappingProxyType

        if self.params is not None:
            object.__setattr__(
                self,
                "params",
                MappingProxyType({str(k): float(self.params[k]) for k in sorted(self.params)}),
            )
        if self.replace_with is not None:
            object.__setattr__(self, "replace_with", MappingProxyType(dict(self.replace_with)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation": self.operation,
            "component": self.component,
            "params": None if self.params is None else {k: float(self.params[k]) for k in sorted(self.params)},
            "weight": None if self.weight is None else float(self.weight),
            "replace_with": None if self.replace_with is None else dict(self.replace_with),
        }


@dataclass(frozen=True)
class PatchResult:
    parent_spec_sha256: str
    parent_executable_sha256: str
    child_spec: ModularRewardSpec
    child_identity: Mapping[str, str]
    patch: PatchOp
    patch_digest: str
    registry_sha256: str
    no_op: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "parent_spec_sha256": self.parent_spec_sha256,
            "parent_executable_sha256": self.parent_executable_sha256,
            "child_spec": self.child_spec.to_dict(),
            "child_spec_sha256": self.child_spec.content_digest(),
            "child_identity": dict(self.child_identity),
            "patch": self.patch.to_dict(),
            "patch_digest": self.patch_digest,
            "registry_sha256": self.registry_sha256,
            "no_op": self.no_op,
        }


def _patch_digest(op: PatchOp) -> str:
    return sha256(
        json.dumps(op.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def selective_goal_add_allowed(decision_selective: bool, parent: ModularRewardSpec) -> bool:
    """Selective gate: only ADD approved goal term when decision permits and parent lacks all goal terms."""
    if not decision_selective:
        return False
    names = {t.component for t in parent.components}
    if names & GOAL_COMPONENTS:
        return False
    return True


def make_selective_goal_add_patch() -> PatchOp:
    return PatchOp(
        operation="ADD",
        component=APPROVED_SELECTIVE_ADD,
        params=dict(APPROVED_SELECTIVE_ADD_PARAMS),
        weight=float(APPROVED_SELECTIVE_ADD_WEIGHT),
    )


def apply_typed_patch(
    parent: ModularRewardSpec,
    op: PatchOp,
    *,
    expected_parent_digest: str | None = None,
    expected_evidence_digest: str | None = None,
    bound_evidence_digest: str | None = None,
    allow_selective_only: bool = False,
) -> PatchResult:
    """Apply exactly one typed operation; reparse via H4; parent unchanged."""
    if op.operation not in PATCH_OPS:
        raise H5Error(f"unsupported patch operation: {op.operation}")
    parent_digest = parent.content_digest()
    parent_ident = modular_reward_identity(parent)
    if expected_parent_digest is not None and expected_parent_digest != parent_digest:
        raise H5Error("mismatched parent digest")
    if expected_evidence_digest is not None:
        if bound_evidence_digest is None or bound_evidence_digest != expected_evidence_digest:
            raise H5Error("stale or mismatched evidence digest")
    if allow_selective_only:
        if op.operation != "ADD" or op.component != APPROVED_SELECTIVE_ADD:
            raise H5Error("selective gate permits only ADD of approved goal component")
        if not selective_goal_add_allowed(True, parent):
            raise H5Error("selective ADD not permitted for this parent")
        if dict(op.params or {}) != dict(APPROVED_SELECTIVE_ADD_PARAMS):
            raise H5Error("selective ADD params must match approved defaults")
        if float(op.weight or 0.0) != float(APPROVED_SELECTIVE_ADD_WEIGHT):
            raise H5Error("selective ADD weight must match approved default")

    terms = [TermSpec(t.component, dict(t.params), t.weight) for t in parent.components]
    names = [t.component for t in terms]

    if op.operation == "ADD":
        if op.component in ARCHIVE_ONLY:
            raise H5Error("archive-only component not allowed")
        if op.component in names:
            raise H5Error("duplicate component")
        if len(terms) >= MAX_COMPONENTS:
            raise H5Error("component list would exceed max")
        if op.params is None or op.weight is None:
            raise H5Error("ADD requires params and weight")
        terms.append(TermSpec(op.component, dict(op.params), float(op.weight)))
    elif op.operation == "REMOVE":
        if op.component not in names:
            raise H5Error("REMOVE target missing")
        if len(terms) <= 1:
            raise H5Error("cannot REMOVE last component")
        terms = [t for t in terms if t.component != op.component]
    elif op.operation == "REPLACE":
        if op.component not in names:
            raise H5Error("REPLACE target missing")
        if not op.replace_with:
            raise H5Error("REPLACE requires replace_with")
        new_term = TermSpec(
            str(op.replace_with["component"]),
            dict(op.replace_with["params"]),
            float(op.replace_with["weight"]),
        )
        if new_term.component in ARCHIVE_ONLY:
            raise H5Error("archive-only component not allowed")
        out: list[TermSpec] = []
        for t in terms:
            if t.component == op.component:
                out.append(new_term)
            else:
                if t.component == new_term.component:
                    raise H5Error("REPLACE would duplicate component")
                out.append(t)
        terms = out
    elif op.operation == "CHANGE_WEIGHT":
        if op.component not in names:
            raise H5Error("CHANGE_WEIGHT target missing")
        if op.weight is None:
            raise H5Error("CHANGE_WEIGHT requires weight")
        terms = [
            TermSpec(t.component, dict(t.params), float(op.weight) if t.component == op.component else t.weight)
            for t in terms
        ]
    elif op.operation == "CHANGE_PARAM":
        if op.component not in names:
            raise H5Error("CHANGE_PARAM target missing")
        if not op.params:
            raise H5Error("CHANGE_PARAM requires params")
        terms = [
            TermSpec(
                t.component,
                {**dict(t.params), **dict(op.params)} if t.component == op.component else dict(t.params),
                t.weight,
            )
            for t in terms
        ]
    else:
        raise H5Error(f"unhandled operation: {op.operation}")

    payload = {"schema_version": SCHEMA_VERSION, "components": [t.to_dict() for t in terms]}
    try:
        child = parse_modular_spec(payload, allow_archive_only=False)
    except ModularSpecError as exc:
        raise H5Error(f"H4 validation rejected child: {exc}") from exc

    child_digest = child.content_digest()
    no_op = child_digest == parent_digest
    if no_op:
        raise H5Error("no-op patch rejected")

    # Canonical H4 mathematical identity (default reward_id from spec digest).
    # Provenance belongs in lineage, not in composer_sha256.
    child_identity = modular_reward_identity(child)
    if modular_reward_identity(child)["composer_sha256"] != child_identity["composer_sha256"]:
        raise H5Error("child identity non-deterministic")
    reg = registry_digest()
    # Executable registry must remain the same catalog.
    if child_identity["registry_sha256"] != parent_ident["registry_sha256"]:
        raise H5Error("unexpected executable registry change")

    return PatchResult(
        parent_spec_sha256=parent_digest,
        parent_executable_sha256=parent_ident["composer_sha256"],
        child_spec=child,
        child_identity=MappingProxyType(dict(child_identity)),
        patch=op,
        patch_digest=_patch_digest(op),
        registry_sha256=reg,
        no_op=False,
    )
