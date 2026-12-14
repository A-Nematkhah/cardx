"""Authorization immutability — unauthorized mutations must fail closed."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.auth_seal import (
    AuthorizationImmutabilityError,
    assert_journal_reserve_limits_match,
    assert_limits_unchanged,
    assert_no_cross_resource_substitution,
    assert_same_authorization_identity,
    refuse_budget_extension,
    seal_authorization,
    verify_authorization_digest,
)


def _auth(limits=None):
    return seal_authorization(
        {
            "authorization_id": "test-auth",
            "experiment_id": "test-exp",
            "interaction_limits": limits
            or {"train_probe": 1_208_000, "development": 144_000, "reconstruction": 8_000},
        }
    )


def test_digest_roundtrip():
    auth = _auth()
    assert verify_authorization_digest(auth) == auth["authorization_sha256"]


def test_unauthorized_train_ceiling_increase():
    sealed = _auth()["interaction_limits"]
    with pytest.raises(AuthorizationImmutabilityError):
        assert_limits_unchanged(sealed, {**sealed, "train_probe": 1_250_000})


def test_unauthorized_authorization_replacement():
    sealed = _auth()
    other = seal_authorization({**sealed, "authorization_id": "other"})
    with pytest.raises(AuthorizationImmutabilityError):
        assert_same_authorization_identity(sealed, other)


def test_historical_reservation_mutation_detected(tmp_path: Path):
    sealed = _auth()
    path = tmp_path / "attempts.jsonl"
    row = {
        "kind": "reserve",
        "attempt_id": "train_x",
        "limits": {"train_probe": 1_250_000, "development": 144_000, "reconstruction": 8_000},
        "reserved": {"train_probe": 1, "development": 0, "reconstruction": 0},
    }
    path.write_text(json.dumps(row, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(AuthorizationImmutabilityError):
        assert_journal_reserve_limits_match(path, sealed["interaction_limits"])


def test_cross_resource_substitution_forbidden():
    with pytest.raises(AuthorizationImmutabilityError):
        assert_no_cross_resource_substitution(
            request={"train_probe": 50_000},
            remaining={"train_probe": 10_000, "development": 100_000, "reconstruction": 8_000},
        )


def test_refuse_budget_extension():
    with pytest.raises(AuthorizationImmutabilityError):
        refuse_budget_extension()


def test_tampered_digest_field():
    auth = _auth()
    bad = dict(auth)
    bad["authorization_sha256"] = "0" * 64
    with pytest.raises(AuthorizationImmutabilityError):
        verify_authorization_digest(bad)
