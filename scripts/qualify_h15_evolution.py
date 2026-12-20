"""Bounded physical H15 integration smoke. All proposals are generated locally."""
import argparse
import os
from pathlib import Path
from time import time

from cardx.auth_seal import seal_authorization
from cardx.environment_profile import H15
from cardx.evolution_v2 import VERSION
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_donor import (
    BOOTSTRAP_CAMPAIGN_OWNED, acquire_live_donor, donor_resource_summary,
)
from cardx.integrated.adaptive_stopping import StoppingThresholds, decide_qualification_smoke
from cardx.integrated.dynamic_bank import Composition, publish
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.integrated.evolution_campaign import append_development, candidate_boundary, evolutionary_request
from cardx.integrated.h15_qualification_contract import INTEGRATION_LIMITS, SCOPE, verify_smoke_authorization
from cardx.integrated.live_driver import (
    LiveThinDriver, admit_and_seal_accepted_only, campaign_runtime_binding, gen1_launch_ledger,
)
from cardx.integrated.live_smoke import SubprocessLiveBackend
from cardx.integrated.xai_campaign import child_authorization, generation_prefix, seed_registry
from cardx.integrated.xai_generation import request_body
from cardx.resources import AuthorizationLedger, require_physical_execution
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
    qualifying = grant.get("ags_deb_qualification") is True
    if qualifying and os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved":
        raise H5Error("V1.1 qualification requires the reserved runtime scope")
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
        native_pin = pin
        if qualifying:
            pin = publish(root, 1, native_pin, Composition(), campaign_digest=digest, smoke_grant=grant)
        memory, history, stages, looks = None, ([], []), [], []
        for generation in range(1, 3 if qualifying else 4):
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
            if qualifying:
                for event in driver.traces:
                    if event["event"] == "train_eval":
                        looks.append({
                            "source_role": "development", "generation": generation,
                            "candidate_id": event["candidate_id"], "age": event["target"],
                            "episode_count": len(event["development_rows"]), "clean_success": event["clean"],
                            "unsafe_episodes": event["unsafe"], "receipt": event["development_attempt_id"],
                        })
                candidates = [arm.candidate_id for arm in arms]
                remaining = {key: limit - costs[key] for key, limit in INTEGRATION_LIMITS.items()}
                remaining["can_dispatch"] = (generation == 1 and remaining["committed_training"] >= 2500
                                             and remaining["charged_training"] >= 2500
                                             and remaining["development"] >= 1000 and remaining["reconstruction"] > 0)
                decision = decide_qualification_smoke(generation, looks, candidates, remaining, StoppingThresholds())
                write_json(stage / "AGS_DECISION.json", decision)
                stages[-1].update(bank_version=pin["experience_bank_version"], bank_digest=pin["expected_digest"],
                                  ags_reason=decision["reason"])
                if generation == 2:
                    verify_updated_bank(stage, child, pin, result, receipt)
                    replay_updated_generation(root, grant, native_pin, pin, child, arms, result, receipt)
                if decision["state"] == "TERMINAL":
                    break
                pin = publish(root, generation + 1, native_pin, Composition(), campaign_digest=digest,
                              ages=result["ages"], smoke_grant=grant)
        if qualifying and (len(stages) != 2 or not (root / "g2/RECOVERY.json").is_file()):
            raise H5Error("V1.1 qualification requires settled work and recovery on the advanced bank")
        write_json(root / "COMPLETE.json", {"generations": stages, "costs": costs, "donor": donor,
                   "provider_requests": 0, "api_cost_usd": 0, "duration_seconds": time() - grant["issued_epoch_seconds"]})


def replay_updated_generation(root, grant, native_pin, pin, child, arms, result, receipt):
    stage = root / "g2"
    search_id = "evo-smoke-2"

    class SettledReplayBackend(SubprocessLiveBackend):
        def _run(self, cmd):
            raise H5Error("Settled evidence recovery cannot dispatch physical work")

    if not (root / "banks/v2/BANK.json").is_file():
        raise H5Error("Settled evidence recovery cannot build a new bank")
    recovery = SettledReplayBackend(authorization_path=stage / "LEARNER_AUTH.json",
                                    run_root=stage, search_id=search_id)
    recovered = LiveThinDriver(authorization=child, backend=recovery, root=stage, policy=child["policy"])
    recovered.prepare_recovery()
    replay_result = recovered.run_generation(search_id=search_id, arms=arms, generation_index=1)
    same_pin = publish(root, 2, native_pin, Composition(), campaign_digest=grant["authorization_sha256"],
                       ages=read_json(root / "g1" / "RESULT.json")["ages"], smoke_grant=grant)
    actual = summarize_worker_journal(stage, child)
    stable = lambda row: {k: v for k, v in row.items() if k != "elapsed_since_grant_issue_seconds"}
    if recovery.pending_replay or result != replay_result or same_pin != pin or stable(actual) != stable(receipt):
        raise H5Error("Recovery changed bank pin, scheduler or worker accounting")
    write_json(stage / "RECOVERY.json", {"settled_replay": True, "bank_digest": pin["expected_digest"],
               "additional_worker_dispatches": 0, "bank_recompiled": False})


def reconcile(root):
    """Complete evidence-only replay of one already settled V1.1 acquisition."""
    from cardx.integrated.campaign_donor import pin_path

    if os.environ.get("CARDX_EXECUTION_SCOPE") != "offline":
        raise H5Error("Evidence reconciliation requires offline runtime authorization")
    with writer_lock(root):
        if (root / "COMPLETE.json").exists():
            raise H5Error("Qualification already completed")
        grant = read_json(root / "SMOKE_GRANT.json")
        digest = verify_smoke_authorization(grant, root)
        if grant.get("ags_deb_qualification") is not True:
            raise H5Error("Unexpected qualification grant")
        native = read_json(pin_path(root))
        donor = donor_resource_summary(root, smoke=True)
        costs = dict(committed_training=donor["committed_training"], charged_training=donor["charged_training"],
                     development=donor["charged_evaluation"], reconstruction=donor["reconstruction"])
        stages = []
        for g in (1, 2):
            stage = root / f"g{g}"
            authorization = read_json(stage / "LEARNER_AUTH.json")
            receipt = read_json(stage / "ACTUAL_RESOURCES.json")
            result = read_json(stage / "RESULT.json")
            decision = read_json(stage / "AGS_DECISION.json")
            if receipt["failed_attempts"] or receipt["unknown_reserved"] or receipt["unresolved_dispatch"]:
                raise H5Error("Unsettled physical work prevents evidence reconciliation")
            costs["committed_training"] += receipt["committed"]["train_probe"]
            costs["charged_training"] += receipt["charged"]["train_probe"]
            for bucket in ("development", "reconstruction"):
                costs[bucket] += receipt["charged"][bucket]
            supplied_pin = authorization["donor"]
            stages.append({"generation": g, "status": result["status"], "cost": receipt["charged"],
                           "bank_version": supplied_pin["experience_bank_version"],
                           "bank_digest": supplied_pin["expected_digest"], "ags_reason": decision["reason"]})
            if g == 2:
                if not (root / "banks/v2/BANK.json").is_file():
                    raise H5Error("Evidence recovery cannot compile a new bank")
                pin = publish(root, 2, native, Composition(), campaign_digest=digest,
                              ages=read_json(root / "g1/RESULT.json")["ages"], smoke_grant=grant)
                sealed = read_json(stage / "ADMISSION.json")["sealed"]
                _, arms = child_authorization(stage, 2, sealed, grant, donor_pin=pin)
                if pin["expected_digest"] != supplied_pin["expected_digest"]:
                    raise H5Error("Sealed child differs from recovered bank")
                verify_updated_bank(stage, authorization, pin, result, receipt)
                replay_updated_generation(root, grant, native, pin, authorization, arms, result, receipt)
        if any(costs[k] > limit for k, limit in INTEGRATION_LIMITS.items()):
            raise H5Error("Qualification exceeded its authorization")
        write_json(root / "COMPLETE.json", {"generations": stages, "costs": costs, "donor": donor,
                   "provider_requests": 0, "api_cost_usd": 0, "duration_seconds": time() - grant["issued_epoch_seconds"],
                   "evidence_reconciliation_only": True})


def verify_updated_bank(stage, child, pin, outcome, receipt):
    import numpy as np

    from cardx.event_reward import events_from_archive_row
    from cardx.experience.checkpoint_ext import verify_shared_checkpoint
    from cardx.experience.relabel import RelabelCache
    from cardx.h2.live_train import load_h15_campaign_bank, reward_spec_for_authorized
    from cardx.h4.composer import compose_modular_reward
    from cardx.h4.contracts import parse_modular_spec
    from cardx.recording import checkpoint_link

    publication = read_json(Path(pin["bank_publication"]))
    if not any(row["candidate"] != "native" and row["selected"] > 0 for row in publication["counts"]):
        raise H5Error("Updated bank did not ingest candidate training experience")
    bank = load_h15_campaign_bank(pin, smoke_digest=child["h15_qualification_parent"])
    results = []
    for candidate_id, age in outcome["ages"].items():
        if not age:
            continue
        checkpoint, _ = checkpoint_link(stage / "candidates" / candidate_id)
        shared = verify_shared_checkpoint(checkpoint)
        learner = read_json(checkpoint / "checkpoint.json")
        if (shared["bank_content_digest"] != pin["expected_digest"] or shared["shared_ratio"] != 0.5
                or learner["updates"] <= 0):
            raise H5Error("Updated bank checkpoint lacks pin or learner updates")
        artifact = child["modular_by_candidate"][candidate_id]
        spec = reward_spec_for_authorized(artifact["identity"]["reward_id"], authorization=child,
                                          modular_artifact=artifact["artifact"], candidate_id=candidate_id)
        modular = parse_modular_spec(spec.modular_json)
        rows = np.arange(len(bank))
        actual = RelabelCache(spec).label_batch(bank, rows)
        expected = np.asarray([
            compose_modular_reward(bank.pre_obs[i], bank.actions[i], bank.next_obs[i],
                                   events_from_archive_row(**bank.canonical_events(i)), spec=modular)[0]
            for i in rows
        ], dtype=np.float32)
        if not np.array_equal(actual, expected):
            raise H5Error("Updated bank recipient reward parity mismatch")
        results.append({"candidate": candidate_id, "updates": learner["updates"], "rows": len(rows),
                        "max_abs_error": 0.0, "spec_sha256": spec.modular_spec_sha256})
    if not results or receipt["committed"]["train_probe"] == 0:
        raise H5Error("No updated bank learner completion")
    write_json(stage / "UPDATED_BANK_PARITY.json", {"bank_digest": pin["expected_digest"], "recipients": results})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--ags-deb", action="store_true")
    p.add_argument("--reconcile", action="store_true")
    args = p.parse_args()
    if args.reconcile:
        reconcile(args.root.resolve())
        return
    require_physical_execution("qualification dispatch", reservation_required=False)
    if args.ags_deb:
        os.environ["CARDX_EXECUTION_SCOPE"] = "reserved"
    root = args.root.resolve()
    now = time()
    grant = seal_authorization({
        "scope": SCOPE, "researcher_approved": True, "environment_profile": H15,
        "donor_bootstrap": BOOTSTRAP_CAMPAIGN_OWNED, "provider_calls": 0, "api_cost_usd": 0,
        "integration_smoke": True, "evolution_contract": VERSION, "limits": INTEGRATION_LIMITS,
        "run_root": str(root), "seed_registry": seed_registry(H15), "runtime_binding": campaign_runtime_binding(),
        "evidence_root": str(root.parent), "issued_epoch_seconds": now, "expires_epoch_seconds": now + 3600,
    })
    if args.ags_deb:
        grant = seal_authorization({**grant, "ags_deb_qualification": True})
    verify_smoke_authorization(grant, root)
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "SMOKE_GRANT.json", grant)
    run(root, grant)


if __name__ == "__main__":
    main()
