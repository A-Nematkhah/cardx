"""Offline regression for physical waste accounting monotonicity."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.accounting_integrity import (
    PhysicalWasteLedger,
    assert_no_downward_physical_reconcile,
    physical_attempted_with_waste,
)


def test_waste_remains_charged_and_monotonic(tmp_path: Path):
    ledger = PhysicalWasteLedger(tmp_path / "budget")
    ledger.record(
        attempt_id="attempt-treatment-0003",
        used={"train_probe": 617, "development": 0, "reconstruction": 0},
        reason="post-checkpoint RAM abort",
        metadata={"transition_head": 40617, "cursor": 40000},
    )
    waste = ledger.totals()
    assert waste["train_probe"] == 617
    journal_used = {"train_probe": 300000, "development": 9236, "reconstruction": 46}
    physical = physical_attempted_with_waste(journal_used, waste)
    assert physical["train_probe"] == 300617
    assert_no_downward_physical_reconcile(physical, physical)
    with pytest.raises(ValueError, match="decreased"):
        assert_no_downward_physical_reconcile(physical, journal_used)


def test_h1_block1_corrected_excess_receipt_matches_constants():
    root = Path(__file__).resolve().parents[1]
    corrected = root / "handover/phase_h1_review_closure/CORRECTED_PHYSICAL_RESOURCE_ACCOUNTING.json"
    waste = root / "handover/phase_h1_execution_v1/WASTED_POST_CHECKPOINT_INTERACTIONS.json"
    if not corrected.is_file() or not waste.is_file():
        pytest.skip("closure receipts not present")
    doc = json.loads(corrected.read_text(encoding="utf-8"))
    wasted = json.loads(waste.read_text(encoding="utf-8"))
    assert doc["treatment"]["known_unauthorized_excess_over_300k_ceiling"] == 617
    assert doc["treatment"]["known_minimum_physical_training_consumption"] == 300617
    assert doc["treatment"]["total_recorded_gradient_updates"] == 300517
    assert doc["corrected_compliance"]["physical_budget_compliance"] == "NONCOMPLIANT_UNAUTHORIZED_EXCESS_617"
    assert wasted["original_used"]["train_probe"] == 617
    assert doc["does_not_retroactively_authorize_excess"] is True
