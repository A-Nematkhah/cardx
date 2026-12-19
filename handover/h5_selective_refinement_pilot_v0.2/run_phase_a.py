"""Freeze, launch and settle the three prospective H5 v0.2 parent blocks."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import time

import numpy as np

from cardx.auth_seal import seal_authorization
from cardx.config import Config
from cardx.event_reward import events_from_archive_row, fixed_task_reward
from cardx.experience.relabel import RelabelCache, h4_modular_reward_spec
from cardx.files import file_sha256
from cardx.h2.live_train import load_frozen_donor_bank_only
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h4.composer import compose_modular_reward
from cardx.h4.contracts import parse_modular_spec
from cardx.h4.generation import admit_three_slot_generation
from cardx.h4.integration import seal_modular_artifact, verify_sealed_modular_artifact
from cardx.h5.contracts import GOAL_COMPONENTS
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.integrated.h5_evaluation import read_development_evaluation, validate_review_schedule
from cardx.integrated.live_driver import campaign_runtime_binding, verify_campaign_grant
from cardx.integrated.live_smoke import build_sealed_authorization
from cardx.resources import memory_bytes
from cardx.scenarios import CASE_SIZES, Reservation, canonical_digest, check_isolation
from cardx.transitions import iter_shards, read_json, write_json, writer_lock
from scripts._integrated_live_eval_worker import require_reserved_panel, resolve_eval_scenario
from scripts.detached_launch import launch_breakaway

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STUDY = "h5_selective_refinement_pilot_v0.2"
RUN = REPO / "runs" / STUDY
BASE = "c66b03f851cc326b651f011cf5e842838e1013d1"
LIMITS = {"train_probe": 100000, "development": 8000, "reconstruction": 200}
STOP = "WAIT_AT_H5_V02_PROSPECTIVE_PILOT_REVIEW"
OLD = REPO / "handover/CARDX_H5_SCIENTIFIC_PILOT_PHASE_A"
sys.path.insert(0, str(OLD))
import phase_a as qualified_controller


def deduplicate(specs):
    """Check canonical digests against existing H4 artifacts, including test fixtures."""
    wanted = {specs[slot].content_digest() for slot in ("slot_1", "slot_2")}
    seen = set()

    def visit(value, source):
        if isinstance(value, dict):
            if value.get("schema_version") == "h4_modular_v1" and "components" in value:
                try:
                    spec = parse_modular_spec({k: value[k] for k in ("schema_version", "components")})
                except ValueError:
                    return
                digest = spec.content_digest()
                seen.add(digest)
                if digest in wanted:
                    raise RuntimeError(f"Duplicate researcher proposal {digest} in {source}")
            for child in value.values():
                visit(child, source)
        elif isinstance(value, list):
            for child in value:
                visit(child, source)

    result = subprocess.run(["rg", "-l", '"h4_modular_v1"', "configs", "handover", "runs", ".t",
                             "-g", "*.json", "-g", "!**/*held*out*/**", "-g", "!**/*final_panel*/**",
                             "-g", "!**/*checkpoint*.json", "-g", "!**/run.json"],
                            cwd=REPO, capture_output=True, text=True, check=True)
    for name in result.stdout.splitlines():
        path = REPO / name
        if HERE in path.parents:
            continue
        try:
            data = read_json(path)
        except (OSError, ValueError):
            continue
        visit(data, name)
    return len(seen)


def prepare():
    if RUN.exists() or (HERE / "PREFLIGHT.json").exists():
        raise RuntimeError("Existing study preflight or execution root")
    subprocess.run(["git", "diff", "--quiet", BASE, "--", "src", "scripts", "configs", "vendor"],
                   cwd=REPO, check=True)
    v01 = read_json(HERE / "RESOURCE_LEDGER.json")
    assert v01["execution_grants_sealed"] == 0 and not any(v01["charged"].values())
    manual = read_json(HERE / "MANUAL_REWARD_INPUT.json")
    envelope = {"slot_0": read_json(HERE / "PROSPECTIVE_PARENT_CANDIDATE.json")["reward_spec"],
                "slot_1": manual["parent_A"], "slot_2": manual["parent_B"]}
    admission = admit_three_slot_generation(envelope).to_dict()
    if admission["status"] != "complete":
        raise RuntimeError(json.dumps(admission))
    specs = {slot: parse_modular_spec(raw) for slot, raw in envelope.items()}
    if any({t.component for t in spec.components} & GOAL_COMPONENTS for spec in specs.values()):
        raise RuntimeError("Parent contains an excluded goal component")
    inventory_count = deduplicate(specs)
    runtime = campaign_runtime_binding()
    check_files = [HERE / "FROZEN_PHASE_A.md", HERE / "MANUAL_REWARD_INPUT.json", Path(__file__),
                   REPO / "src/cardx/h5/contracts.py",
                   REPO / "handover/CARDX_H5_FINAL_ENGINEERING_QUALIFICATION/H5_SCIENTIFIC_PILOT_PROTOCOL.md"]
    cross_grant = REPO / "src/cardx/h5/cross_grant.py"
    if cross_grant.is_file():
        check_files.append(cross_grant)
    protocol = {p.relative_to(REPO).as_posix(): file_sha256(p) for p in check_files}
    cfgs, prepared, numerical = {}, {}, {}
    partitions = {"train": [], "development": [], "validation": []}
    for i, (slot, spec) in enumerate(specs.items()):
        cid = f"gen1_{slot}"
        network, learner, env = 11_000_001 + i * 1_000_000, 11_000_002 + i * 1_000_000, 11_100_001 + i * 1_000_000
        development, endpoint = 15_100_001 + i * 100_000, 15_100_101 + i * 100_000
        path = HERE / "parents" / f"{slot}.reward.json"
        if path.exists():
            _, sealed = verify_sealed_modular_artifact(path, expected_spec_sha256=spec.content_digest())
            identity = sealed["identity"]
        else:
            identity = seal_modular_artifact(spec, path, overwrite=False)
            verify_sealed_modular_artifact(path, expected_identity=identity)
        artifact = {"identity": identity, "path": str(path), "spec_digest": spec.content_digest()}
        cfg = Config(network, 300000, 50000, 500, 1, development, 20, 0, "legacy")
        root = RUN / cid
        auth = build_sealed_authorization(run_root=root, sealed={slot: artifact}, generation_slots={"gen1": {slot: artifact}})
        auth.pop("authorization_sha256")
        entry = auth["candidate_configs"][cid]
        entry.update(config=asdict(cfg), horizon=300000, fingerprint_steps=[50000, 100000], recovery_every=50000)
        entry["scenario"].update(network_seed=network, learner_seed=learner, train_env_seed=env,
                                 validation_seed=development, development_panel_id=f"{cid}-v02-development",
                                 verification_seed=endpoint, verification_panel_id=f"{cid}-v02-endpoint-reserved")
        require_reserved_panel(auth, entry, resolve_eval_scenario(auth, entry, kind="development"), 20)
        partitions["train"].append(Reservation("train", env, 0, 300001, CASE_SIZES["train"]))
        partitions["development"].append(Reservation("val", development, 0, 20, CASE_SIZES["val"]))
        partitions["validation"].append(Reservation("val", endpoint, 0, 100, CASE_SIZES["val"]))
        cfgs[cid] = {"network": network, "learner": learner, "sampler": learner, "train": env,
                     "development": development, "endpoint": endpoint, "future_child_train": env + 500000}
        partitions["train"].append(Reservation("train", env + 500000, 0, 200001, CASE_SIZES["train"]))
        prepared[cid] = auth
    intervals = check_isolation(partitions)
    if any(a[1] >= b[0] for a, b in zip(intervals["train"], intervals["train"][1:])):
        raise RuntimeError("Independent training reservations overlap")
    donor_cfg = auth["donor"]
    donor = bind_existing_frozen_donor(path=donor_cfg["path"], expected_digest=donor_cfg["expected_digest"],
                                     verify_filesystem=True)
    bank = load_frozen_donor_bank_only(REPO)
    seeds = set(int(seed) for _, batch in iter_shards(REPO / donor_cfg["path"]) for seed in batch["effective_seed"])
    if any(lo <= seed <= hi for group in intervals.values() for lo, hi in group for seed in seeds):
        raise RuntimeError("Prospective seeds overlap donor")
    indices = np.unique(np.linspace(0, len(bank) - 1, 96, dtype=int))
    for slot, spec in specs.items():
        cache = RelabelCache(h4_modular_reward_spec(spec.canonical_bytes().decode(), reward_id=f"v02-{slot}"))
        observed = cache.label_batch(bank, indices)
        expected = []
        protected = 0
        for i in indices:
            events = events_from_archive_row(**bank.canonical_events(int(i)))
            value, _, telemetry = compose_modular_reward(bank.pre_obs[i], bank.actions[i], bank.next_obs[i],
                                                         events, spec=spec, telemetry=True)
            if telemetry["protected"]:
                assert telemetry["suppressed_terms"] == len(spec.components)
                protected += 1
            expected.append(value)
        if not np.isfinite(observed).all() or not np.array_equal(observed, np.asarray(expected, dtype=np.float32)):
            raise RuntimeError(f"Numerical relabeling parity failed in {slot}")
        for collision in (False, True):
            events = events_from_archive_row(success=True, native_collision=collision, geometric_overlap=False,
                                             timeout=False, terminated=True, truncated=False, minimum_clearance=0.1)
            value, _, telemetry = compose_modular_reward(bank.pre_obs[0], bank.actions[0], bank.next_obs[0],
                                                         events, spec=spec, telemetry=True)
            assert value == fixed_task_reward(events)[0] and telemetry["suppressed_terms"] == len(spec.components)
        numerical[slot] = {"sampled_donor_transitions": len(indices), "protected_events": protected,
                           "explicit_protected_event_cases": 2, "parity": True}
    ram = memory_bytes()[0]
    disk = shutil.disk_usage(REPO).free
    if ram is None or ram < 5 << 30 or disk < 70 << 30:
        raise RuntimeError("Insufficient headroom for the prospective study")
    (HERE / "grants").mkdir(exist_ok=True)
    issue = time()
    for cid, auth in prepared.items():
        auth.update(status="AUTHORIZED_H5_V02_PHASE_A", execution_mode="LIVE_SCIENTIFIC_PILOT",
                    authorization_id=f"{STUDY}-{cid}", experiment_id=STUDY, policy="H5_PHASE_A_FIXED_PARENTS",
                    generations_authorized=1, slots_per_generation=1, researcher_approved=True,
                    authority="Researcher Phase A authorization in the parent-pool completion request",
                    source_commit=BASE, interaction_limits=LIMITS, committed_training_ceiling=100000,
                    attempted_gradient_update_ceiling=100000, development_episode_ceiling=40,
                    verification_episode_ceiling=1, independent_verification_authorized=False,
                    wall_ceiling_seconds=28800, cpu_ceiling_seconds=28800, elapsed_ceiling_seconds=28800,
                    max_additional_disk_bytes=6 << 30, h5_ingest_development=True,
                    protocol_sha256=protocol, controller_sha256=file_sha256(OLD / "phase_a.py"),
                    runtime_binding=runtime, issued_epoch_seconds=issue, expires_epoch_seconds=issue + 28800,
                    h5_development_reviews={cid: {"review_boundary_id": f"phase_a_{cid}", "looks": [
                        {"train_age": 50000, "cutoff_epoch_seconds": issue + 28799},
                        {"train_age": 100000, "cutoff_epoch_seconds": issue + 28800}]}})
        auth = seal_authorization(auth)
        validate_review_schedule(auth)
        verify_campaign_grant(auth, Path(auth["run_root"]))
        write_json(HERE / "grants" / f"{cid}.json", auth)
    write_json(HERE / "PREFLIGHT.json", {"admission": admission, "existing_unique_specs_checked": inventory_count,
                "numerical_relabeling": numerical, "effective_seeds": cfgs, "intervals": intervals,
                "donor_digest": donor.donor_digest, "historical_attempt_charged": 0, "runtime": runtime,
                "available_ram": ram, "free_disk": disk, "earliest_grant_issue_epoch": issue,
                "study_expires_epoch": issue + 28800, "simulator_interactions": 0})
    RUN.mkdir(parents=True, exist_ok=False)


def run():
    preflight = read_json(HERE / "PREFLIGHT.json")
    blocks = {}
    for cid, seeds in preflight["effective_seeds"].items():
        grant = HERE / "grants" / f"{cid}.json"
        auth = read_json(grant)
        root = Path(auth["run_root"])
        root.mkdir(exist_ok=False)
        qualified_controller.RUN, qualified_controller.GRANT = root, grant
        qualified_controller.BLOCKS = {cid: seeds}
        qualified_controller.LIMITS, qualified_controller.STOP = LIMITS, STOP
        failure = None
        try:
            available = memory_bytes()[0]
            if available is None or available < 5 << 30:
                raise RuntimeError("Block pre-dispatch RAM headroom below 5 GiB")
            qualified_controller.execute()
        except Exception as exc:
            failure = f"{type(exc).__name__}: {exc}"
            write_json(root / "BLOCKER.json", {"error": failure})
        complete = root / "COMPLETE.json"
        accounting = summarize_worker_journal(root, auth)
        decision = root / "evidence" / "validated_reviews" / f"phase_a_{cid}" / "decision.json"
        block = read_json(complete)["blocks"][cid] if complete.exists() else (
            read_json(root / "progress.json").get(cid, {}) if (root / "progress.json").exists() else {})
        artifacts = []
        for look in block.get("looks", ()):
            receipt = read_development_evaluation(root, auth, look["evaluation_receipt"])
            artifacts.append({"checkpoint_digest": receipt["checkpoint_digest"],
                              "worker_evaluation_sha256": receipt["evaluation_receipt_sha256"],
                              "receipt_path": str(root / "receipts" / (look["evaluation_receipt"] + ".json"))})
        blocks[cid] = {"result": block, "error": failure, "accounting": accounting, "artifacts": artifacts,
                       "decision": read_json(decision) if decision.exists() else None,
                       "scientific_experiment": STUDY, "lineage": cid, "grant_sha256": auth["authorization_sha256"],
                       "physical_attempts": accounting["settled_dispatch_order"] + accounting["unresolved_dispatch"]}
        write_json(RUN / "progress.json", blocks)
    closeout(blocks)


def closeout(blocks):
    codes = [x["decision"]["code"] for x in blocks.values() if x["decision"]]
    triggered = [cid for cid, row in blocks.items() if row["decision"] and row["decision"]["selective_add_permitted"]]
    accounting = {}
    for category in ("physical_lower", "physical_upper", "charged", "committed"):
        accounting[category] = {key: sum(row["accounting"][category][key] for row in blocks.values()) for key in LIMITS}
    charged_with_open = dict(accounting["charged"])
    for row in blocks.values():
        for reserve in row["accounting"]["unknown_reserved"].values():
            for key, value in reserve.items():
                charged_with_open[key] += value
    write_json(HERE / "PHASE_A_RESOURCE_ACCOUNTING.json", {**accounting, "charged_including_unresolved": charged_with_open,
               "provider_calls": 0, "api_cost": 0, "new_donor_training": 0, "retries": 0})
    status = "TRIGGERED" if triggered else "POSITIVE_REFINEMENT_NOT_EXERCISED"
    if not triggered and any(row["error"] for row in blocks.values()):
        status += "_INCOMPLETE"
    report = {"boundary": STOP, "study": STUDY, "blocks": blocks, "positive_trigger_blocks": triggered,
              "no_edits": sum(c.startswith("NO_EDIT") for c in codes),
              "deferrals": sum(c.startswith(("CONTINUE", "DEFER")) for c in codes),
              "paired_holds": sum(c.startswith("HOLD") for c in codes),
              "single_look_safety_holds": sum(x["result"].get("status") == "HARM_REVIEW" and not x["decision"]
                                              for x in blocks.values()),
              "failed_blocks": [cid for cid, row in blocks.items() if row["error"]],
              "mechanism": status, "scientific_effectiveness": "NOT_VERIFIED",
              "phase_b_authorized": False, "source_commit": BASE}
    if triggered:
        prepare_phase_b(blocks, triggered)
    write_json(HERE / "PHASE_A_RESULT.json", report)
    write_json(RUN / "COMPLETE.json", report)


def prepare_phase_b(blocks, triggered):
    graph = {}
    for cid, row in blocks.items():
        decision = row["decision"]
        admissible = decision and row["result"].get("status") == "PREFIX_COMPLETE" and not decision["code"].startswith("HOLD")
        if not admissible:
            graph[cid] = {"all_arms": "HOLD"}
            continue
        auth = read_json(HERE / "grants" / f"{cid}.json")
        root = Path(auth["run_root"])
        binding = auth["modular_by_candidate"][cid]
        packet = {"parent": read_json(Path(binding["artifact"])), "executable_identity": binding["identity"],
                  "looks": [read_development_evaluation(root, auth, look["evaluation_receipt"])
                            for look in row["result"]["looks"]], "decision": decision,
                  "allowed_patch": {"operation": "ADD", "component": "progress_clip@1", "params": {"clip_m": 0.25},
                                    "weight": 2.0, "replace_with": None}}
        digest = canonical_digest(packet)
        write_json(HERE / f"MANUAL_PACKET_{cid}.json", {**packet, "evidence_sha256": digest})
        (HERE / f"MANUAL_PROMPT_{cid}.md").write_text(
            "Review the attached H5 evidence packet. Preserve fixed_task_v0 and protected event and terminal semantics. "
            "Return JSON with evidence_sha256, parent_executable_sha256, and patch. Return the exact allowed_patch or null. "
            "Echo the packet digest and parent executable digest. Provide no second edit.\n", encoding="utf-8")
        graph[cid] = {"NEVER_REFINE": "parent_100k_to_300k", "ALWAYS_REFINE": "valid_child_0_to_200k_or_parent_fallback",
                      "SELECTIVE_REFINE": "same_child_or_parent_fallback" if cid in triggered else "parent_100k_to_300k"}
    eligible = sum("NEVER_REFINE" in row for row in graph.values())
    write_json(HERE / "PHASE_B_PROPOSAL.json", {"authorized": False, "graph": graph,
               "logical_suffix_training": eligible * 600000, "endpoint_evaluation_reservation": eligible * 60000,
               "max_reconstruction": eligible * 600, "reuse_requires_verified_equivalence": True,
               "physical_training_if_equivalent_and_proposals_valid": eligible * 400000,
               "physical_evaluation_if_equivalent_and_proposals_valid": eligible * 40000})


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "prepare":
        prepare()
    elif command == "start":
        with (RUN / "ONE_USE_LAUNCH").open("x", encoding="utf-8") as lock:
            lock.write(STUDY)
        result = launch_breakaway([sys.executable, "-B", str(Path(__file__).resolve()), "execute"],
                                  cwd=REPO, log_path=RUN / "controller.log",
                                  env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (REPO / "src", REPO))),
                                       "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
        write_json(RUN / "launcher.json", result)
        print(json.dumps(result))
        raise SystemExit(0 if result["ok"] else 1)
    elif command == "execute":
        owner = RUN / ".controller"
        owner.mkdir(exist_ok=True)
        with writer_lock(owner):
            try:
                run()
            except BaseException as exc:
                write_json(RUN / "BLOCKER.json", {"error": f"{type(exc).__name__}: {exc}"})
                raise
