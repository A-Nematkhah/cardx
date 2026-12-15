"""Narrow authorization immutability helpers — fail closed, no self-granted extensions.

Budget extension of a running journal is intentionally unsupported. Prefer refusing
to continue over rewriting historical reservation rows or silently raising ceilings.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping


class AuthorizationImmutabilityError(PermissionError):
    """Unauthorized mutation or replacement of a sealed scientific authorization."""


def canonical_authorization_digest(auth: Mapping[str, Any]) -> str:
    """Digest of the authorization document excluding a stored digest field."""
    body = {k: v for k, v in auth.items() if k != "authorization_sha256"}
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def seal_authorization(auth: dict[str, Any]) -> dict[str, Any]:
    """Return a copy with authorization_sha256 bound to the immutable body."""
    out = dict(auth)
    digest = canonical_authorization_digest(out)
    out["authorization_sha256"] = digest
    return out


def verify_authorization_digest(auth: Mapping[str, Any]) -> str:
    stored = auth.get("authorization_sha256")
    computed = canonical_authorization_digest(auth)
    if not stored or stored != computed:
        raise AuthorizationImmutabilityError(
            "authorization_sha256 missing or does not match sealed document body"
        )
    return computed


def assert_limits_unchanged(sealed_limits: Mapping[str, int], proposed_limits: Mapping[str, int]) -> None:
    for key in ("train_probe", "development", "reconstruction"):
        if int(proposed_limits.get(key, -1)) != int(sealed_limits.get(key, -2)):
            raise AuthorizationImmutabilityError(
                f"unauthorized resource ceiling change for {key}: "
                f"sealed={sealed_limits.get(key)} proposed={proposed_limits.get(key)}"
            )


def assert_same_authorization_identity(sealed: Mapping[str, Any], candidate: Mapping[str, Any]) -> None:
    """Reject replacement of a sealed authorization with a different document."""
    sealed_digest = verify_authorization_digest(sealed)
    candidate_digest = canonical_authorization_digest(candidate)
    if candidate_digest != sealed_digest:
        raise AuthorizationImmutabilityError(
            "unauthorized authorization-document replacement "
            f"(sealed={sealed_digest[:16]}… candidate={candidate_digest[:16]}…)"
        )
    if candidate.get("authorization_sha256") not in (None, sealed_digest):
        if candidate.get("authorization_sha256") != candidate_digest:
            raise AuthorizationImmutabilityError("authorization digest field tampered")


def assert_journal_reserve_limits_match(attempts_jsonl: Path, sealed_limits: Mapping[str, int]) -> None:
    """Fail closed if any historical reserve row disagrees with the sealed ceilings."""
    if not attempts_jsonl.is_file():
        return
    expected = {
        "train_probe": int(sealed_limits["train_probe"]),
        "development": int(sealed_limits["development"]),
        "reconstruction": int(sealed_limits["reconstruction"]),
    }
    for line_no, line in enumerate(attempts_jsonl.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("kind") != "reserve":
            continue
        limits = row.get("limits") or {}
        for key, value in expected.items():
            if int(limits.get(key, -1)) != value:
                raise AuthorizationImmutabilityError(
                    f"historical reservation mutation or limit drift at line {line_no} "
                    f"attempt_id={row.get('attempt_id')} field={key} "
                    f"row={limits.get(key)} sealed={value}"
                )


def assert_no_cross_resource_substitution(
    *,
    request: Mapping[str, int],
    remaining: Mapping[str, int],
) -> None:
    """Spare evaluation/reconstruction capacity must not fund additional training."""
    train_need = int(request.get("train_probe") or 0)
    if train_need <= 0:
        return
    if train_need > int(remaining.get("train_probe") or 0):
        raise AuthorizationImmutabilityError(
            "train_probe exhausted; cross-resource substitution from "
            "development/reconstruction is forbidden"
        )


def refuse_budget_extension(*_args, **_kwargs) -> None:
    """Explicit refusal: extending a running authorization is unsupported."""
    raise AuthorizationImmutabilityError(
        "budget extension of a sealed running authorization is unsupported; "
        "seal a new researcher-authorized experiment instead of mutating ceilings"
    )


def bind_worker_authorization(
    *,
    sealed: Mapping[str, Any],
    worker_authorization_sha256: str,
    experiment_id: str | None = None,
) -> str:
    """Require worker digests to match the sealed authorization for this experiment."""
    digest = verify_authorization_digest(sealed)
    if worker_authorization_sha256 != digest:
        raise AuthorizationImmutabilityError(
            "worker authorization digest does not match sealed experiment authorization"
        )
    if experiment_id is not None and sealed.get("experiment_id") not in (None, experiment_id):
        raise AuthorizationImmutabilityError(
            "worker authorization experiment_id does not match sealed authorization"
        )
    return digest


def open_sealed_budget_journal(root: Path, sealed: Mapping[str, Any], *, create: bool = True):
    """Open BudgetJournal bound to an immutable sealed authorization document."""
    from cardx.resources import BudgetJournal

    verify_authorization_digest(sealed)
    limits = sealed.get("interaction_limits")
    if not isinstance(limits, Mapping):
        raise AuthorizationImmutabilityError("sealed authorization missing interaction_limits")
    return BudgetJournal(root, limits, create=create, sealed_authorization=dict(sealed))
