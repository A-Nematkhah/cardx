"""Focused offline regression for post-smoke integrity corrections (no simulator)."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from cardx.auth_seal import seal_authorization
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_ledger import (
    check_campaign_headroom,
    load_campaign_ledger,
    record_campaign_event,
)
from cardx.integrated.external_llm_interface import (
    admit_external_generation,
    export_input_packet,
    load_external_response_envelope,
)
from cardx.integrated.live_driver import resolve_genuine_checkpoint_digest
from cardx.integrated.live_smoke import main as live_smoke_main
from cardx.resources import BudgetExceeded
from cardx.transitions import write_json


def test_resolve_checkpoint_rejects_missing_and_mismatch(tmp_path: Path):
    with pytest.raises(H5Error, match="missing genuine checkpoint"):
        resolve_genuine_checkpoint_digest(run_root=tmp_path, candidate_id="c0", train_age=1000)

    cand = tmp_path / "candidates" / "c0" / "checkpoints" / "ckpt-1"
    cand.mkdir(parents=True)
    ckpt = {"training_steps": 1000}
    (cand / "checkpoint.json").write_text(json.dumps(ckpt), encoding="utf-8")
    digest = sha256((cand / "checkpoint.json").read_bytes()).hexdigest()
    # Wrong synthetic-style digest must not be accepted without matching file hash.
    write_json(
        tmp_path / "candidates" / "c0" / "checkpoint_link.json",
        {
            "version": 1,
            "path": "checkpoints/ckpt-1",
            "cursor": {"step": 1000, "head": True},
            "checkpoint_sha256": "a" * 64,
        },
    )
    with pytest.raises(H5Error, match="verification failed"):
        resolve_genuine_checkpoint_digest(run_root=tmp_path, candidate_id="c0", train_age=1000)

    write_json(
        tmp_path / "candidates" / "c0" / "checkpoint_link.json",
        {
            "version": 1,
            "path": "checkpoints/ckpt-1",
            "cursor": {"step": 1000, "head": True},
            "checkpoint_sha256": digest,
        },
    )
    resolved = resolve_genuine_checkpoint_digest(run_root=tmp_path, candidate_id="c0", train_age=1000)
    assert resolved["checkpoint_digest"] == digest


def test_execute_without_authorization_fails_closed(tmp_path: Path, monkeypatch):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    write_json(evidence / "OFFLINE_ADMISSION_GATES.json", {"all_mandatory_offline_gates": True})
    run_root = tmp_path / "run"
    run_root.mkdir()
    with pytest.raises(H5Error, match="requires --authorization"):
        live_smoke_main(
            [
                "--run-root",
                str(run_root),
                "--evidence",
                str(evidence),
                "--execute",
            ]
        )


def test_execute_missing_auth_file_fails_closed(tmp_path: Path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    write_json(evidence / "OFFLINE_ADMISSION_GATES.json", {"all_mandatory_offline_gates": True})
    run_root = tmp_path / "run"
    run_root.mkdir()
    missing = tmp_path / "no_auth.json"
    with pytest.raises(H5Error, match="fail-closed"):
        live_smoke_main(
            [
                "--authorization",
                str(missing),
                "--run-root",
                str(run_root),
                "--evidence",
                str(evidence),
                "--execute",
            ]
        )


def test_campaign_ledger_persists_and_enforces(tmp_path: Path):
    auth = seal_authorization(
        {
            "authorized": True,
            "scope": "H2_LIVE_OR_SMOKE",
            "execution_mode": "LIVE_SMOKE",
            "live_execution_enabled": True,
            "h3_enabled": False,
            "component_cache": "OFF",
            "authorizes_policy_release": False,
            "require_immutable_digest": True,
            "interaction_limits": {"train_probe": 100, "development": 200, "reconstruction": 50},
            "development_episode_ceiling": 5,
            "verification_episode_ceiling": 5,
            "committed_training_ceiling": 80,
            "attempted_gradient_update_ceiling": 90,
            "wall_ceiling_seconds": 100,
            "cpu_ceiling_seconds": 100,
            "elapsed_ceiling_seconds": 200,
            "peak_process_tree_ram_bytes": 1 << 30,
            "max_additional_disk_bytes": 1 << 20,
            "provider_calls": 0,
        }
    )
    record_campaign_event(
        tmp_path,
        auth,
        event="train",
        delta={"committed_training": 50, "physical_training_interactions": 50, "attempted_gradient_updates": 50},
    )
    loaded = load_campaign_ledger(tmp_path)
    assert loaded["totals"]["committed_training"] == 50
    with pytest.raises(BudgetExceeded, match="committed_training"):
        check_campaign_headroom(loaded, auth, delta={"committed_training": 40})


def test_receipt_recovery_does_not_require_retry_suffix(tmp_path: Path):
    from cardx.integrated.live_smoke import SubprocessLiveBackend

    run = tmp_path / "run"
    receipts = run / "receipts"
    receipts.mkdir(parents=True)
    attempt = "g1-train-1-c0-500"
    payload = {"settlement_status": "complete", "step": 500, "train_charged": 500, "attempt_id": attempt}
    write_json(receipts / f"{attempt}.json", payload)
    backend = SubprocessLiveBackend(
        authorization_path=tmp_path / "auth.json", run_root=run, search_id="t"
    )
    out = backend.train_until(
        candidate_id="c0",
        target=500,
        attempt_id=attempt,
        train_budget=500,
        recon_budget=0,
        resume=False,
    )
    assert out["step"] == 500
    assert out["attempt_id"] == attempt


def test_external_genuine_requires_digest_and_rejects_fabricated(tmp_path: Path):
    envelope = {
        "provenance": {
            "kind": "MOCK",
            "fabricated": False,
            "provider_response_id": None,
        },
        "envelope": {
            "slot_0": {
                "schema_version": "h4_modular_v1",
                "components": [
                    {"component": "clearance_normalized@1", "params": {"margin_m": 0.3}, "weight": 1.0}
                ],
            },
            "slot_1": {
                "schema_version": "h4_modular_v1",
                "components": [
                    {"component": "progress_delta@1", "params": {}, "weight": 1.0}
                ],
            },
            "slot_2": {
                "schema_version": "h4_modular_v1",
                "components": [
                    {
                        "component": "stall@1",
                        "params": {"speed_m_s": 0.05, "goal_distance_m": 1.0},
                        "weight": 0.05,
                    }
                ],
            },
        },
    }
    path = tmp_path / "resp.json"
    path.write_text(json.dumps(envelope), encoding="utf-8")
    with pytest.raises(H5Error, match="expected_digest"):
        load_external_response_envelope(path, provenance_kind="EXTERNAL_GENUINE")

    digest = sha256(path.read_bytes()).hexdigest()
    # Kind mismatch vs file provenance
    with pytest.raises(H5Error, match="provenance kind mismatch"):
        load_external_response_envelope(
            path, provenance_kind="EXTERNAL_GENUINE", expected_digest=digest
        )

    packet = export_input_packet(tmp_path / "packet")
    assert "H4_JSON_SCHEMA.json" in packet

    # Mock admit path (engineering)
    mock_env = {
        "slot_0": envelope["envelope"]["slot_0"],
        "slot_1": envelope["envelope"]["slot_1"],
        "slot_2": envelope["envelope"]["slot_2"],
    }
    mock_path = tmp_path / "mock.json"
    mock_path.write_text(json.dumps(mock_env), encoding="utf-8")
    admitted = admit_external_generation(response_path=mock_path, provenance_kind="MOCK")
    assert admitted["provider_calls"] == 0
    assert admitted["admission"]["status"] in ("complete", "incomplete")
