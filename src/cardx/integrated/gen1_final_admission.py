"""Mandatory Gen1 final admission gates — zero simulator before live training."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from cardx.auth_seal import seal_authorization, verify_authorization_digest
from cardx.h2.contracts import EXPECTED_DONOR_DIGEST, EXPECTED_DONOR_PATH
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h4.generation import REQUIRED_SLOTS
from cardx.h4.integration import verify_sealed_modular_artifact
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_ledger import record_campaign_event
from cardx.integrated.live_driver import verify_external_authorization
from cardx.integrated.scientific_pilot import (
    EXPECTED_RESPONSE_SHA256,
    EXPECTED_SPEC,
    MATCHED_SEED_CONFIG,
    admit_gen1_rewards,
    arms_from_sealed,
    assert_consistent_authorization_limits,
    build_authorization_proposal,
)
from cardx.transitions import write_json

ROOT = Path(__file__).resolve().parents[3]


def _run_worker_preflight(auth_path: Path, run_root: Path, candidate_id: str, receipt: Path) -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [
        sys.executable,
        "-B",
        str(ROOT / "scripts" / "_integrated_live_segment_worker.py"),
        "--authorization",
        str(auth_path),
        "--run-root",
        str(run_root),
        "--search-id",
        "gen1-final-admission",
        "--candidate-id",
        candidate_id,
        "--target",
        "50000",
        "--attempt-id",
        f"preflight-{candidate_id}",
        "--train-budget",
        "1",
        "--recon-budget",
        "0",
        "--receipt",
        str(receipt),
        "--preflight-admission-only",
    ]
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, text=True, capture_output=True)
    if proc.returncode != 0:
        raise H5Error(
            f"worker preflight failed rc={proc.returncode}\nstdout={proc.stdout[-1500:]}\nstderr={proc.stderr[-1500:]}"
        )
    return json.loads(receipt.read_text(encoding="utf-8"))


def run_final_admission_gates(
    *, evidence: Path, run_root: Path, donor_path: str = EXPECTED_DONOR_PATH
) -> dict[str, Any]:
    """Run admission against disposable artifacts and publish only the gate report."""
    if run_root.exists() and any(run_root.iterdir()):
        raise H5Error("final admission requires an unused scratch run root")
    report_path = evidence / "FINAL_ADMISSION_GATES.json"
    if report_path.exists():
        raise H5Error("final admission report already exists")
    with TemporaryDirectory(prefix="cardx-gen1-preflight-") as scratch:
        result = _exercise_admission(
            evidence=Path(scratch) / "evidence", run_root=Path(scratch) / "run", donor_path=donor_path,
        )
    evidence.mkdir(parents=True, exist_ok=True)
    write_json(report_path, result)
    return result


def _exercise_admission(*, evidence: Path, run_root: Path, donor_path: str) -> dict[str, Any]:
    evidence.mkdir(parents=True, exist_ok=True)
    run_root.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {"simulator_interactions": 0, "provider_calls": 0}

    admission = admit_gen1_rewards(evidence=evidence, run_root=run_root)
    results["rewards_admitted"] = admission["status"] == "ADMITTED"
    results["response_sha256_ok"] = admission["response_sha256"] == EXPECTED_RESPONSE_SHA256
    results["spec_digests_ok"] = all(
        admission["identities"][s]["spec_sha256"] == EXPECTED_SPEC[s] for s in REQUIRED_SLOTS
    )

    sealed = {
        slot: {
            "path": admission["identities"][slot]["path"],
            "identity": admission["identities"][slot]["identity"],
            "spec_digest": admission["identities"][slot]["spec_sha256"],
        }
        for slot in REQUIRED_SLOTS
    }
    for slot in REQUIRED_SLOTS:
        verify_sealed_modular_artifact(Path(sealed[slot]["path"]), allow_archive_only=False)
    results["h4_artifacts_verified"] = True

    donor = bind_existing_frozen_donor(path=donor_path, expected_digest=EXPECTED_DONOR_DIGEST, verify_filesystem=True)
    results["donor_digest_ok"] = donor.donor_digest == EXPECTED_DONOR_DIGEST

    proposal = build_authorization_proposal(run_root=run_root, sealed=sealed)
    # Unauthorized proposal must not pass live verify
    unauth_blocked = False
    try:
        verify_external_authorization(proposal, allowed_execution_modes=("LIVE_SCIENTIFIC_PILOT",))
    except Exception:
        unauth_blocked = True
    results["unauthorized_blocked"] = unauth_blocked

    auth = seal_authorization({
        **proposal,
        "authorized": True,
        "donor": {**proposal["donor"], "path": donor_path},
        "status": "OFFLINE_GATE_ONLY_NOT_FOR_LIVE",
        "fixture_only": True,
        "h4_qualification": "H4_LIVE_ENGINEERING_QUALIFICATION",
    })
    assert_consistent_authorization_limits(auth)
    verify_authorization_digest(auth)
    try:
        verify_external_authorization(auth)
    except H5Error:
        results["fixture_blocked_for_live"] = True
    else:
        results["fixture_blocked_for_live"] = False
    results["authorization_sealed"] = True
    results["h4_qualification"] = auth.get("h4_qualification")
    results["execution_mode"] = auth.get("execution_mode")

    # Matched seeds across candidates
    seeds = []
    for cid, cfg in auth["candidate_configs"].items():
        scen = cfg["scenario"]
        seeds.append(
            (
                int(scen["network_seed"]),
                int(scen["learner_seed"]),
                int(scen["train_env_seed"]),
            )
        )
    results["matched_seeds"] = len(set(seeds)) == 1 and seeds[0] == (
        MATCHED_SEED_CONFIG["network_seed"],
        MATCHED_SEED_CONFIG["learner_seed"],
        MATCHED_SEED_CONFIG["train_env_seed"],
    )

    # Dev/verify registry resolution
    results["development_registry_ok"] = (
        auth["development_scenario_registry"]["seed"] == 8_200_001
        and auth["development_scenario_registry"]["start_case"] == 0
        and len(auth["development_scenario_registry"]["scenario_ids"]) == 20
    )
    results["verification_registry_ok"] = (
        auth["verification_scenario_registry"]["seed"] == 8_300_001
        and auth["verification_scenario_registry"]["start_case"] == 10_000
        and len(auth["verification_scenario_registry"]["scenario_ids"]) == 100
    )

    auth_path = run_root / "EXECUTION_AUTHORIZATION.json"
    write_json(auth_path, auth)

    # Actual worker admission path (no simulator)
    receipts_dir = run_root / "receipts"
    receipts_dir.mkdir(parents=True, exist_ok=True)
    preflight = {}
    for cid in auth["modular_candidate_ids"]:
        receipt = receipts_dir / f"preflight-{cid}.json"
        preflight[cid] = _run_worker_preflight(auth_path, run_root, cid, receipt)
        if not preflight[cid].get("preflight_admission_only"):
            raise H5Error(f"preflight missing flag for {cid}")
        if preflight[cid].get("simulator_interactions") != 0:
            raise H5Error("preflight must not spend simulator interactions")
    results["worker_preflight"] = preflight
    results["worker_admission_ok"] = len(preflight) == 3

    # Campaign recovery: charge once, recover again without double-charge
    record_campaign_event(
        run_root,
        auth,
        event="gate_probe",
        attempt_id="gate-attempt-1",
        delta={"committed_training": 1, "physical_training_interactions": 1, "attempted_gradient_updates": 1},
    )
    again = record_campaign_event(
        run_root,
        auth,
        event="gate_probe",
        attempt_id="gate-attempt-1",
        recovered=True,
        journal_settlement={"status": "complete"},
        delta={"committed_training": 1, "physical_training_interactions": 1, "attempted_gradient_updates": 1},
    )
    results["no_double_charge"] = again["totals"]["committed_training"] == 1
    missing_blocked = False
    try:
        record_campaign_event(
            run_root,
            auth,
            event="gate_probe",
            attempt_id="gate-attempt-2",
            recovered=True,
            delta={"committed_training": 1},
        )
    except H5Error:
        missing_blocked = True
    results["recovered_without_settlement_blocked"] = missing_blocked

    # Conflicting limits rejected
    conflict_blocked = False
    bad = dict(auth)
    bad["ceilings"] = dict(auth["ceilings"])
    bad["ceilings"]["committed_training"] = 1
    bad.pop("authorization_sha256", None)
    try:
        assert_consistent_authorization_limits(bad)
    except H5Error:
        conflict_blocked = True
    results["conflicting_limits_blocked"] = conflict_blocked

    arms = arms_from_sealed(sealed)
    results["arm_seeds_matched"] = all(
        a.network_seed == MATCHED_SEED_CONFIG["network_seed"]
        and a.learner_seed == MATCHED_SEED_CONFIG["learner_seed"]
        and a.train_env_seed == MATCHED_SEED_CONFIG["train_env_seed"]
        for a in arms
    )

    results["all_final_admission_gates"] = all(
        [
            results["rewards_admitted"],
            results["response_sha256_ok"],
            results["spec_digests_ok"],
            results["h4_artifacts_verified"],
            results["donor_digest_ok"],
            results["unauthorized_blocked"],
            results["authorization_sealed"],
            results["fixture_blocked_for_live"],
            results["matched_seeds"],
            results["development_registry_ok"],
            results["verification_registry_ok"],
            results["worker_admission_ok"],
            results["no_double_charge"],
            results["recovered_without_settlement_blocked"],
            results["conflicting_limits_blocked"],
            results["arm_seeds_matched"],
            auth.get("h4_qualification") == "H4_LIVE_ENGINEERING_QUALIFICATION",
            auth.get("execution_mode") == "LIVE_SCIENTIFIC_PILOT",
        ]
    )
    return results
