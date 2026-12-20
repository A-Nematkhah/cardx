"""Bounded physical H15 integration smoke. All proposals are generated locally."""
import argparse
from pathlib import Path
from time import time

from cardx.auth_seal import seal_authorization
from cardx.environment_profile import H15
from cardx.evolution_v2 import VERSION
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_donor import (
    BOOTSTRAP_CAMPAIGN_OWNED, acquire_live_donor, donor_resource_summary,
)
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.integrated.evolution_campaign import append_development, candidate_boundary, evolutionary_request
from cardx.integrated.h15_qualification_contract import INTEGRATION_LIMITS, SCOPE, verify_smoke_authorization
from cardx.integrated.live_driver import (
    LiveThinDriver, admit_and_seal_accepted_only, campaign_runtime_binding, gen1_launch_ledger,
)
from cardx.integrated.live_smoke import SubprocessLiveBackend
from cardx.integrated.xai_campaign import child_authorization, generation_prefix, seed_registry
from cardx.integrated.xai_generation import request_body
from cardx.resources import AuthorizationLedger
from cardx.transitions import read_json, write_json, writer_lock
from scripts.h15_evolution_mock import mock_envelope
from scripts.qualify_h15_self_contained import guard_preflight


def build_child(stage, generation, sealed, grant, pin, recon_remaining):
    child, arms = child_authorization(stage, generation, sealed, grant, donor_pin=pin)
    for candidate in child["candidate_configs"].values():
        candidate["config"].update(steps=2000, checkpoint_every=500, shard_size=500)
        candidate.update(horizon=2000, recovery_every=500, fingerprint_steps=[500, 1000])
    child["development_scenario_registry"]["scenario_ids"] = child["development_scenario_registry"]["scenario_ids"][:1]
    child.update(
        execution_mode="LIVE_SMOKE", policy="SHARED_THIN_3_SMOKE_V1",
        h15_qualification_parent=grant["authorization_sha256"],
        independent_verification_authorized=False, development_episode_ceiling=5, verification_episode_ceiling=1,
        interaction_limits={"train_probe": 2500, "development": 1000, "reconstruction": max(1, recon_remaining)},
        committed_training_ceiling=2500, attempted_gradient_update_ceiling=2500,
        min_available_ram_bytes=4 << 30, min_free_disk_bytes=70 << 30, max_additional_disk_bytes=5 << 30,
    )
    return seal_authorization(child), arms


def run(root, grant):
    digest = verify_smoke_authorization(grant, root)
    guard_preflight(root, grant)
    ledger = AuthorizationLedger(root.parent / ".h15-evolution-smoke-launches" / "seals.jsonl")
    with writer_lock(root):
        ledger.seal_open(authorization_sha256=digest, attempt_key=str(root),
                         interactions={"train_probe": 12_000, "development": 3000, "reconstruction": 1000})
        if (root / "donor").exists():
            raise H5Error("Physical integration smoke must start with an empty bank")
        pin, reused = acquire_live_donor(root, grant)
        if reused or acquire_live_donor(root, grant) != (pin, True):
            raise H5Error("Physical smoke donor lifecycle failed")
        donor = donor_resource_summary(root, smoke=True)
        costs = dict(committed_training=donor["committed_training"], charged_training=donor["charged_training"],
                     development=0, reconstruction=donor["reconstruction"])
        memory, history, stages = None, ([], []), []
        for generation in range(1, 4):
            verify_smoke_authorization(grant, root)
            stage = root / f"g{generation}"
            stage.mkdir()
            body = (request_body(generation, None, environment_profile=H15) if generation == 1
                    else evolutionary_request(generation, memory, H15))
            write_json(stage / "MOCK_REQUEST.json", body)
            enveloped = mock_envelope(body)
            write_json(stage / "MOCK_RESPONSE.json", enveloped)
            eligible, evolution = candidate_boundary(generation, True, memory, enveloped)
            if evolution is not None:
                write_json(stage / "EVOLUTION_ADMISSION.json", evolution)
            admitted = admit_and_seal_accepted_only(root=stage, generation_id=f"gen{generation}",
                                                    proposals=eligible, partial=evolution is not None)
            write_json(stage / "ADMISSION.json", admitted)
            if not admitted["sealed"]:
                stages.append({"generation": generation, "status": "ABSTAINED_NO_ADMITTED_SLOTS"})
                break
            recon_remaining = INTEGRATION_LIMITS["reconstruction"] - costs["reconstruction"]
            if (recon_remaining <= 0 or costs["committed_training"] + 2500 > INTEGRATION_LIMITS["committed_training"]
                    or costs["charged_training"] + 2500 > INTEGRATION_LIMITS["charged_training"]
                    or costs["development"] + 1000 > INTEGRATION_LIMITS["development"]):
                raise H5Error("Stop at the sealed smoke resource boundary")
            child, arms = build_child(stage, generation, admitted["sealed"], grant, pin, recon_remaining)
            path = stage / "LEARNER_AUTH.json"
            write_json(path, child)
            gen1_launch_ledger(stage).seal_open(authorization_sha256=child["authorization_sha256"],
                                               attempt_key=str(stage), interactions=child["interaction_limits"])
            backend = SubprocessLiveBackend(authorization_path=path, run_root=stage, search_id=f"evo-smoke-{generation}")
            driver = LiveThinDriver(authorization=child, backend=backend, root=stage, policy=child["policy"])
            result = driver.run_generation(search_id=f"evo-smoke-{generation}", arms=arms, generation_index=1)
            write_json(stage / "RESULT.json", result)
            write_json(stage / "TRACES.json", driver.traces)
            receipt = summarize_worker_journal(stage, child)
            write_json(stage / "ACTUAL_RESOURCES.json", receipt)
            if receipt["unknown_reserved"] or receipt["failed_attempts"]:
                raise H5Error("Physical smoke has unresolved or failed consumption")
            costs["committed_training"] += receipt["committed"]["train_probe"]
            costs["charged_training"] += receipt["charged"]["train_probe"]
            for bucket in ("development", "reconstruction"):
                costs[bucket] += receipt["charged"][bucket]
            assert all(costs[k] <= INTEGRATION_LIMITS[k] for k in costs)
            stages.append({"generation": generation, "status": result["status"], "cost": receipt["charged"]})
            memory = append_development(generation, generation_prefix(generation, H15), admitted, enveloped, evolution,
                                        driver.traces, history, episodes=driver.development_episodes)
            write_json(stage / "EVOLUTION_MEMORY.json", memory)
        write_json(root / "COMPLETE.json", {"generations": stages, "costs": costs, "donor": donor,
                   "provider_requests": 0, "api_cost_usd": 0, "duration_seconds": time() - grant["issued_epoch_seconds"]})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    args = p.parse_args()
    root = args.root.resolve()
    now = time()
    grant = seal_authorization({
        "scope": SCOPE, "researcher_approved": True, "environment_profile": H15,
        "donor_bootstrap": BOOTSTRAP_CAMPAIGN_OWNED, "provider_calls": 0, "api_cost_usd": 0,
        "integration_smoke": True, "evolution_contract": VERSION, "limits": INTEGRATION_LIMITS,
        "run_root": str(root), "seed_registry": seed_registry(H15), "runtime_binding": campaign_runtime_binding(),
        "evidence_root": str(root.parent), "issued_epoch_seconds": now, "expires_epoch_seconds": now + 3600,
    })
    verify_smoke_authorization(grant, root)
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "SMOKE_GRANT.json", grant)
    run(root, grant)


if __name__ == "__main__":
    main()
