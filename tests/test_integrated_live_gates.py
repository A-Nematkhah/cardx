"""Mandatory offline gates for integrated live smoke (zero simulator)."""
from __future__ import annotations

from cardx.integrated.live_smoke import run_offline_gates


def test_mandatory_offline_admission_gates(tmp_path):
    results = run_offline_gates(tmp_path / "evidence")
    assert results["all_mandatory_offline_gates"] is True
    assert results["episode_max_steps"] == 200
    assert results["future_observation_blocked"] is True
    assert results["missing_budget_blocks_dispatch"] is True
    assert results["gen2_without_allocation_blocked"] is True
    assert results["engineering_fixture_not_operational"] is True
    assert results["mismatched_verification_rejected"] is True
