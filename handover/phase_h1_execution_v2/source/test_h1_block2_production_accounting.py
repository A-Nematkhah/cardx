"""Offline production-path tests for H1 Block 2 dual ceilings and waste integrity."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.accounting_integrity import (
    H1_BLOCK2_PHYSICAL_INTERACTIONS,
    H1_BLOCK2_PHYSICAL_CEILING,
    H1_BLOCK2_SCIENTIFIC_HORIZON,
    H1_BLOCK2_WASTE_ALLOWANCE,
    PhysicalWasteLedger,
    assert_no_downward_physical_reconcile,
    check_dual_ceiling_budget,
    dual_ceiling_interactions,
    physical_attempted_with_waste,
    refuse_downward_settlement_edit,
    uncommitted_train_delta,
)
from cardx.resources import BudgetExceeded, BudgetJournal
from cardx.scout import LIMITS, check_budget


def test_dual_ceiling_binding_and_enforcement(tmp_path: Path):
    approval = {
        "physical_training_ceiling": H1_BLOCK2_PHYSICAL_CEILING,
        "scientific_committed_horizon": H1_BLOCK2_SCIENTIFIC_HORIZON,
        "recovery_waste_allowance": H1_BLOCK2_WASTE_ALLOWANCE,
        "interactions": dict(H1_BLOCK2_PHYSICAL_INTERACTIONS),
    }
    assert dual_ceiling_interactions(approval) == H1_BLOCK2_PHYSICAL_INTERACTIONS
    journal = BudgetJournal(tmp_path / "budget", H1_BLOCK2_PHYSICAL_INTERACTIONS, create=True)
    with journal.reserve("seg-0001", maxima=dict(H1_BLOCK2_PHYSICAL_INTERACTIONS),
                         metadata={"arm": "treatment"}) as attempt:
        attempt.used["train_probe"] = 50000
        attempt.committed["train_probe"] = 50000
        attempt.used["development"] = 0
        attempt.committed["development"] = 0
        attempt.used["reconstruction"] = 0
        attempt.committed["reconstruction"] = 0
    snap = journal.snapshot()
    check_dual_ceiling_budget(snap, committed_step=50000, scientific_horizon=300000)
    # After spending 301000 physical with only 299000 committed, remaining cannot finish 300k.
    with journal.reserve("seg-0002", maxima=snap["remaining"], metadata={}) as attempt:
        attempt.used["train_probe"] = 251500  # total physical 301500
        attempt.committed["train_probe"] = 249000  # total committed 299000
        attempt.used["development"] = 0
        attempt.committed["development"] = 0
        attempt.used["reconstruction"] = 0
        attempt.committed["reconstruction"] = 0
    snap2 = journal.snapshot()
    assert snap2["attempted"]["train_probe"] == 301500
    assert snap2["committed"]["train_probe"] == 299000
    # Remaining physical 500 < need 1000 to finish scientific horizon.
    with pytest.raises(BudgetExceeded):
        check_dual_ceiling_budget(snap2, committed_step=299000, scientific_horizon=300000)


def test_waste_cannot_be_removed_and_resume_preserves_spend(tmp_path: Path):
    journal = BudgetJournal(tmp_path / "budget", H1_BLOCK2_PHYSICAL_INTERACTIONS, create=True)
    with journal.reserve("seg-0001", maxima=dict(H1_BLOCK2_PHYSICAL_INTERACTIONS), metadata={}) as attempt:
        attempt.used["train_probe"] = 40617
        attempt.committed["train_probe"] = 40000
        attempt.used["development"] = 0
        attempt.committed["development"] = 0
        attempt.used["reconstruction"] = 23
        attempt.committed["reconstruction"] = 0
    snap = journal.snapshot()
    assert uncommitted_train_delta(snap["settlements"]["seg-0001"]) == 617
    # Production path: uncommitted physical remains inside journal used (never stripped).
    # Waste ledger documents the superseded portion without double-charging.
    waste = PhysicalWasteLedger(tmp_path / "budget")
    waste.record(
        attempt_id="seg-0001",
        used={"train_probe": 617, "development": 0, "reconstruction": 0},
        reason="superseded post-checkpoint transitions on resume",
        metadata={"already_included_in_journal_used": True},
    )
    assert snap["attempted"]["train_probe"] == 40617
    assert waste.totals()["train_probe"] == 617
    # If waste had been improperly removed from the journal, reconstruct physical.
    stripped = {"train_probe": 40000, "development": 0, "reconstruction": 23}
    reconstructed = physical_attempted_with_waste(stripped, waste.totals())
    assert reconstructed["train_probe"] == 40617
    # Downward reconcile forbidden.
    with pytest.raises(ValueError):
        refuse_downward_settlement_edit(
            snap["settlements"]["seg-0001"]["used"],
            {"train_probe": 40000, "development": 0, "reconstruction": 23},
        )
    assert_no_downward_physical_reconcile(snap["attempted"], snap["attempted"])
    remaining_need = 300000 - 40000
    assert snap["remaining"]["train_probe"] == 302000 - 40617
    assert snap["remaining"]["train_probe"] >= remaining_need


def test_legacy_check_budget_unchanged_for_block1_limits():
    class L:
        wall_seconds = 14400
        settle_seconds = 60

    budget = {
        "unknown_reserved": {},
        "wall_seconds": 10,
        "remaining": dict(LIMITS),
        "attempted": {"train_probe": 0, "development": 0, "reconstruction": 0},
    }
    check_budget(budget, L(), step=0, dual_ceiling=False)


def test_block1_historical_pause_known_minimum_not_exact():
    root = Path(__file__).resolve().parents[1]
    corrected = root / "handover/phase_h1_review_closure/CORRECTED_PHYSICAL_RESOURCE_ACCOUNTING.json"
    if not corrected.is_file():
        pytest.skip("closure package missing")
    doc = json.loads(corrected.read_text(encoding="utf-8"))
    assert doc["treatment"]["known_minimum_physical_training_consumption"] == 300617
    # Closure amendment: matching heads do not prove zero unknown pause work.
    assert doc["does_not_retroactively_authorize_excess"] is True
