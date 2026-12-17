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
    conservative_reconstruction_budget,
    load_campaign_ledger,
    record_campaign_event,
)
from cardx.integrated.external_llm_interface import (
    admit_external_generation,
    export_input_packet,
    load_external_response_envelope,
    load_json_strict,
)
from cardx.integrated.live_driver import resolve_genuine_checkpoint_digest
from cardx.integrated.live_smoke import main as live_smoke_main
from cardx.resources import BudgetExceeded
from cardx.transitions import write_json


def _full_auth(**overrides):
    body = {
        "authorized": True,
        "scope": "H2_LIVE_OR_SMOKE",
        "execution_mode": "LIVE_SMOKE",
        "live_execution_enabled": True,
        "h3_enabled": False,
        "component_cache": "OFF",
        "authorizes_policy_release": False,
        "allow_physical_operation_retries": False,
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
    body.update(overrides)
    return seal_authorization(body)


def test_resolve_checkpoint_rejects_missing_and_mismatch(tmp_path: Path):
    with pytest.raises(H5Error, match="missing genuine checkpoint"):
        resolve_genuine_checkpoint_digest(run_root=tmp_path, candidate_id="c0", train_age=1000)

    cand = tmp_path / "candidates" / "c0" / "checkpoints" / "ckpt-1"
    cand.mkdir(parents=True)
    (cand / "checkpoint.json").write_text(json.dumps({"training_steps": 1000}), encoding="utf-8")
    digest = sha256((cand / "checkpoint.json").read_bytes()).hexdigest()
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


def test_execute_without_authorization_fails_closed(tmp_path: Path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    write_json(evidence / "OFFLINE_ADMISSION_GATES.json", {"all_mandatory_offline_gates": True})
    run_root = tmp_path / "run"
    run_root.mkdir()
    with pytest.raises(H5Error, match="requires --authorization"):
        live_smoke_main(["--run-root", str(run_root), "--evidence", str(evidence), "--execute"])


def test_campaign_zero_provider_is_forbidden_not_unlimited(tmp_path: Path):
    auth = _full_auth()
    with pytest.raises(BudgetExceeded, match="provider_calls"):
        check_campaign_headroom(load_campaign_ledger(tmp_path), auth, delta={"provider_calls": 1})


def test_campaign_ledger_persists_and_enforces(tmp_path: Path):
    auth = _full_auth()
    record_campaign_event(
        tmp_path,
        auth,
        event="train",
        attempt_id="a1",
        delta={"committed_training": 50, "physical_training_interactions": 50, "attempted_gradient_updates": 50},
    )
    loaded = load_campaign_ledger(tmp_path)
    assert loaded["totals"]["committed_training"] == 50
    again = record_campaign_event(
        tmp_path,
        auth,
        event="train",
        attempt_id="a1",
        delta={"committed_training": 50, "physical_training_interactions": 50, "attempted_gradient_updates": 50},
    )
    assert again["totals"]["committed_training"] == 50  # no double-charge
    with pytest.raises(H5Error, match="conflicting campaign settlement"):
        record_campaign_event(tmp_path, auth, event="train", attempt_id="a1", delta={"committed_training": 1})
    with pytest.raises(BudgetExceeded, match="committed_training"):
        check_campaign_headroom(loaded, auth, delta={"committed_training": 40})


def test_recon_budget_bounded_by_episode_not_age():
    assert conservative_reconstruction_budget(resume=False, episode_max_steps=200, remaining_reconstruction=20000) == 0
    assert conservative_reconstruction_budget(resume=True, episode_max_steps=200, remaining_reconstruction=20000) == 264
    assert conservative_reconstruction_budget(resume=True, episode_max_steps=200, remaining_reconstruction=100) == 100


def test_receipt_recovery_does_not_require_retry_suffix(tmp_path: Path):
    from cardx.integrated.live_smoke import SubprocessLiveBackend
    from cardx.resources import BudgetJournal

    run = tmp_path / "run"
    receipts = run / "receipts"
    receipts.mkdir(parents=True)
    attempt = "g1-train-1-c0-500"
    payload = {"settlement_status": "complete", "step": 500, "train_charged": 500,
               "train_committed": 500, "recon_charged": 0,
               "attempt_id": attempt, "candidate_id": "c0"}
    write_json(receipts / f"{attempt}.json", payload)
    auth_path = tmp_path / "auth.json"
    auth = seal_authorization({"interaction_limits": {"train_probe": 500, "development": 0, "reconstruction": 0}})
    write_json(auth_path, auth)
    journal = BudgetJournal(run / "budget", auth["interaction_limits"], sealed_authorization=auth)
    backend = SubprocessLiveBackend(
        authorization_path=auth_path, run_root=run, search_id="t"
    )
    with journal.reserve(attempt, maxima=auth["interaction_limits"], metadata={"purpose": "fixture"}) as reservation:
        reservation.used["train_probe"] = 500
        reservation.mark_committed(train_probe=500)
        reservation.receipt_sha256 = sha256((receipts / f"{attempt}.json").read_bytes()).hexdigest()
    out = backend.recovery_receipt(attempt, {"candidate_id": "c0", "step": 500})
    assert out["recovered_receipt"] is True
    assert out["attempt_id"] == attempt
    write_json(receipts / f"{attempt}.json", dict(payload, updates=999))
    with pytest.raises(H5Error, match="unbound receipt"):
        backend.recovery_receipt(attempt, {"candidate_id": "c0", "step": 500})


def test_duplicate_json_keys_rejected(tmp_path: Path):
    path = tmp_path / "dup.json"
    path.write_text('{"a": 1, "a": 2}', encoding="utf-8")
    with pytest.raises(Exception, match="duplicate JSON key"):
        load_json_strict(path)


def test_unwrapped_external_genuine_rejected(tmp_path: Path):
    envelope = {
        "slot_0": {
            "schema_version": "h4_modular_v1",
            "components": [
                {"component": "clearance_normalized@1", "params": {"margin_m": 0.3}, "weight": 1.0}
            ],
        },
        "slot_1": {
            "schema_version": "h4_modular_v1",
            "components": [{"component": "progress_delta@1", "params": {}, "weight": 1.0}],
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
    }
    path = tmp_path / "resp.json"
    path.write_text(json.dumps(envelope), encoding="utf-8")
    digest = sha256(path.read_bytes()).hexdigest()
    with pytest.raises(H5Error, match="ambiguous|MANUAL_CHAT|API"):
        load_external_response_envelope(path, provenance_kind="EXTERNAL_GENUINE", expected_digest=digest)
    with pytest.raises(H5Error, match="without separate provenance"):
        load_external_response_envelope(
            path, provenance_kind="EXTERNAL_GENUINE_MANUAL_CHAT", expected_digest=digest
        )

    packet = export_input_packet(tmp_path / "packet")
    assert "H4_JSON_SCHEMA.json" in packet

    # Mock still admits unwrapped engineering fixtures
    admitted = admit_external_generation(
        response_path=path, provenance_kind="MOCK", expected_digest=digest
    )
    assert admitted["provider_calls"] == 0


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_invalid_campaign_deltas_do_not_change_ledger(tmp_path, value):
    with pytest.raises(H5Error):
        record_campaign_event(
            tmp_path, _full_auth(), event="train", delta={"committed_training": value}
        )
    assert load_campaign_ledger(tmp_path)["events"] == []


def test_campaign_ram_and_disk_sum_is_not_the_peak(tmp_path):
    for attempt in ("first", "second"):
        ledger = record_campaign_event(
            tmp_path, _full_auth(), event="resource_sample", attempt_id=attempt,
            delta={"peak_process_tree_rss_bytes": 100, "additional_disk_bytes": 200},
        )
    assert ledger["totals"]["peak_process_tree_rss_bytes"] == 100
    assert ledger["totals"]["additional_disk_bytes"] == 200


def test_smoke_preparation_strips_live_authorization():
    from cardx.integrated.live_driver import verify_external_authorization
    from cardx.integrated.live_smoke import _unapproved_smoke_proposal

    proposal = _unapproved_smoke_proposal({"authorized": True, "authorization_sha256": "a" * 64})
    assert "authorization_sha256" not in proposal
    assert proposal["researcher_approved"] is False
    with pytest.raises(H5Error, match="authorized=true"):
        verify_external_authorization(proposal)


def test_external_admission_identity_is_bound_to_repaired_slot(tmp_path):
    from cardx.h4.composer import archived_modular_specs

    specs = archived_modular_specs()
    response = tmp_path / "response.json"
    repair = tmp_path / "repair.json"
    write_json(response, {"slot_0": specs["A"].to_dict(), "slot_1": specs["A"].to_dict(),
                          "slot_2": specs["C"].to_dict()})
    write_json(repair, {"slot_1": specs["B"].to_dict()})
    repaired_digest = specs["B"].content_digest()
    result = admit_external_generation(response_path=response, provenance_kind="MOCK",
                                       repairs_path=repair, expected_digest=sha256(response.read_bytes()).hexdigest(),
                                       expected_spec_digests={"slot_1": repaired_digest})
    assert result["identities"]["slot_1"]["spec_sha256"] == repaired_digest
    assert result["admission"]["slots"][1]["status"] == "repaired_admitted"
