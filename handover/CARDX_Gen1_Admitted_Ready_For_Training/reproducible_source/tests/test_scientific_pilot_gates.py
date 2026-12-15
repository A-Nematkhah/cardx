"""Offline scientific pilot selection/verification path (zero simulator)."""
from __future__ import annotations

from cardx.integrated.scientific_pilot import run_offline_scientific_gates


def test_offline_scientific_gates(tmp_path):
    results = run_offline_scientific_gates(tmp_path / "evidence")
    assert results["all_offline_scientific_gates"] is True
    assert results["verified_ok"] is True
    assert results["verification_failed"] is True
    assert results["abstention"] is True
    assert results["second_generation_blocked"] is True
    assert results["provider_calls"] == 0
