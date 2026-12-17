"""Gen1 final admission gates (worker preflight, matched seeds, campaign recovery)."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from cardx.h2.contracts import EXPECTED_DONOR_PATH
from cardx.h5.contracts import H5Error
from cardx.integrated.gen1_final_admission import run_final_admission_gates
from cardx.integrated.scientific_pilot import main


def test_gen1_final_admission_gates(tmp_path):
    run_root = tmp_path / "run"
    evidence = tmp_path / "evidence"
    donor = Path(os.environ.get("CARDX_AUDIT_EVIDENCE_ROOT", ".")) / EXPECTED_DONOR_PATH
    results = run_final_admission_gates(evidence=evidence, run_root=run_root, donor_path=str(donor.resolve()))
    assert results["all_final_admission_gates"] is True
    assert results["worker_admission_ok"] is True
    assert results["matched_seeds"] is True
    assert results["donor_digest_ok"] is True
    assert results["simulator_interactions"] == 0
    assert results["provider_calls"] == 0
    assert results["fixture_blocked_for_live"] is True
    assert not run_root.exists()
    assert {path.name for path in evidence.iterdir()} == {"FINAL_ADMISSION_GATES.json"}


def test_final_admission_refuses_existing_campaign(tmp_path):
    run_root = tmp_path / "run"
    run_root.mkdir()
    ledger = run_root / "campaign_resource_ledger.json"
    ledger.write_text("historical ledger", encoding="utf-8")
    with pytest.raises(H5Error, match="unused scratch"):
        run_final_admission_gates(evidence=tmp_path / "evidence", run_root=run_root)
    assert ledger.read_text(encoding="utf-8") == "historical ledger"


def test_execute_does_not_create_authorization_or_outputs(tmp_path):
    run = tmp_path / "run"
    evidence = tmp_path / "evidence"
    with pytest.raises(H5Error, match="explicit, existing researcher-approved authorization"):
        main(["--execute", "--run-root", str(run), "--evidence", str(evidence)])
    assert not run.exists()
    assert not evidence.exists()


def test_output_deletion_cannot_renew_gen1_launch(tmp_path):
    from cardx.integrated.live_driver import gen1_launch_ledger

    run = tmp_path / "run"
    run.mkdir()
    ledger = gen1_launch_ledger(run)
    grant = {"authorization_sha256": "a" * 64, "attempt_key": str(run.resolve()), "interactions": {}}
    ledger.seal_open(**grant)
    run.rmdir()
    with pytest.raises(PermissionError, match="already sealed"):
        gen1_launch_ledger(run).seal_open(**grant)


def test_admission_refuses_to_replace_prior_gate_report(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    report = evidence / "FINAL_ADMISSION_GATES.json"
    report.write_text("historical report", encoding="utf-8")
    with pytest.raises(H5Error, match="report already exists"):
        run_final_admission_gates(evidence=evidence, run_root=tmp_path / "run")
    assert report.read_text(encoding="utf-8") == "historical report"
