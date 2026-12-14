"""Authorization enforcement on H2 scientific paths (synthetic journals, no sim)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.auth_seal import (
    AuthorizationImmutabilityError,
    assert_no_cross_resource_substitution,
    bind_worker_authorization,
    open_sealed_budget_journal,
    refuse_budget_extension,
    seal_authorization,
    verify_authorization_digest,
)
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter
from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode
from cardx.h2.engine import LiveExecutionDenied
from cardx.h2.registry import admit_search
from cardx.h2.source import bind_existing_frozen_donor
from cardx.independent_panel_rewards import IV_A_REWARD_ID
from cardx.resources import BudgetExceeded, BudgetJournal


def _sealed(limits=None, **extra):
    body = {
        "authorized": True,
        "scope": "H2_LIVE_OR_SMOKE",
        "live_execution_enabled": True,
        "require_immutable_digest": True,
        "authorization_id": "iv-auth",
        "experiment_id": "h2-iv-test",
        "interaction_limits": limits
        or {"train_probe": 1000, "development": 100, "reconstruction": 50},
        **extra,
    }
    return seal_authorization(body)


def _state(tmp_path: Path):
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = [
        ArmSpec(
            "IV_A",
            IV_A_REWARD_ID,
            "b" * 64,
            "L_A",
            0,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
        )
    ]
    return admit_search(
        search_id="auth-path",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=arms,
        donor=donor,
        live_execution_enabled=False,
    )


def test_adapter_rejects_tampered_digest(tmp_path: Path):
    auth = _sealed()
    auth["authorization_sha256"] = "0" * 64
    path = tmp_path / "auth.json"
    path.write_text(json.dumps(auth), encoding="utf-8")
    state = _state(tmp_path)
    state.live_execution_enabled = True
    # Bypass admit_search live gate for unit path: construct adapter against enabled flag.
    adapter = LiveExecutionAdapter(
        state,
        tmp_path / "run",
        LiveAdapterConfig(authorization_path=path, require_live_flag=True),
    )
    # admit_search may have forced live false; set after construction for this unit check.
    adapter.state.live_execution_enabled = True
    with pytest.raises(LiveExecutionDenied):
        adapter._require_authorization()


def test_adapter_rejects_replaced_document_with_matching_self_digest(tmp_path: Path):
    """Rewriting both body and digest must not invent new permission vs a sealed original."""
    original = _sealed()
    replaced = seal_authorization({**original, "interaction_limits": {**original["interaction_limits"], "train_probe": 999999}})
    # Local file looks internally consistent, but differs from the experiment-sealed original.
    path = tmp_path / "auth.json"
    path.write_text(json.dumps(replaced), encoding="utf-8")
    with pytest.raises(AuthorizationImmutabilityError):
        bind_worker_authorization(
            sealed=original,
            worker_authorization_sha256=replaced["authorization_sha256"],
            experiment_id="h2-iv-test",
        )


def test_sealed_journal_rejects_ceiling_change_and_extension(tmp_path: Path):
    sealed = _sealed()
    journal = open_sealed_budget_journal(tmp_path / "budget", sealed, create=True)
    with pytest.raises(AuthorizationImmutabilityError):
        journal.refuse_budget_extension()
    # Opening with raised limits against the same sealed auth fails.
    with pytest.raises(AuthorizationImmutabilityError):
        BudgetJournal(
            tmp_path / "budget2",
            {**sealed["interaction_limits"], "train_probe": 5000},
            create=True,
            sealed_authorization=sealed,
        )


def test_historical_mutation_and_cross_resource_and_exhaustion(tmp_path: Path):
    from cardx.resources import account_step

    sealed = _sealed(limits={"train_probe": 100, "development": 50, "reconstruction": 10})
    journal = open_sealed_budget_journal(tmp_path / "budget", sealed, create=True)
    with journal.reserve(
        "train_1",
        maxima={"train_probe": 100, "development": 0, "reconstruction": 0},
        metadata={"purpose": "h2_calibration_train"},
    ) as attempt:
        for _ in range(100):
            account_step("train_probe")
        attempt.mark_committed(train_probe=100)
    snap = journal.snapshot()
    assert snap["remaining"]["train_probe"] == 0
    with pytest.raises(BudgetExceeded):
        with journal.reserve(
            "train_2",
            maxima={"train_probe": 1, "development": 0, "reconstruction": 0},
            metadata={"purpose": "h2_calibration_train"},
        ):
            pass
    with pytest.raises(AuthorizationImmutabilityError):
        assert_no_cross_resource_substitution(
            request={"train_probe": 1},
            remaining=snap["remaining"],
        )
    # Mutate a historical reserve row and reopen → fail closed.
    lines = (tmp_path / "budget" / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[0])
    row["limits"]["train_probe"] = 999
    (tmp_path / "budget" / "attempts.jsonl").write_text(
        json.dumps(row, sort_keys=True) + "\n" + "\n".join(lines[1:]) + ("\n" if lines[1:] else ""),
        encoding="utf-8",
    )
    with pytest.raises(AuthorizationImmutabilityError):
        open_sealed_budget_journal(tmp_path / "budget", sealed, create=False)


def test_recovery_cannot_bind_foreign_digest():
    sealed = _sealed()
    with pytest.raises(AuthorizationImmutabilityError):
        bind_worker_authorization(
            sealed=sealed,
            worker_authorization_sha256="f" * 64,
            experiment_id="h2-iv-test",
        )


def test_refuse_budget_extension_explicit():
    with pytest.raises(AuthorizationImmutabilityError):
        refuse_budget_extension()


def test_verify_digest_roundtrip():
    sealed = _sealed()
    assert verify_authorization_digest(sealed) == sealed["authorization_sha256"]
