"""Run the bounded H15 qualification with local proposals and real SAC workers."""
import argparse
import json
from pathlib import Path
import shutil
from time import time

from cardx.auth_seal import seal_authorization
from cardx.environment_profile import H15, environment_contract
from cardx.files import file_sha256
from cardx.h2.source import bind_campaign_donor
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_donor import (
    BOOTSTRAP_CAMPAIGN_OWNED, SMOKE_DONOR_LIMITS, acquire_live_donor, donor_resource_summary, pin_path,
)
from cardx.integrated.h15_qualification_contract import SCOPE, TOTAL_LIMITS, verify_smoke_authorization
from cardx.integrated.live_driver import (
    LiveThinDriver, admit_and_seal_accepted_only, campaign_runtime_binding, gen1_launch_ledger,
)
from cardx.integrated.live_smoke import SubprocessLiveBackend, arms_from_sealed, build_sealed_authorization
from cardx.integrated.xai_campaign import active_foreign_workers, seed_registry
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.resources import AuthorizationLedger, BudgetJournal, memory_bytes, _disk_bytes
from cardx.transitions import read_json, write_json, writer_lock


def build_child(root, grant, pin):
    prefix = "qualification"
    proposals = {f"slot_{i}": {"schema_version": "h4_modular_v1", "components": [
        {"component": "clearance_normalized@1", "params": {"margin_m": 0.3}, "weight": weight},
        {"component": "progress_delta@1", "params": {}, "weight": progress},
    ]} for i, (weight, progress) in enumerate(((0.2, 0.8), (0.5, 0.5), (0.9, 0.2)))}
    write_json(root / "MOCK_PROPOSALS.json", proposals)
    admitted = admit_and_seal_accepted_only(proposals=proposals, root=root / "proposals", generation_id=prefix)
    sealed = admitted["sealed"]
    if len(sealed) != 3:
        raise H5Error("All three mock RewardSpecs must pass canonical H4")
    write_json(root / "ADMISSION.json", admitted)
    auth = build_sealed_authorization(run_root=root, sealed=sealed, generation_slots={prefix: sealed})
    for i, cfg in enumerate(auth["candidate_configs"].values()):
        cfg["config"].update(environment_profile=H15, seed=1_248_000_001 + i, validation_seed=1_249_000_001)
        cfg["scenario"].update(network_seed=1_248_000_001 + i, learner_seed=1_248_000_021 + i,
                               train_env_seed=1_248_000_041 + 3000 * i, validation_seed=1_249_000_001,
                               development_panel_id="h15-qualification-dev",
                               environment_contract=environment_contract(H15))
    auth["donor"].update(pin, evidence_repo_root=str(root.parent))
    auth.update(
        h15_qualification_parent=grant["authorization_sha256"],
        researcher_approved=True, generations_authorized=1, development_episode_ceiling=6,
        verification_episode_ceiling=1, independent_verification_authorized=False,
        interaction_limits={"train_probe": 3500, "development": 1200, "reconstruction": 800},
        committed_training_ceiling=3500, attempted_gradient_update_ceiling=3500,
        issued_epoch_seconds=grant["issued_epoch_seconds"], expires_epoch_seconds=grant["expires_epoch_seconds"],
        wall_ceiling_seconds=2700, cpu_ceiling_seconds=2700, elapsed_ceiling_seconds=2700,
        min_available_ram_bytes=4 << 30, min_free_disk_bytes=70 << 30,
        verification_scenario_registry={"seed": 1_250_000_001, "start_case": 0,
                                        "panel_id": "h15-qualification-unused-verification"},
        runtime_binding=grant["runtime_binding"],
    )
    from dataclasses import replace

    arms = []
    for arm in arms_from_sealed(prefix, sealed):
        cfg = auth["candidate_configs"][arm.candidate_id]["scenario"]
        arms.append(replace(arm, donor_digest=pin["expected_digest"], network_seed=cfg["network_seed"],
                            learner_seed=cfg["learner_seed"], train_env_seed=cfg["train_env_seed"]))
    return seal_authorization(auth), arms


def guard_preflight(root, grant):
    verify_smoke_authorization(grant, root)
    if campaign_runtime_binding() != grant["runtime_binding"]:
        raise H5Error("Qualification runtime identities changed")
    available = memory_bytes()[0]
    if available is None or available < 4 << 30 or shutil.disk_usage(root).free < 70 << 30:
        raise H5Error("Qualification host resource floor failed")
    if active_foreign_workers():
        raise H5Error("Another CARD-X worker is active")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("issue", "interrupt", "resume"))
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    grant_path = root / "SMOKE_GRANT.json"
    if args.phase == "issue":
        now = time()
        grant = seal_authorization({
            "scope": SCOPE, "researcher_approved": True, "environment_profile": H15,
            "donor_bootstrap": BOOTSTRAP_CAMPAIGN_OWNED, "provider_calls": 0, "api_cost_usd": 0,
            "limits": TOTAL_LIMITS, "run_root": str(root), "seed_registry": seed_registry(H15),
            "runtime_binding": campaign_runtime_binding(), "issued_epoch_seconds": now,
            "expires_epoch_seconds": now + 2700,
        })
        verify_smoke_authorization(grant, root)
        root.mkdir(parents=True, exist_ok=False)
        write_json(grant_path, grant)
        return
    grant = read_json(grant_path)
    guard_preflight(root, grant)
    digest = verify_smoke_authorization(grant, root)
    registry = AuthorizationLedger(root.parent / ".h15-qualification-launches" / "seals.jsonl")
    with writer_lock(root):
        if args.phase == "interrupt":
            registry.seal_open(authorization_sha256=digest, attempt_key=str(root),
                               interactions={"train_probe": TOTAL_LIMITS["charged_training"], "development": 2000,
                                             "reconstruction": 1000}, metadata=TOTAL_LIMITS)
            assert not (root / "donor").exists()
            write_json(root / "EMPTY_BANK.json", {"initial_training_transitions": 0, "pin_exists": False})
            pin, reused = acquire_live_donor(root, grant, stop_at=400)
            assert pin is None and not reused and not pin_path(root).exists()
            write_json(root / "INTERRUPTION_CHECKPOINT.json", donor_resource_summary(root, smoke=True))
            print("Controlled stop after the settled 400-step donor checkpoint", flush=True)
            return
        if len(registry.find(authorization_sha256=digest)) != 1 or not (root / "INTERRUPTION_CHECKPOINT.json").exists():
            raise H5Error("Resume requires the original durable launch and interruption receipt")
        pin, reused = acquire_live_donor(root, grant)
        if reused and not (root / "SEAL_REUSE.json").is_file():
            raise H5Error("A previously sealed donor requires its reuse receipt")
        digest_before = file_sha256(pin_path(root))
        donor_journal = root / "donor/budget/attempts.jsonl"
        journal_before = file_sha256(donor_journal)
        assert acquire_live_donor(root, grant) == (pin, True)
        assert file_sha256(pin_path(root)) == digest_before and file_sha256(donor_journal) == journal_before
        try:
            bind_campaign_donor(pin, verify_filesystem=True)
        except ValueError as exc:
            write_json(root / "SEAL_REUSE.json", {"donor_reused_without_work": True, "production_rejected": str(exc),
                                                 "pin_sha256": digest_before, "journal_sha256": journal_before})
        else:
            raise H5Error("Smoke donor accepted for production")
        stage = root / "generation"
        if stage.exists():
            prior = read_json(stage / "LEARNER_AUTH.json")
            if (prior.get("verification_episode_ceiling") != 0
                    or (stage / ".dispatch/claims.jsonl").exists()
                    or (stage / "budget/attempts.jsonl").exists()
                    or (stage / "candidates").exists()):
                raise H5Error("Existing candidate dispatch needs explicit reconciliation")
            write_json(root / "ZERO_DISPATCH_RECONCILIATION.json", {
                "previous": str(stage), "reason": "Legacy ledger schema requires a positive verification placeholder",
                "physical_dispatches": 0, "donor_reused": reused, "independent_verification_authorized": False,
            })
            stage = root / "generation-reconciled"
        stage.mkdir()
        auth, arms = build_child(stage, grant, pin)
        path = stage / "LEARNER_AUTH.json"
        write_json(path, auth)
        gen1_launch_ledger(stage).seal_open(authorization_sha256=auth["authorization_sha256"],
                                           attempt_key=str(stage), interactions=auth["interaction_limits"])
        backend = SubprocessLiveBackend(authorization_path=path, run_root=stage, search_id="h15-qualification")
        driver = LiveThinDriver(authorization=auth, backend=backend, root=stage, policy=auth["policy"])
        result = driver.run_generation(search_id="h15-qualification", arms=arms, generation_index=1)
        write_json(stage / "RESULT.json", result)
        write_json(stage / "TRACES.json", driver.traces)
        donor = donor_resource_summary(root, smoke=True)
        candidates = summarize_worker_journal(stage, auth)
        donor_attempts = BudgetJournal(root / "donor/budget", SMOKE_DONOR_LIMITS, create=False).snapshot()["settlements"]
        candidate_attempts = BudgetJournal(stage / "budget", auth["interaction_limits"], create=False).snapshot()["settlements"]
        totals = {
            "committed_training": donor["committed_training"] + candidates["committed"]["train_probe"],
            "charged_training": donor["charged_training"] + candidates["charged"]["train_probe"],
            "development": candidates["charged"]["development"],
            "reconstruction": donor["reconstruction"] + candidates["charged"]["reconstruction"],
        }
        assert not candidates["unknown_reserved"] and all(totals[k] <= v for k, v in TOTAL_LIMITS.items())
        assert digest_before == file_sha256(pin_path(root)) and journal_before == file_sha256(donor_journal)
        write_json(root / "COMPLETE.json", {"result": result, "totals": totals, "donor": donor,
                   "candidate_resources": candidates, "donor_attempts": donor_attempts,
                   "candidate_attempts": candidate_attempts, "provider_calls": 0, "api_cost_usd": 0,
                   "elapsed_seconds": time() - grant["issued_epoch_seconds"], "disk_bytes": _disk_bytes(root)})
        print(json.dumps(totals), flush=True)


if __name__ == "__main__":
    main()
