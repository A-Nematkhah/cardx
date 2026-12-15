"""Gen1 final admission gates (worker preflight, matched seeds, campaign recovery)."""
from __future__ import annotations

from cardx.integrated.gen1_final_admission import run_final_admission_gates


def test_gen1_final_admission_gates(tmp_path):
    results = run_final_admission_gates(evidence=tmp_path / "evidence", run_root=tmp_path / "run")
    assert results["all_final_admission_gates"] is True
    assert results["worker_admission_ok"] is True
    assert results["matched_seeds"] is True
    assert results["donor_digest_ok"] is True
    assert results["simulator_interactions"] == 0
    assert results["provider_calls"] == 0
