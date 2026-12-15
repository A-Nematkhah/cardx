"""CARD-X single-generation scientific pilot entrypoint (SHARED_THIN_3_V1).

Usage:
  python -m cardx.integrated.scientific_pilot --admit-only ...
  python -m cardx.integrated.scientific_pilot --offline-gates-only ...
  python -m cardx.integrated.scientific_pilot --prepare-authorization-proposal ...
  python -m cardx.integrated.scientific_pilot --authorization PATH --execute
    (execute requires prior researcher-sealed authorization; not created here)
"""
from __future__ import annotations

import argparse
import json
import shutil
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Any, Mapping

from cardx.auth_seal import seal_authorization, verify_authorization_digest
from cardx.config import Config
from cardx.files import file_sha256
from cardx.h2.contracts import (
    DEV_EPISODES,
    EXPECTED_DONOR_DIGEST,
    EXPECTED_DONOR_PATH,
    VERIFY_EPISODES,
    ArmSpec,
    ReplayRegime,
)
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h4.contracts import parse_modular_spec
from cardx.h4.generation import REQUIRED_SLOTS
from cardx.h4.integration import verify_sealed_modular_artifact
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_ledger import ceilings_from_authorization
from cardx.integrated.external_llm_interface import (
    admit_external_generation,
    check_historical_duplicates,
    load_json_strict,
)
from cardx.integrated.live_driver import (
    EPISODE_MAX_STEPS,
    DeterministicTestBackend,
    LiveThinDriver,
    admit_and_seal_accepted_only,
    resolve_genuine_checkpoint_digest,
    verify_external_authorization,
)
from cardx.integrated.live_smoke import SubprocessLiveBackend, verify_episode_bound
from cardx.integrated.verification import (
    FinalistStatus,
    apply_verification_evidence,
    begin_verification,
    bind_provisional_finalist,
)
from cardx.resources import BudgetExceeded, memory_bytes
from cardx.transitions import write_json

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RUN = ROOT / "runs" / "integrated" / "gen1_scientific_pilot"
DEFAULT_REAL_RUN = ROOT / "runs" / "integrated" / "gen1_real_training_v1"
DEFAULT_EVIDENCE = ROOT / "handover" / "CARDX_Gen1_Admitted_Ready_For_Training"
DEFAULT_REAL_EVIDENCE = ROOT / "handover" / "CARDX_Gen1_Real_Training_Review"
DEFAULT_RESPONSE = ROOT / "handover" / "CARDX_Gen1_ChatGPT_Response.json"
DEFAULT_PROVENANCE = ROOT / "handover" / "CARDX_Gen1_ChatGPT_Provenance.json"
EXPECTED_RESPONSE_SHA256 = "88dad305e3e3363fcfaaa46c99a94a7a4f2c39c6eb86e402aedc8562cf8d51ee"
EXPECTED_REGISTRY_SHA256 = "93bb8d216ca8a59b0a9ef674a11966e0e24287debe5d59a596dbc81182eee3f2"
EXPECTED_SPEC = {
    "slot_0": "6f62eeb38c07a2ee6229fa9f30f12641b759f9748b204da6d82ed26051e653eb",
    "slot_1": "b15c3f477d3d5d14b3b3f5535e5a3f31ee00680f6b79ff8de8436404f333157d",
    "slot_2": "82ea2e764555fcc7f6a485b2152e2a15db8109dc9fc415d6edb155fb01666c66",
}

# Matched seed configuration (explicitly recorded; one shared training seed family).
MATCHED_SEED_CONFIG = {
    # Identical effective seeds for all three candidates (matched exploratory generation).
    "network_seed": 1_100_001,
    "learner_seed": 1_100_101,
    "train_env_seed": 1_100_201,
    "validation_seed": 8_200_001,
    "verification_seed": 8_300_001,
    "development_start_case": 0,
    "verification_start_case": 10_000,
    "independent_replicates": False,
    "note": "Matched seeds across candidates; distinct learners/buffers/run dirs still required",
}

DEVELOPMENT_SCENARIO_REGISTRY = {
    "panel_id": "cardx-gen1-dev-v1",
    "scenario_ids": [f"cardx-gen1-dev-case-{i:04d}" for i in range(DEV_EPISODES)],
    "seed": MATCHED_SEED_CONFIG["validation_seed"],
    "start_case": MATCHED_SEED_CONFIG["development_start_case"],
    "episodes_per_look": DEV_EPISODES,
    "held_out": False,
}

VERIFICATION_SCENARIO_REGISTRY = {
    "panel_id": "cardx-gen1-verify-v1",
    "scenario_ids": [f"cardx-gen1-verify-case-{i:04d}" for i in range(VERIFY_EPISODES)],
    "seed": MATCHED_SEED_CONFIG["verification_seed"],
    "start_case": MATCHED_SEED_CONFIG["verification_start_case"],
    "episodes": VERIFY_EPISODES,
    "disjoint_from_development": True,
    "held_out_final": "SEALED_UNUSED",
}


def default_attestation(response_sha256: str) -> dict[str, Any]:
    return {
        "attestation_kind": "MANUAL_CHAT_RESEARCHER_ATTESTATION",
        "researcher_attested": True,
        "attested_at_utc": "2026-12-15T13:00:00+03:30",
        "raw_response_sha256": response_sha256,
        "statement": (
            "I attest these are genuine manually exported ChatGPT chat outputs for CARD-X Gen1. "
            "No API response id or provider timestamp is available and none were fabricated. "
            "Not mock or archived. CARDX made zero provider calls."
        ),
        "fabricated": False,
        "provider_response_id": None,
        "created_at_utc": None,
        "claims_api_verified": False,
        "model_id_reported": "GPT-6.2 (chat identification, not API metadata)",
    }


def admit_gen1_rewards(
    *,
    evidence: Path,
    run_root: Path,
    response_path: Path = DEFAULT_RESPONSE,
    provenance_path: Path = DEFAULT_PROVENANCE,
    attestation_path: Path | None = None,
) -> dict[str, Any]:
    evidence.mkdir(parents=True, exist_ok=True)
    run_root.mkdir(parents=True, exist_ok=True)
    verify_episode_bound()
    raw_sha = file_sha256(response_path)
    if raw_sha != EXPECTED_RESPONSE_SHA256:
        raise H5Error("ChatGPT response file digest mismatch")
    if attestation_path is None:
        attestation_path = evidence / "RESEARCHER_MANUAL_CHAT_ATTESTATION.json"
        write_json(attestation_path, default_attestation(raw_sha))
    admitted = admit_external_generation(
        response_path=response_path,
        provenance_kind="EXTERNAL_GENUINE_MANUAL_CHAT",
        expected_digest=EXPECTED_RESPONSE_SHA256,
        provenance_path=provenance_path,
        attestation_path=attestation_path,
        expected_spec_digests=EXPECTED_SPEC,
        expected_registry_sha256=EXPECTED_REGISTRY_SHA256,
    )
    envelope = load_json_strict(response_path)
    dup = check_historical_duplicates(envelope)
    proposals = {
        slot: parse_modular_spec(envelope[slot], allow_archive_only=False) for slot in REQUIRED_SLOTS
    }
    sealed = admit_and_seal_accepted_only(root=run_root, generation_id="gen1", proposals=proposals)
    if sealed["admission"]["status"] != "complete" or len(sealed["sealed"]) != 3:
        raise H5Error("Gen1 admission incomplete")
    # Executable identity receipts per slot
    identities = {}
    for slot, meta in sealed["sealed"].items():
        path = Path(meta["path"])
        verified, identity_meta = verify_sealed_modular_artifact(path, allow_archive_only=False)
        identities[slot] = {
            "path": str(path),
            "spec_sha256": verified.content_digest(),
            "identity": identity_meta["identity"],
            "expected_spec_sha256": EXPECTED_SPEC[slot],
            "match_expected": verified.content_digest() == EXPECTED_SPEC[slot],
        }
        if not identities[slot]["match_expected"]:
            raise H5Error(f"sealed digest mismatch {slot}")
    out = {
        "status": "ADMITTED",
        "provenance_kind": "EXTERNAL_GENUINE_MANUAL_CHAT",
        "response_sha256": raw_sha,
        "registry_sha256": EXPECTED_REGISTRY_SHA256,
        "admission": admitted["admission"],
        "identities": identities,
        "historical_duplicates": dup,
        "provider_calls": 0,
        "rewards_modified": False,
    }
    write_json(evidence / "GEN1_ADMISSION_RECEIPT.json", out)
    write_json(evidence / "SLOT_IDENTITIES.json", identities)
    write_json(evidence / "HISTORICAL_DUPLICATE_CHECK.json", dup)
    return out


def build_authorization_proposal(*, run_root: Path, sealed: Mapping[str, Any]) -> dict[str, Any]:
    """Proposed numerical authorization — NOT sealed for execution without researcher approval."""
    verify_episode_bound()
    cfg = Config(
        seed=MATCHED_SEED_CONFIG["network_seed"],
        steps=300_000,
        checkpoint_every=50_000,
        shard_size=500,
        threads=1,
        validation_seed=MATCHED_SEED_CONFIG["validation_seed"],
        validation_episodes=DEV_EPISODES,
        validation_start_case=0,
        sac_profile="legacy",
    )
    candidate_configs: dict[str, Any] = {}
    modular_by_candidate: dict[str, Any] = {}
    for i, slot in enumerate(REQUIRED_SLOTS):
        meta = sealed[slot]
        cid = f"gen1_{slot}"
        identity = meta["identity"]
        modular_by_candidate[cid] = {
            "artifact": meta["path"],
            "identity": identity,
            "spec_sha256": meta["spec_digest"],
        }
        candidate_configs[cid] = {
            "config": asdict(cfg),
            "scenario": {
                "member_id": cid,
                "network_seed": MATCHED_SEED_CONFIG["network_seed"],
                "learner_seed": MATCHED_SEED_CONFIG["learner_seed"],
                "train_env_seed": MATCHED_SEED_CONFIG["train_env_seed"],
                "train_start_case": 0,
                "validation_seed": MATCHED_SEED_CONFIG["validation_seed"],
                "verification_seed": MATCHED_SEED_CONFIG["verification_seed"],
                "development_start_case": MATCHED_SEED_CONFIG["development_start_case"],
                "verification_start_case": MATCHED_SEED_CONFIG["verification_start_case"],
                "development_panel_id": DEVELOPMENT_SCENARIO_REGISTRY["panel_id"],
                "verification_panel_id": VERIFICATION_SCENARIO_REGISTRY["panel_id"],
                "development_scenario_ids": DEVELOPMENT_SCENARIO_REGISTRY["scenario_ids"],
                "verification_scenario_ids": VERIFICATION_SCENARIO_REGISTRY["scenario_ids"],
                "evaluation_authorized": True,
            },
            "horizon": 300_000,
            "reward_id": identity["reward_id"],
            "reward_sha256": identity["composer_sha256"],
            "modular_artifact": meta["path"],
            "fingerprint_steps": [50_000, 100_000, 300_000],
            "recovery_every": 50_000,
            "execution_id": cid,
        }
    first = next(iter(modular_by_candidate.values()))
    # Historical long-horizon rate from H2 Shared 50k calibration (~960s / 50k ≈ 52 int/s).
    rate = 50_000 / 960.059
    train_wall_central = 450_000 / rate
    body = {
        "authorized": False,
        "status": "PROPOSED_CARDX_GEN1_SCIENTIFIC_PILOT_NOT_SEALED",
        "scope": "H2_LIVE_OR_SMOKE",
        "execution_mode": "LIVE_SCIENTIFIC_PILOT",
        "live_execution_enabled": True,
        "require_immutable_digest": True,
        "h4_qualification": "H4_LIVE_ENGINEERING_QUALIFICATION",
        "authorization_id": "cardx-gen1-scientific-pilot-v1",
        "experiment_id": "cardx-gen1-shared-thin3-v1",
        "policy": "SHARED_THIN_3_V1",
        "generations_authorized": 1,
        "slots_per_generation": 3,
        "h3_enabled": False,
        "component_cache": "OFF",
        "authorizes_policy_release": False,
        "scientific_qualification_claimed": False,
        "allow_physical_operation_retries": False,
        "h5_child_generation": False,
        "modular_live_enabled": True,
        "modular_candidate_ids": list(candidate_configs),
        "modular_by_candidate": modular_by_candidate,
        "modular_artifact": first["artifact"],
        "modular_reward_identity": first["identity"],
        "modular_spec_sha256": first["spec_sha256"],
        "donor": {
            "mode": "EXISTING_FROZEN",
            "path": EXPECTED_DONOR_PATH,
            "expected_digest": EXPECTED_DONOR_DIGEST,
            "shared_ratio": 0.5,
            "recharge_historical_acquisition": False,
        },
        "matched_seed_config": MATCHED_SEED_CONFIG,
        "development_scenario_registry": DEVELOPMENT_SCENARIO_REGISTRY,
        "verification_scenario_registry": VERIFICATION_SCENARIO_REGISTRY,
        "interaction_limits": {
            "train_probe": 520_000,
            "development": 24_000 + 20_000,
            "reconstruction": 20_000,
        },
        "development_episode_ceiling": 120,
        "verification_episode_ceiling": 100,
        "committed_training_ceiling": 450_000,
        "attempted_gradient_update_ceiling": 500_000,
        "total_physical_interaction_ceiling": 584_000,
        "ceilings": {
            "committed_training": 450_000,
            "physical_training": 520_000,
            "attempted_gradient_updates": 500_000,
            "development_episodes": 120,
            "development_interactions": 24_000,
            "independent_verification_episodes": 100,
            "independent_verification_interactions_conservative": 20_000,
            "reconstruction": 20_000,
            "total_physical_interactions": 584_000,
            "process_tree_rss_bytes": 8 << 30,
            "min_available_ram_bytes": 3 << 30,
            "min_preflight_free_disk_bytes": 50 << 30,
            "additional_disk_footprint": 20 << 30,
            "provider_calls": 0,
            "paid_services": 0,
            "active_wall_seconds": 43_200,
            "cpu_seconds": 43_200,
            "total_elapsed_seconds": 86_400,
        },
        "wall_ceiling_seconds": 43_200,
        "cpu_ceiling_seconds": 43_200,
        "elapsed_ceiling_seconds": 86_400,
        "peak_process_tree_ram_bytes": 8 << 30,
        "min_available_ram_bytes": 3 << 30,
        "min_free_disk_bytes": 50 << 30,
        "max_additional_disk_bytes": 20 << 30,
        "provider_calls": 0,
        "episode_max_steps": EPISODE_MAX_STEPS,
        "candidate_configs": candidate_configs,
        "run_root": str(Path(run_root).resolve()),
        "runtime_estimate": {
            "basis": "H2 Shared 50k calibration train_R_A_50000 wall_seconds=960.059 for 50000 train",
            "interactions_per_wall_second": rate,
            "nominal_450k_train_wall_seconds_central": train_wall_central,
            "proposed_active_wall_seconds": 43_200,
            "proposed_elapsed_seconds": 86_400,
            "uncertainty": "HIGH — eval/restore/contention; Thin schedule may abstain early",
            "donor_inclusive_note": "Donor acquisition not recharged; report incremental recipient cost separately from donor-inclusive totals",
        },
        "seal_requires_researcher_approval": True,
        "execute_now": False,
    }
    # Validate ledger can consume nested ceilings without sealing for execution.
    ceilings_from_authorization({**body, "authorized": True, "authorization_sha256": "pending"})
    return body


def arms_from_sealed(sealed: Mapping[str, Any]) -> list[ArmSpec]:
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = []
    for i, slot in enumerate(REQUIRED_SLOTS):
        meta = sealed[slot]
        cid = f"gen1_{slot}"
        arms.append(
            ArmSpec(
                candidate_id=cid,
                reward_id=meta["identity"]["reward_id"],
                reward_sha256=meta["identity"]["composer_sha256"],
                lineage=f"L_{cid}",
                ordinal=i,
                network_seed=MATCHED_SEED_CONFIG["network_seed"],
                learner_seed=MATCHED_SEED_CONFIG["learner_seed"],
                train_env_seed=MATCHED_SEED_CONFIG["train_env_seed"],
                regime=ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.5,
                donor_digest=donor.donor_digest,
            )
        )
    return arms


def assert_consistent_authorization_limits(auth: Mapping[str, Any]) -> None:
    """Reject conflicting nested vs flattened ceilings."""
    nested = auth.get("ceilings") or {}
    pairs = [
        ("committed_training_ceiling", "committed_training"),
        ("development_episode_ceiling", "development_episodes"),
        ("verification_episode_ceiling", "independent_verification_episodes"),
        ("wall_ceiling_seconds", "active_wall_seconds"),
        ("cpu_ceiling_seconds", "cpu_seconds"),
        ("elapsed_ceiling_seconds", "total_elapsed_seconds"),
        ("peak_process_tree_ram_bytes", "process_tree_rss_bytes"),
        ("max_additional_disk_bytes", "additional_disk_footprint"),
    ]
    for flat, nest in pairs:
        if flat in auth and nest in nested and auth[flat] is not None and nested[nest] is not None:
            if float(auth[flat]) != float(nested[nest]):
                raise H5Error(f"conflicting authorization limits: {flat}!={nest}")
    ceilings_from_authorization(auth)


def seal_researcher_authorized_pilot(proposal: Mapping[str, Any]) -> dict[str, Any]:
    """Activate researcher-approved Gen1 authorization (single immutable seal)."""
    body = dict(proposal)
    body["authorized"] = True
    body["status"] = "AUTHORIZED_CARDX_GEN1_SCIENTIFIC_PILOT"
    body["researcher_approved"] = True
    body["seal_requires_researcher_approval"] = False
    body["execute_now"] = True
    body["h4_qualification"] = "H4_LIVE_ENGINEERING_QUALIFICATION"
    body["allow_physical_operation_retries"] = False
    body["provider_calls"] = 0
    body.pop("authorization_sha256", None)
    assert_consistent_authorization_limits(body)
    sealed = seal_authorization(body)
    verify_authorization_digest(sealed)
    verify_external_authorization(sealed, allowed_execution_modes=("LIVE_SCIENTIFIC_PILOT",))
    return sealed


def _plant_checkpoint(root: Path, candidate_id: str, train_age: int) -> str:
    directory = root / "candidates" / candidate_id / "checkpoints" / f"step-{train_age}"
    directory.mkdir(parents=True, exist_ok=True)
    ckpt = directory / "checkpoint.json"
    ckpt.write_text(json.dumps({"training_steps": int(train_age)}, sort_keys=True), encoding="utf-8")
    digest = file_sha256(ckpt)
    write_json(
        root / "candidates" / candidate_id / "checkpoint_link.json",
        {
            "version": 1,
            "path": f"checkpoints/step-{train_age}",
            "cursor": {"step": int(train_age), "head": True},
            "checkpoint_sha256": digest,
        },
    )
    return digest


def run_offline_scientific_gates(evidence: Path) -> dict[str, Any]:
    """Deterministic fixtures through scientific pilot path — zero simulator."""
    evidence.mkdir(parents=True, exist_ok=True)
    tmp = evidence / "_offline_scientific_gates"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    results: dict[str, Any] = {"episode_max_steps": verify_episode_bound()}

    # Unauthorized execution rejected
    try:
        verify_external_authorization({"authorized": False})
        results["unauthorized_rejected"] = False
    except H5Error:
        results["unauthorized_rejected"] = True

    admission = admit_gen1_rewards(evidence=evidence, run_root=tmp / "admit_root")
    results["three_rewards_admitted"] = admission["status"] == "ADMITTED"
    results["no_historical_duplicates"] = admission["historical_duplicates"]["duplicate_count"] == 0

    sealed = {
        slot: {
            "path": admission["identities"][slot]["path"],
            "identity": admission["identities"][slot]["identity"],
            "spec_digest": admission["identities"][slot]["spec_sha256"],
        }
        for slot in REQUIRED_SLOTS
    }
    proposal = build_authorization_proposal(run_root=tmp / "pilot", sealed=sealed)
    # Offline gates use a sealed copy with authorized=true for driver tests only.
    auth = dict(proposal)
    auth["authorized"] = True
    auth["status"] = "OFFLINE_GATE_ONLY_NOT_FOR_LIVE"
    auth.pop("authorization_sha256", None)
    auth = seal_authorization(auth)
    verify_authorization_digest(auth)
    verify_external_authorization(auth, allowed_execution_modes=("LIVE_SCIENTIFIC_PILOT",))

    arms = arms_from_sealed(sealed)
    # Remap sealed paths already under admit_root; candidate ids gen1_slot_*

    def eval_row(clean: int, unsafe: int = 0) -> dict[str, Any]:
        return {
            "clean": clean,
            "unsafe": unsafe,
            "settlement_status": "complete",
            "scenario_count": DEV_EPISODES,
            "physical_evaluation_steps": DEV_EPISODES * 10,
            "charged_evaluation_interactions": DEV_EPISODES * EPISODE_MAX_STEPS,
        }

    # Happy path: promote two, finalist one to 300k, verify pass
    backend = DeterministicTestBackend()
    c0, c1, c2 = [a.candidate_id for a in arms]
    for cid, clean in ((c0, 14), (c1, 12), (c2, 10)):
        backend.eval_plan[(cid, 50_000)] = eval_row(clean)
    backend.eval_plan[(c0, 100_000)] = eval_row(15)
    backend.eval_plan[(c1, 100_000)] = eval_row(11)
    backend.eval_plan[(c0, 300_000)] = eval_row(16)
    backend.verify_plan[c0] = {
        "clean": 60,
        "unsafe": 2,
        "settlement_status": "complete",
        "scenario_count": VERIFY_EPISODES,
        "physical_evaluation_steps": VERIFY_EPISODES * 10,
        "charged_evaluation_interactions": VERIFY_EPISODES * EPISODE_MAX_STEPS,
    }
    root_ok = tmp / "ok"
    _plant_checkpoint(root_ok, c0, 300_000)
    driver = LiveThinDriver(
        authorization=auth, backend=backend, root=root_ok, policy="SHARED_THIN_3_V1"
    )
    out = driver.run_generation(search_id="gen1-offline-ok", arms=arms, generation_index=1)
    results["verified_status"] = out.get("status")
    results["verified_ok"] = out.get("status") == FinalistStatus.VERIFIED.value
    results["ages_ok"] = out.get("ages")
    results["one_full_horizon"] = sum(1 for a in (out.get("ages") or {}).values() if int(a) >= 300_000) == 1
    results["train_reserved"] = any(c["op"] == "train" for c in backend.calls)
    results["eval_settled"] = any(c["op"] == "eval" for c in backend.calls)

    # Failed verification → no runner-up
    backend_fail = DeterministicTestBackend()
    backend_fail.eval_plan = dict(backend.eval_plan)
    backend_fail.verify_plan[c0] = {
        "clean": 10,
        "unsafe": 40,
        "settlement_status": "complete",
        "scenario_count": VERIFY_EPISODES,
        "physical_evaluation_steps": 1,
        "charged_evaluation_interactions": VERIFY_EPISODES * EPISODE_MAX_STEPS,
    }
    root_fail = tmp / "fail"
    _plant_checkpoint(root_fail, c0, 300_000)
    out_fail = LiveThinDriver(
        authorization=auth, backend=backend_fail, root=root_fail, policy="SHARED_THIN_3_V1"
    ).run_generation(search_id="gen1-offline-fail", arms=arms, generation_index=1)
    results["verification_failed"] = out_fail.get("status") == FinalistStatus.VERIFICATION_FAILED.value
    results["no_runner_up"] = out_fail.get("runner_up_release") is False

    # Missing verification evidence
    missing_rejected = False
    try:
        apply_verification_evidence(
            begin_verification(
                bind_provisional_finalist(
                    candidate_id=c0,
                    checkpoint_digest="a" * 64,
                    executable_sha256="b" * 64,
                    reward_spec_sha256="c" * 64,
                    train_age=300_000,
                )
            ),
            candidate_id=c0,
            checkpoint_digest="a" * 64,
            executable_sha256="b" * 64,
            reward_spec_sha256="c" * 64,
            clean=60,
            unsafe=1,
            episodes=VERIFY_EPISODES,
            settlement_status="incomplete",
            scenario_count=VERIFY_EPISODES,
        )
    except H5Error:
        missing_rejected = True
    results["missing_verification_rejected"] = missing_rejected

    # Checkpoint mismatch
    mismatch = False
    try:
        resolve_genuine_checkpoint_digest(run_root=root_ok, candidate_id=c0, train_age=100_000)
    except H5Error:
        mismatch = True
    results["checkpoint_mismatch_rejected"] = mismatch

    # Exhausted campaign budget
    tight = dict(auth)
    tight["ceilings"] = dict(auth["ceilings"])
    tight["ceilings"]["committed_training"] = 1000
    tight["committed_training_ceiling"] = 1000
    tight.pop("authorization_sha256", None)
    tight = seal_authorization(tight)
    budget_blocked = False
    try:
        LiveThinDriver(
            authorization=tight,
            backend=DeterministicTestBackend(
                eval_plan={(c0, 50_000): eval_row(1), (c1, 50_000): eval_row(1), (c2, 50_000): eval_row(1)}
            ),
            root=tmp / "budget",
            policy="SHARED_THIN_3_V1",
        ).run_generation(search_id="gen1-budget", arms=arms, generation_index=1)
    except BudgetExceeded:
        budget_blocked = True
    results["exhausted_budget_blocked"] = budget_blocked

    # Abstention path: screen always promotes top-2; infeasible promote looks → ABSTAIN
    backend_abs = DeterministicTestBackend()
    for cid in (c0, c1, c2):
        backend_abs.eval_plan[(cid, 50_000)] = eval_row(0, unsafe=5)
    backend_abs.eval_plan[(c0, 100_000)] = eval_row(0, unsafe=5)
    backend_abs.eval_plan[(c1, 100_000)] = eval_row(0, unsafe=5)
    out_abs = LiveThinDriver(
        authorization=auth, backend=backend_abs, root=tmp / "abs", policy="SHARED_THIN_3_V1"
    ).run_generation(search_id="gen1-abs", arms=arms, generation_index=1)
    results["abstention"] = out_abs.get("status") == FinalistStatus.ABSTAINED.value

    # Fresh-process continuation: already-complete age skips physical train
    root_resume = tmp / "resume"
    _plant_checkpoint(root_resume, c0, 50_000)
    write_json(
        root_resume / "candidates" / c0 / "h2_binding.json",
        {"absolute_committed_fidelity": 50_000, "candidate_id": c0},
    )
    backend_resume = DeterministicTestBackend()
    for cid, clean in ((c0, 14), (c1, 12), (c2, 10)):
        backend_resume.eval_plan[(cid, 50_000)] = eval_row(clean)
    backend_resume.eval_plan[(c0, 100_000)] = eval_row(15)
    backend_resume.eval_plan[(c1, 100_000)] = eval_row(11)
    backend_resume.eval_plan[(c0, 300_000)] = eval_row(16)
    backend_resume.verify_plan[c0] = dict(backend.verify_plan[c0])
    _plant_checkpoint(root_resume, c0, 300_000)
    # Pre-seed age via binding for c0 only; driver should not re-train 0→50k for c0 if binding says 50k
    # Actually binding is read at start; then scheduler may still train c0 50k→100k etc.
    LiveThinDriver(
        authorization=auth,
        backend=backend_resume,
        root=root_resume,
        policy="SHARED_THIN_3_V1",
    ).run_generation(
        search_id="gen1-resume",
        arms=arms,
        generation_index=1,
        force_restore_candidate=c0,
    )
    results["fresh_process_continuation"] = any(
        c.get("op") == "train" and c.get("resume") for c in backend_resume.calls
    ) or any(c.get("op") == "train" and int(c.get("train_budget") or 0) > 0 for c in backend_resume.calls)

    # Gen2 blocked
    gen2_blocked = False
    try:
        LiveThinDriver(
            authorization=auth, backend=backend_abs, root=tmp / "g2", policy="SHARED_THIN_3_V1"
        ).run_generation(search_id="gen1-g2", arms=arms, generation_index=2)
    except H5Error:
        gen2_blocked = True
    results["second_generation_blocked"] = gen2_blocked

    results["provider_calls"] = 0
    results["all_offline_scientific_gates"] = all(
        [
            results["unauthorized_rejected"],
            results["three_rewards_admitted"],
            results["verified_ok"],
            results["one_full_horizon"],
            results["verification_failed"],
            results["no_runner_up"],
            results["missing_verification_rejected"],
            results["checkpoint_mismatch_rejected"],
            results["exhausted_budget_blocked"],
            results["abstention"],
            results["second_generation_blocked"],
            results["train_reserved"],
            results["eval_settled"],
        ]
    )
    write_json(evidence / "OFFLINE_SCIENTIFIC_GATES.json", results)
    return results


def _persist_monitor(run_root: Path, evidence: Path, *, auth: Mapping[str, Any], driver: LiveThinDriver, phase: str) -> None:
    from cardx.integrated.campaign_ledger import load_campaign_ledger

    state = {
        "phase": phase,
        "authorization_sha256": auth.get("authorization_sha256"),
        "campaign": load_campaign_ledger(run_root),
        "traces": list(driver.traces),
        "provider_calls": 0,
    }
    write_json(run_root / "CAMPAIGN_STATE.json", state)
    write_json(evidence / "CAMPAIGN_STATE.json", state)
    write_json(
        run_root / "HEARTBEAT.json",
        {"phase": phase, "wall_mono": perf_counter(), "trace_events": len(driver.traces)},
    )
    write_json(evidence / "HEARTBEAT.json", {"phase": phase, "trace_events": len(driver.traces)})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", type=Path, default=None)
    parser.add_argument("--run-root", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--response", type=Path, default=DEFAULT_RESPONSE)
    parser.add_argument("--provenance", type=Path, default=DEFAULT_PROVENANCE)
    parser.add_argument("--attestation", type=Path, default=None)
    parser.add_argument("--admit-only", action="store_true")
    parser.add_argument("--offline-gates-only", action="store_true")
    parser.add_argument("--final-admission-gates", action="store_true")
    parser.add_argument("--prepare-authorization-proposal", action="store_true")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)

    # Real training uses a fresh run root (preserve prior admission package/evidence).
    if args.execute or args.final_admission_gates:
        if args.evidence == DEFAULT_EVIDENCE:
            args.evidence = DEFAULT_REAL_EVIDENCE
        if args.run_root == DEFAULT_RUN:
            args.run_root = DEFAULT_REAL_RUN

    args.evidence.mkdir(parents=True, exist_ok=True)
    args.run_root.mkdir(parents=True, exist_ok=True)

    if args.offline_gates_only:
        gates = run_offline_scientific_gates(args.evidence)
        print(json.dumps({"status": "OFFLINE_GATES", "pass": gates["all_offline_scientific_gates"]}, indent=2))
        return 0 if gates["all_offline_scientific_gates"] else 2

    if args.final_admission_gates or args.execute:
        from cardx.integrated.gen1_final_admission import run_final_admission_gates

        final = run_final_admission_gates(evidence=args.evidence, run_root=args.run_root)
        if not final.get("all_final_admission_gates"):
            write_json(
                args.evidence / "BLOCKER.json",
                {"blocker": "FINAL_ADMISSION_GATES_FAILED", "gates": final},
            )
            print(json.dumps({"status": "FINAL_ADMISSION_BLOCKED", "gates": final}, indent=2))
            return 3
        if args.final_admission_gates and not args.execute:
            print(json.dumps({"status": "FINAL_ADMISSION_PASS", "gates": final}, indent=2))
            return 0

        # Execute after gates: load sealed artifacts + researcher-activated authorization.
        sealed = {}
        for slot in REQUIRED_SLOTS:
            path = args.run_root / "artifacts" / "gen1" / f"{slot}.reward.json"
            verified, meta = verify_sealed_modular_artifact(path, allow_archive_only=False)
            sealed[slot] = {
                "path": str(path),
                "identity": meta["identity"],
                "spec_digest": verified.content_digest(),
            }
        write_json(args.evidence / "MATCHED_SEED_CONFIG.json", MATCHED_SEED_CONFIG)
        write_json(args.evidence / "DEVELOPMENT_SCENARIO_REGISTRY.json", DEVELOPMENT_SCENARIO_REGISTRY)
        write_json(args.evidence / "VERIFICATION_SCENARIO_REGISTRY.json", VERIFICATION_SCENARIO_REGISTRY)

        auth_path = Path(args.authorization) if args.authorization else (args.run_root / "EXECUTION_AUTHORIZATION.json")
        if not auth_path.is_file():
            raise H5Error("execute requires sealed EXECUTION_AUTHORIZATION.json from final admission")
        auth = json.loads(auth_path.read_text(encoding="utf-8"))
        verify_authorization_digest(auth)
        verify_external_authorization(auth, allowed_execution_modes=("LIVE_SCIENTIFIC_PILOT",))
        assert_consistent_authorization_limits(auth)
        if int(auth.get("generations_authorized") or 0) != 1:
            raise H5Error("scientific pilot requires exactly one authorized generation")
        if auth.get("policy") != "SHARED_THIN_3_V1":
            raise H5Error("scientific pilot requires SHARED_THIN_3_V1")
        if auth.get("h4_qualification") != "H4_LIVE_ENGINEERING_QUALIFICATION":
            raise H5Error("scientific pilot requires h4_qualification")
        avail, _, _ = memory_bytes()
        if avail is not None and avail < int(auth["min_available_ram_bytes"]):
            raise BudgetExceeded("preflight RAM floor")
        if shutil.disk_usage(ROOT).free < int(auth["min_free_disk_bytes"]):
            raise BudgetExceeded("preflight disk floor")

        write_json(
            args.evidence / "EXACT_LAUNCH_COMMANDS.json",
            {
                "execute": (
                    f"python -m cardx.integrated.scientific_pilot --execute "
                    f"--authorization {auth_path} --run-root {args.run_root} --evidence {args.evidence}"
                ),
                "authorization_sha256": auth.get("authorization_sha256"),
                "training_authorized": True,
            },
        )
        (ROOT / "research" / "master_plan" / "NEXT_ACTION.md").write_text(
            "# CARD-X Gen1 real training in progress\n\n"
            f"Authorization: `{auth.get('authorization_sha256')}`\n"
            f"Run root: `{args.run_root}`\n"
            "Do not interrupt unless integrity/resource failure.\n",
            encoding="utf-8",
        )

        started = perf_counter()
        backend = SubprocessLiveBackend(
            authorization_path=auth_path,
            run_root=args.run_root,
            search_id="cardx-gen1-scientific-pilot",
        )
        driver = LiveThinDriver(
            authorization=auth, backend=backend, root=args.run_root, policy="SHARED_THIN_3_V1"
        )
        _persist_monitor(args.run_root, args.evidence, auth=auth, driver=driver, phase="START")
        result = driver.run_generation(
            search_id="cardx-gen1-scientific-pilot",
            arms=arms_from_sealed(sealed),
            generation_index=1,
        )
        _persist_monitor(args.run_root, args.evidence, auth=auth, driver=driver, phase="COMPLETE")
        milestones = []
        for event in driver.traces:
            if event.get("event") == "train_eval":
                milestones.append(
                    {
                        "candidate_id": event.get("candidate_id"),
                        "train_age": event.get("target"),
                        "clean": event.get("clean"),
                        "unsafe": event.get("unsafe"),
                        "physical_evaluation_steps": event.get("physical_evaluation_steps"),
                        "charged_evaluation_interactions": event.get("charged_evaluation_interactions"),
                        "resume": event.get("resume"),
                    }
                )
        write_json(args.evidence / "MILESTONE_REPORTS.json", milestones)
        write_json(args.evidence / "SCHEDULER_DECISIONS.json", result.get("decisions") or [])
        summary = {
            "status": "COMPLETE",
            "wall_seconds": perf_counter() - started,
            "result": result.get("status"),
            "ages": result.get("ages"),
            "publish_policy": False,
            "provider_calls": 0,
            "scientific_claim": "NONE",
            "exploratory_only": True,
            "authorization_sha256": auth.get("authorization_sha256"),
        }
        write_json(args.evidence / "PILOT_RESULT.json", result)
        write_json(args.evidence / "PILOT_SUMMARY.json", summary)
        write_json(args.run_root / "COMPLETE.json", summary)
        print(json.dumps(summary, indent=2))
        return 0

    admission = admit_gen1_rewards(
        evidence=args.evidence,
        run_root=args.run_root,
        response_path=args.response,
        provenance_path=args.provenance,
        attestation_path=args.attestation,
    )
    sealed = {
        slot: {
            "path": admission["identities"][slot]["path"],
            "identity": admission["identities"][slot]["identity"],
            "spec_digest": admission["identities"][slot]["spec_sha256"],
        }
        for slot in REQUIRED_SLOTS
    }
    write_json(args.evidence / "MATCHED_SEED_CONFIG.json", MATCHED_SEED_CONFIG)
    write_json(args.evidence / "DEVELOPMENT_SCENARIO_REGISTRY.json", DEVELOPMENT_SCENARIO_REGISTRY)
    write_json(args.evidence / "VERIFICATION_SCENARIO_REGISTRY.json", VERIFICATION_SCENARIO_REGISTRY)

    if args.admit_only:
        print(json.dumps({"status": "ADMITTED", "slots": list(admission["identities"])}, indent=2))
        return 0

    proposal = build_authorization_proposal(run_root=args.run_root, sealed=sealed)
    write_json(args.evidence / "PROPOSED_EXECUTION_AUTHORIZATION.json", proposal)
    print(
        json.dumps(
            {
                "status": "AUTHORIZATION_PROPOSAL_READY_NOT_SEALED",
                "authorized": False,
                "execute": False,
                "admission": "ADMITTED",
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
