"""Run typed xAI generations through the existing canonical live Thin-3 driver."""
from __future__ import annotations

import argparse
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
from time import time

from cardx.auth_seal import seal_authorization
from cardx.files import file_sha256
from cardx.h2.contracts import EXPECTED_DONOR_PATH
from cardx.h2.source import bind_campaign_donor, bind_existing_frozen_donor
from cardx.environment_profile import H10, H15, environment_contract
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_ledger import load_campaign_ledger, summarize_worker_journal
from cardx.integrated.external_llm_interface import load_json_strict
from cardx.integrated.live_driver import (
    LiveThinDriver, admit_and_seal_accepted_only, campaign_runtime_binding, gen1_launch_ledger,
    verify_campaign_grant,
)
from cardx.integrated.live_smoke import (
    SubprocessLiveBackend, arms_from_sealed, build_sealed_authorization, publish_heartbeat,
)
from cardx.integrated.xai_generation import (
    RESERVE_TICKS, GenerationProvider, XaiTransport, immutable_json, request_body, seal_live_grant, verify_grant,
)
from cardx.resources import AuthorizationLedger, memory_bytes
from cardx.scenarios import CASE_SIZES, Reservation, check_isolation
from cardx.transitions import write_json, writer_lock
from cardx.evolution_v2 import VERSION as EVOLUTION_VERSION
from cardx.integrated.evolution_campaign import append_development, candidate_boundary, provider_cleared

GIB = 1 << 30
TRAIN_PER_GENERATION = 450_000
CHARGED_TRAIN_PER_GENERATION = 510_000
EVALUATION_PER_GENERATION = 44_000
RECONSTRUCTION_PER_GENERATION = 1_800
CAMPAIGN_COMMITTED = 1_350_000
CAMPAIGN_CHARGED_TRAIN = 1_530_000
CAMPAIGN_EVALUATION = 132_000
CAMPAIGN_RECONSTRUCTION = 5_400
POLICY = "SHARED_THIN_3_V1"
WORKER_MARKERS = (
    "cardx.integrated", "_integrated_live_segment_worker", "_integrated_live_eval_worker",
    "scientific_pilot", "live_smoke", "xai_campaign", "tap_", "run_h5",
)


def seed_registry(profile=H10):
    """Distinct prospective train, development and verification blocks."""
    registry = {}
    ranges = {"train": [], "development": [], "validation": []}
    for generation in range(1, 4):
        base = (1_100_000_000 if profile == H10 else 1_200_000_000) + generation * 10_000_000
        row = {"network_seed": base + 1, "learner_seed": base + 2, "train_env_seed": base + 3,
               "validation_seed": base + 1_000_000, "verification_seed": base + 2_000_000}
        ranges["train"].append(Reservation("train", row["train_env_seed"], 0, 300_001, CASE_SIZES["train"]))
        ranges["development"].append(Reservation("val", row["validation_seed"], 0, 20, CASE_SIZES["val"]))
        ranges["validation"].append(Reservation("val", row["verification_seed"], 0, 100, CASE_SIZES["val"]))
        registry[str(generation)] = row
    roles = check_isolation(ranges)
    for intervals in roles.values():
        for left, right in zip(intervals, intervals[1:]):
            if left[1] >= right[0]:
                raise H5Error("xAI generation seed allocations overlap")
    return registry


def generation_prefix(generation, profile=H10):
    prefix = f"gen{generation}"
    return prefix if profile == H10 else f"h15-{prefix}"


def child_authorization(root, generation, sealed, grant, donor_pin=None):
    planned = grant["seed_registry"][str(generation)]
    profile = grant.get("environment_profile", H10)
    prefix = generation_prefix(generation, profile)
    body = build_sealed_authorization(run_root=root, sealed=sealed, generation_slots={prefix: sealed})
    dev = {"panel_id": f"xai-{prefix}-dev", "seed": planned["validation_seed"],
           "start_case": 0, "scenario_ids": [f"xai-{prefix}-dev-{i}" for i in range(20)]}
    verify = {"panel_id": f"xai-{prefix}-independent", "seed": planned["verification_seed"],
              "start_case": 0, "scenario_ids": [f"xai-{prefix}-independent-{i}" for i in range(100)]}
    for cfg in body["candidate_configs"].values():
        cfg["config"].update(seed=planned["network_seed"], validation_seed=planned["validation_seed"],
                             steps=300_000, checkpoint_every=50_000, shard_size=500)
        cfg["scenario"].update(planned, development_panel_id=dev["panel_id"],
                               verification_panel_id=verify["panel_id"])
        if profile != H10:
            cfg["config"]["environment_profile"] = profile
            cfg["scenario"]["environment_contract"] = environment_contract(profile)
        cfg.update(horizon=300_000, recovery_every=50_000, fingerprint_steps=[50_000, 100_000, 300_000])
    body["donor"].update(path=str(Path(grant["evidence_root"]) / EXPECTED_DONOR_PATH),
                         evidence_repo_root=grant["evidence_root"])
    if profile != H10:
        pin = donor_pin if donor_pin is not None else grant.get("h15_donor")
        if not pin:
            raise H5Error("H15 candidate training requires the campaign donor pin")
        body["donor"].update(pin)
        body["donor"].update(shared_ratio=0.5, mode="EXISTING_FROZEN")
    duration = grant["expires_epoch_seconds"] - grant["issued_epoch_seconds"]
    body.update(
        status="AUTHORIZED_XAI_H4_TRAINING_CHILD", execution_mode="LIVE_SCIENTIFIC_PILOT", policy=POLICY,
        authorized=True, researcher_approved=True, generations_authorized=1, slots_per_generation=3,
        authorization_id=f"{grant['authorization_sha256']}:generation-{generation}",
        parent_campaign_sha256=grant["authorization_sha256"], xai_generation_child=generation,
        h5_ingest_development=False, h5_child_generation=False, provider_calls=0,
        independent_verification_authorized=True, development_scenario_registry=dev,
        verification_scenario_registry=verify, runtime_binding=grant.get("runtime_binding"),
        interaction_limits={"train_probe": CHARGED_TRAIN_PER_GENERATION, "development": EVALUATION_PER_GENERATION,
                            "reconstruction": RECONSTRUCTION_PER_GENERATION},
        committed_training_ceiling=TRAIN_PER_GENERATION, attempted_gradient_update_ceiling=CHARGED_TRAIN_PER_GENERATION,
        development_episode_ceiling=120, verification_episode_ceiling=100, wall_ceiling_seconds=duration,
        cpu_ceiling_seconds=duration, elapsed_ceiling_seconds=duration, max_additional_disk_bytes=20 * GIB,
        issued_epoch_seconds=grant["issued_epoch_seconds"], expires_epoch_seconds=grant["expires_epoch_seconds"],
        min_available_ram_bytes=3 * GIB, min_free_disk_bytes=50 * GIB,
    )
    if grant.get("evolution_contract"):
        body["evolution_contract"] = grant["evolution_contract"]
    arms = [replace(arm, network_seed=planned["network_seed"], learner_seed=planned["learner_seed"],
                    train_env_seed=planned["train_env_seed"])
            for arm in arms_from_sealed(prefix, sealed, allow_partial=True)]
    if profile != H10:
        arms = [replace(arm, donor_digest=body["donor"]["expected_digest"]) for arm in arms]
    return seal_authorization(body), arms


def development_feedback(generation, admission, envelope, result, traces, provenance, resources=None,
                         candidate_prefix=None):
    """Provide only development aggregates and development decisions to the provider."""
    slots = []
    prefix = candidate_prefix or f"gen{generation}"
    for row in admission["admission"]["slots"]:
        slot = row["slot"]
        cid = f"{prefix}_{slot}"
        looks = []
        for event in traces:
            if event["event"] != "train_eval" or event["candidate_id"] != cid:
                continue
            rows = event.get("development_rows")
            if not isinstance(rows, list) or len(rows) != 20:
                raise H5Error("Settled development evidence is missing its 20 episode rows")
            looks.append({
                "age": event["target"], "episode_count": len(rows),
                "clean_success": event["clean"], "unsafe_episodes": event["unsafe"],
                "timeout_episodes": sum(bool(r["timeout"]) for r in rows),
                "discomfort_steps": sum(r["discomfort_steps"] for r in rows),
                "median_normalized_progress": median(r["normalized_goal_progress"] for r in rows),
                "training_charged": event["training_charged"], "training_committed": event["training_committed"],
                "training_wall_seconds": event["training_wall_seconds"],
                "development_steps_physical": event["physical_evaluation_steps"],
                "development_steps_charged": event["charged_evaluation_interactions"],
                "reconstruction_charged": event["reconstruction_charged"],
                "reward_component_diagnostics": event.get("reward_component_diagnostics"),
            })
        candidate = {"slot": slot, "candidate_id": cid, "admission": row["status"],
                     "rejection_reason": row.get("reason"), "lineage": f"L_{cid}",
                     "development_looks": looks, "learning_curve_ages": [look["age"] for look in looks]}
        if slot in admission["sealed"]:
            candidate.update(reward_spec=envelope[slot], spec_digest=admission["sealed"][slot]["spec_digest"])
        slots.append(candidate)
    if not any(slot["development_looks"] for slot in slots):
        raise H5Error("No admissible development evidence for another generation")
    # Verification can modify top-level status/reason. Use the actual H2 intents only.
    terminal = [row for row in result["decisions"] if row["action"] in ("LOCK", "ABSTAIN")][-1]
    packet = {
        "generation": generation, "candidate_slots": slots,
        "h2_decision": {"action": terminal["action"], "candidate_id": terminal["candidate_id"],
                        "reason": terminal["reason"]},
        "provider_usage": {key: provenance[key] for key in ("input_tokens", "output_tokens", "cost_in_usd_ticks")},
        "held_out_or_verification_excluded": True,
    }
    if resources is not None:
        packet["resource_consumption"] = resources
    return packet


def campaign_totals(root, generations):
    totals = {"committed_training": 0, "charged_training": 0, "charged_evaluation": 0, "reconstruction": 0}
    for generation in range(1, generations + 1):
        stage = Path(root) / f"g{generation}"
        ledger = load_campaign_ledger(stage)
        totals["committed_training"] += int(ledger["totals"].get("committed_training") or 0)
        totals["charged_training"] += int(ledger["totals"].get("physical_training_interactions") or 0)
        totals["charged_evaluation"] += int(ledger["totals"].get("charged_evaluation_interactions") or 0)
        totals["reconstruction"] += int(ledger["totals"].get("reconstruction_interactions") or 0)
    if (totals["committed_training"] > CAMPAIGN_COMMITTED
            or totals["charged_training"] > CAMPAIGN_CHARGED_TRAIN
            or totals["charged_evaluation"] > CAMPAIGN_EVALUATION
            or totals["reconstruction"] > CAMPAIGN_RECONSTRUCTION):
        raise H5Error("xAI campaign exceeded a sealed cumulative resource ceiling")
    donor_root = Path(root) / "donor"
    if donor_root.exists():
        from cardx.integrated.campaign_donor import (
            DONOR_EVALUATION_CEILING, DONOR_RECONSTRUCTION_CEILING, DONOR_TRAINING_CEILING,
            donor_resource_summary,
        )
        donor = donor_resource_summary(root)
        if (donor["committed_training"] > DONOR_TRAINING_CEILING
                or donor["charged_evaluation"] > DONOR_EVALUATION_CEILING
                or donor["reconstruction"] > DONOR_RECONSTRUCTION_CEILING):
            raise H5Error("Campaign donor acquisition exceeded its sealed resource ceiling")
        totals["donor_committed_training"] = donor["committed_training"]
        totals["donor_charged_training"] = donor["charged_training"]
        totals["donor_charged_evaluation"] = donor["charged_evaluation"]
        totals["donor_reconstruction"] = donor["reconstruction"]
        totals["donor_inclusive_committed_training"] = totals["committed_training"] + donor["committed_training"]
    return totals


def active_foreign_workers(current_pid=None):
    current_pid = os.getpid() if current_pid is None else current_pid
    # Windows venv python.exe is a launcher; the interpreter child is the live PID.
    owned = {current_pid, os.getppid()}
    if os.name != "nt":
        return []
    command = (
        "Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" | "
        "Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    )
    try:
        raw = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", command], text=True, timeout=20,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        raise H5Error("Unable to inspect active Python workers before dispatch") from None
    if not raw:
        return []
    rows = json.loads(raw)
    if isinstance(rows, dict):
        rows = [rows]
    found = []
    for row in rows:
        pid = int(row.get("ProcessId") or 0)
        line = row.get("CommandLine") or ""
        if pid in owned or pid == 0 or not line:
            continue
        lowered = line.lower()
        if any(marker.lower() in lowered for marker in WORKER_MARKERS):
            found.append({"pid": pid, "command": line})
    return found


def _remaining_resources(generation, grant, provider):
    from cardx.integrated.xai_generation import worst_case_request_usd

    # Ignore later journal entries when replaying a closed generation boundary.
    reserved = [r["metadata"]["reserved_ticks"] for r in provider.reservations()
                if r["metadata"]["generation"] <= generation]
    requests = grant["max_requests"] - len(reserved)
    ticks = grant["cost_ceiling_ticks"] - sum(reserved)
    return {
        "provider_requests": requests, "provider_ticks": ticks,
        "committed_training_unallocated": CAMPAIGN_COMMITTED - generation * TRAIN_PER_GENERATION,
        "charged_training_unallocated": CAMPAIGN_CHARGED_TRAIN - generation * CHARGED_TRAIN_PER_GENERATION,
        "charged_evaluation_unallocated": CAMPAIGN_EVALUATION - generation * EVALUATION_PER_GENERATION,
        "reconstruction_unallocated": CAMPAIGN_RECONSTRUCTION - generation * RECONSTRUCTION_PER_GENERATION,
        "can_dispatch": (generation < grant["generations"] and requests > 0 and ticks >= RESERVE_TICKS
                         and ticks / 10_000_000_000 >= worst_case_request_usd()),
    }

def _stop_decision(stage, generation, grant, provider, policy, evidence, candidates):
    from cardx.integrated.adaptive_stopping import decide

    decision = decide(generation, evidence, candidates, _remaining_resources(generation, grant, provider),
                      policy, maximum=grant["generations"])
    immutable_json(stage / "AGS_DECISION.json", decision)
    return decision


def run_campaign(root, grant, transport, *, backend_factory=None, resume=False, donor_acquirer=None):
    """Use one parent provider grant and distinct serial learner-only child stages."""
    root = Path(root).resolve()
    digest = verify_grant(grant, root)
    fixture = grant.get("fixture_only") is True
    if fixture != (backend_factory is not None):
        raise H5Error("Only offline fixtures can inject a learner backend")
    if grant.get("seed_registry") != seed_registry(grant.get("environment_profile", H10)):
        raise H5Error("Campaign seed allocation failed its sealed identity")
    if not fixture:
        live_preflight(grant, root, transport)
    root.mkdir(exist_ok=True, parents=True)
    owner = root / ".owner"
    owner.mkdir(exist_ok=True)
    registry = AuthorizationLedger(root.parent / ".xai-campaign-launches" / "seals.jsonl")
    provider = GenerationProvider(root, grant, transport)
    with writer_lock(owner):
        existing = registry.find(attempt_key=str(root))
        if existing:
            if not resume or len(existing) != 1 or existing[0]["authorization_sha256"] != digest:
                raise H5Error("Campaign was already sealed; only original-grant recovery is allowed")
        else:
            if resume:
                raise H5Error("Missing original campaign launch seal")
            registry.seal_open(authorization_sha256=digest, attempt_key=str(root), interactions={})
        from cardx.integrated.campaign_donor import resolve_campaign_donor

        donor_pin = resolve_campaign_donor(root, grant, fixture=fixture, acquirer=donor_acquirer)
        policy = rule = None
        native_pin = donor_pin
        if grant.get("adaptive_stopping"):
            from cardx.integrated.adaptive_stopping import StoppingThresholds

            policy = StoppingThresholds.from_config(grant["adaptive_stopping"]["parameters"])
        if grant.get("dynamic_bank"):
            from cardx.integrated.dynamic_bank import Composition, publish

            rule = Composition.from_config(grant["dynamic_bank"]["parameters"])
            donor_pin = publish(root, 1, native_pin, rule, campaign_digest=digest, fixture=fixture)
        decision = None
        ags_evidence = []
        bank_budget_exhausted = False
        feedback = None
        history = ([], [])
        evolving = grant.get("evolution_contract") == EVOLUTION_VERSION
        summaries = []
        for generation in range(1, grant["generations"] + 1):
            verify_grant(grant, root)
            if (root / "STOP").is_file():
                raise H5Error("Campaign has been paused at an operator boundary")
            if not fixture:
                workers = active_foreign_workers()
                if workers:
                    raise H5Error("Another CARD-X training worker is active; dispatch refused")
            stage = root / f"g{generation}"
            stage.mkdir(exist_ok=True)
            publish_heartbeat(root, "GENERATION", generation=generation, worker_status=str(stage / "HEARTBEAT.json"))
            envelope, provenance = provider.get(stage, generation, feedback)
            proposals, evolution = candidate_boundary(generation, evolving, feedback, envelope)
            if evolution is not None:
                immutable_json(stage / "EVOLUTION_ADMISSION.json", evolution)
            admitted = admit_and_seal_accepted_only(
                root=stage, generation_id=f"gen{generation}", proposals=proposals, resume=resume,
                partial=evolution is not None,
            )
            immutable_json(stage / "ADMISSION.json", admitted)
            if not admitted["sealed"]:
                outcome = {"status": "ABSTAINED_NO_ADMITTED_SLOTS", "decisions": [], "ages": {}}
                immutable_json(stage / "RESULT.json", outcome)
                if policy is not None:
                    prefix = generation_prefix(generation, grant.get("environment_profile", H10))
                    feedback = append_development(generation, prefix, admitted, envelope, evolution, [], history,
                                                  episodes=20)
                    immutable_json(stage / "EVOLUTION_MEMORY.json", feedback)
                    decision = _stop_decision(stage, generation, grant, provider, policy, ags_evidence, [])
                summaries.append(outcome["status"])
                break
            child, arms = child_authorization(stage, generation, admitted["sealed"], grant, donor_pin=donor_pin)
            auth_path = stage / "LEARNER_AUTH.json"
            requires_recovery = auth_path.is_file()
            if fixture:
                # The durable fixture can never authorize a subprocess.
                child = seal_authorization({**child, "researcher_approved": False})
                immutable_json(auth_path, seal_authorization({**child, "fixture_only": True}))
            else:
                immutable_json(auth_path, child)
            backend = backend_factory(generation, stage, child, arms) if fixture else SubprocessLiveBackend(
                authorization_path=auth_path, run_root=stage, search_id=f"xai-gen{generation}",
            )
            if not fixture:
                child_digest = verify_campaign_grant(child, stage)
                child_ledger = gen1_launch_ledger(stage)
                if not child_ledger.find(attempt_key=str(stage)):
                    child_ledger.seal_open(authorization_sha256=child_digest, attempt_key=str(stage),
                                           interactions=child["interaction_limits"])
            driver = LiveThinDriver(authorization=child, backend=backend, root=stage, policy=POLICY)
            if requires_recovery:
                driver.prepare_recovery()
            outcome = driver.run_generation(search_id=f"xai-gen{generation}", arms=arms, generation_index=1)
            if not fixture and backend.pending_replay:
                raise H5Error("Paid worker receipts remain unmatched during scheduler replay")
            immutable_json(stage / "RESULT.json", outcome)
            resources = None
            if not fixture:
                resources = summarize_worker_journal(stage, child)
                write_json(stage / "ACTUAL_RESOURCES.json", resources)
                campaign_totals(root, generation)
            prefix = generation_prefix(generation, grant.get("environment_profile", H10))
            if evolving:
                feedback = append_development(generation, prefix, admitted, envelope, evolution, driver.traces, history,
                                              episodes=driver.development_episodes)
                immutable_json(stage / "EVOLUTION_MEMORY.json", feedback)
            else:
                feedback = development_feedback(
                    generation, admitted, proposals, outcome, driver.traces, provenance, resources,
                    candidate_prefix=prefix,
                )
                immutable_json(stage / "DEVELOPMENT_FEEDBACK.json", feedback)
            summaries.append(outcome["status"])
            if policy is not None:
                for event in driver.traces:
                    if event["event"] == "train_eval":
                        ags_evidence.append({
                            "source_role": "development", "generation": generation,
                            "candidate_id": event["candidate_id"], "age": event["target"],
                            "episode_count": len(event["development_rows"]), "clean_success": event["clean"],
                            "unsafe_episodes": event["unsafe"], "receipt": event["development_attempt_id"],
                        })
                candidates = [f"{prefix}_{slot}" for slot in admitted["sealed"]]
                decision = _stop_decision(stage, generation, grant, provider, policy, ags_evidence, candidates)
                if decision["state"] == "TERMINAL":
                    break
            if rule is not None and generation < grant["generations"]:
                if not _remaining_resources(generation, grant, provider)["can_dispatch"]:
                    bank_budget_exhausted = True
                    break
                if (root / "STOP").is_file():
                    raise H5Error("Campaign has been paused at an operator boundary")
                verify_grant(grant, root)
                donor_pin = publish(root, generation + 1, native_pin, rule, campaign_digest=digest,
                                    ages=outcome["ages"], fixture=fixture)
        result = {"status": "COMPLETE" if len(summaries) == grant["generations"] else "TERMINAL",
                  "generations": summaries, "fixture_only": fixture,
                  "reserved_provider_ticks": sum(r["metadata"]["reserved_ticks"] for r in provider.reservations()),
                  "provider_request_reservations": len(provider.reservations()),
                  "authorization_sha256": digest}
        if decision is not None:
            result.update(status="TERMINAL", stop_reason=decision["reason"],
                          stopping_decision_digest=decision["decision_digest"],
                          terminal_generation_verification_status=summaries[-1])
        if bank_budget_exhausted:
            result.update(status="TERMINAL", stop_reason="RESOURCE_EXHAUSTED")
        if rule is not None:
            result["experience_bank"] = {"version": donor_pin["experience_bank_version"],
                                         "digest": donor_pin["bank_version_digest"]}
        if not fixture:
            result["campaign_totals"] = campaign_totals(root, len(summaries) if summaries else 0)
        elif donor_pin is not None:
            result["donor_bootstrap"] = grant.get("donor_bootstrap")
            result["donor_digest"] = donor_pin.get("expected_digest")
        immutable_json(root / "COMPLETE.json", result)
        publish_heartbeat(root, result["status"])
        return result


def live_preflight(grant, root, transport):
    if type(transport) is not XaiTransport:
        raise H5Error("Real campaign requires the fixed xAI transport")
    if not transport.credential_available():
        raise H5Error("xAI credential unavailable")
    if grant.get("evolution_contract") and len(grant.get("provider_qualification_sha256", "")) != 64:
        raise H5Error("Evolution V2 provider qualification is missing from this live grant")
    # Reject before any launch or disk reservation if the provider full-input limit
    # cannot be enforced. Recheck each next-generation request at dispatch.
    profile = grant.get("environment_profile", H10)
    transport.input_upper_bound(request_body(1, None, environment_profile=profile))
    if campaign_runtime_binding() != grant["runtime_binding"]:
        raise H5Error("Live runtime/source/worker identity changed")
    if profile == H10:
        bind_existing_frozen_donor(path=str(Path(grant["evidence_root"]) / EXPECTED_DONOR_PATH), verify_filesystem=True)
    else:
        if grant.get("donor_bootstrap") == "EXTERNAL_FROZEN_MODE_A":
            donor = grant.get("h15_donor") or {}
            if donor.get("environment_contract") != environment_contract(profile):
                raise H5Error("H15 requires a compatible frozen donor before dispatch")
            bind_campaign_donor(donor, verify_filesystem=True)
        elif grant.get("donor_bootstrap") != "CAMPAIGN_OWNED_NATIVE_V1":
            raise H5Error("H15 preflight requires campaign-owned acquisition or a frozen donor pin")
        else:
            from cardx.integrated.campaign_donor import assert_donor_seeds_isolated
            assert_donor_seeds_isolated(grant["seed_registry"])
    available = memory_bytes()[0]
    target = next(path for path in (root, *root.parents) if path.exists())
    if available is None or available < 4 * GIB or shutil.disk_usage(target).free < 70 * GIB:
        raise H5Error("Live host resource floor failed")
    if active_foreign_workers():
        raise H5Error("Another CARD-X training worker is active; dispatch refused")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grant", type=Path)
    parser.add_argument("--issue-grant", type=Path)
    parser.add_argument("--run-root", type=Path)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--environment", choices=(H10, H15), default=H10)
    parser.add_argument("--h15-donor-pin", type=Path)
    parser.add_argument("--evolution-v2", action="store_true")
    parser.add_argument("--adaptive-stopping-config", type=Path)
    parser.add_argument("--dynamic-bank-config", type=Path)
    parser.add_argument("--provider-qualification", type=Path)
    parser.add_argument("--detach", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.issue_grant:
        if args.grant or not args.run_root or not args.evidence_root:
            raise H5Error("Grant issuance requires --run-root and --evidence-root")
        now = int(time())
        runtime_binding = campaign_runtime_binding()
        if args.evolution_v2:
            if not args.provider_qualification:
                raise H5Error("Evolution V2 launch requires a successful provider qualification")
            evidence = load_json_strict(args.provider_qualification)
            if not provider_cleared(evidence, runtime_binding):
                raise H5Error("Provider qualification has not cleared this H15 Evolution V2 runtime and prompt")
        elif args.provider_qualification:
            raise H5Error("Provider qualification path requires Evolution V2 mode")
        donor = load_json_strict(args.h15_donor_pin) if args.h15_donor_pin else None
        if args.environment == H15 and donor is not None:
            if donor.get("environment_contract") != environment_contract(H15):
                raise H5Error("External H15 donor pin does not match the H15 environment")
            bind_campaign_donor(donor, verify_filesystem=True)
        grant = seal_live_grant(
            run_root=args.run_root, evidence_root=args.evidence_root,
            runtime_binding=runtime_binding, seed_registry=seed_registry(args.environment),
            issued_epoch_seconds=now, expires_epoch_seconds=now + 21 * 3600,
            environment_profile=args.environment, h15_donor=donor,
            evolution_contract=EVOLUTION_VERSION if args.evolution_v2 else None,
            adaptive_stopping=load_json_strict(args.adaptive_stopping_config) if args.adaptive_stopping_config else None,
            dynamic_bank=load_json_strict(args.dynamic_bank_config) if args.dynamic_bank_config else None,
        )
        if args.provider_qualification:
            grant = seal_authorization({**grant, "provider_qualification_sha256": file_sha256(args.provider_qualification)})
        args.issue_grant.parent.mkdir(parents=True, exist_ok=True)
        if args.issue_grant.exists():
            raise H5Error("Refusing to overwrite an existing campaign grant")
        write_json(args.issue_grant, grant)
        print(json.dumps({"grant": str(args.issue_grant), "authorization_sha256": grant["authorization_sha256"]}))
        return
    if not args.grant:
        raise H5Error("A sealed grant is required")
    if (args.environment != H10 or args.h15_donor_pin or args.evolution_v2 or args.provider_qualification
            or args.adaptive_stopping_config or args.dynamic_bank_config):
        raise H5Error("Execution takes its environment and donor only from the sealed grant")
    grant_path = args.grant.resolve()
    grant = load_json_strict(grant_path)
    root = Path(grant["run_root"])
    if grant.get("fixture_only") is True:
        raise H5Error("Offline fixture cannot launch live workers")
    verify_grant(grant, root)
    transport = XaiTransport(Path(grant["evidence_root"]))
    live_preflight(grant, root, transport)
    if args.detach:
        from scripts.detached_launch import launch_breakaway

        command = [sys.executable, "-B", "-m", "cardx.integrated.xai_campaign", "--grant", str(grant_path)]
        if args.resume:
            command.append("--resume")
        result = launch_breakaway(command, cwd=Path(__file__).resolve().parents[3], log_path=root / "controller.log")
        if not result["ok"]:
            raise H5Error("Qualified Windows breakaway launcher failed")
        write_json(root / "launcher.json", {**result, "command": command, "grant_sha256": file_sha256(grant_path)})
    else:
        try:
            print(json.dumps(run_campaign(root, grant, transport, resume=args.resume)))
        except Exception as exc:
            publish_heartbeat(root, "HALTED", failure_type=type(exc).__name__)
            raise


if __name__ == "__main__":
    main()
