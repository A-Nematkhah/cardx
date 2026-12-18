"""Phase A scheduling over the qualified integrated workers. Run from repository root."""
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import time

from cardx.auth_seal import seal_authorization
from cardx.config import Config
from cardx.files import file_sha256
from cardx.h2.contracts import HARM_STOP_UNSAFE
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h4.composer import archived_modular_specs
from cardx.h4.integration import seal_modular_artifact
from cardx.integrated.h5_evaluation import validate_review_schedule
from cardx.integrated.live_driver import (
    campaign_runtime_binding, gen1_launch_ledger, require_gen1_worker_launch,
    verify_campaign_grant, verify_campaign_runtime,
)
from cardx.integrated.live_smoke import SubprocessLiveBackend, build_sealed_authorization, no_goal_parent
from cardx.resources import memory_bytes
from cardx.scenarios import CASE_SIZES, Reservation, check_isolation
from cardx.transitions import iter_shards, read_json, write_json, writer_lock
from scripts._integrated_live_eval_worker import require_reserved_panel, resolve_eval_scenario
from scripts.detached_launch import launch_breakaway, process_alive

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUN = REPO / "runs" / "h5_scientific_phase_a"
GRANT = HERE / "PHASE_A_GRANT.json"
BASE = "c66b03f851cc326b651f011cf5e842838e1013d1"
AUTHORITY = "User Phase A authorization, attachment 10deb6f8-7343-4ad9-8137-0a07580d9f26"
BLOCKS = {"gen1_slot_0": (4100001, 4100002, 4200001, 7100001, 7100101),
          "gen1_slot_1": (5100001, 5100002, 5200001, 7200001, 7200101)}
LIMITS = {"train_probe": 200000, "development": 16000, "reconstruction": 1000}
STOP = "WAIT_AT_H5_MANUAL_REFINEMENT_AND_PHASE_B_AUTHORIZATION"


def prepare():
    if GRANT.exists() or RUN.exists():
        raise RuntimeError("Phase A has an existing grant or run")
    subprocess.run(["git", "diff", "--quiet", BASE, "--", "src", "scripts", "tests", "configs", "vendor"],
                   cwd=REPO, check=True)
    review = REPO / "handover" / "CARDX_H5_FINAL_ENGINEERING_QUALIFICATION"
    protocols = [HERE / "FROZEN_PROTOCOL.md", review / "H5_SCIENTIFIC_PILOT_PROTOCOL.md",
                 review / "execution" / "PILOT_EXECUTION_PROPOSAL.md", REPO / "src/cardx/h5/contracts.py"]
    parents = {"slot_0": no_goal_parent(), "slot_1": archived_modular_specs()["A"]}
    artifacts = {}
    for slot, spec in parents.items():
        path = HERE / "parents" / f"{slot}.reward.json"
        identity = seal_modular_artifact(spec, path, overwrite=False)
        artifacts[slot] = {"identity": identity, "path": str(path), "spec_digest": spec.content_digest()}
    a = build_sealed_authorization(run_root=RUN, sealed=artifacts, generation_slots={"gen1": artifacts})
    a.pop("authorization_sha256")
    partitions = {"train": [], "development": [], "validation": []}
    for cid, (network, learner, env, development, endpoint) in BLOCKS.items():
        # Set the constructor seed and scenario declaration together.
        cfg = Config(network, 300000, 50000, 500, 1, development, 20, 0, "legacy")
        entry = a["candidate_configs"][cid]
        entry.update(config=asdict(cfg), horizon=300000, fingerprint_steps=[50000, 100000], recovery_every=50000)
        entry["scenario"].update(network_seed=network, learner_seed=learner, train_env_seed=env,
                                 validation_seed=development, development_panel_id=f"{cid}-phase-a-development",
                                 verification_seed=endpoint, verification_panel_id=f"{cid}-reserved-endpoint")
        partitions["train"].append(Reservation("train", env, 0, 300001, CASE_SIZES["train"]))
        partitions["development"].append(Reservation("val", development, 0, 20, CASE_SIZES["val"]))
        partitions["validation"].append(Reservation("val", endpoint, 0, 100, CASE_SIZES["val"]))
    partitions["train"].extend(Reservation("train", seed, 0, 200001, CASE_SIZES["train"])
                               for seed in (4700001, 5700001))
    intervals = check_isolation(partitions)
    spans = intervals["train"]
    if any(left[1] >= right[0] for left, right in zip(spans, spans[1:])):
        raise RuntimeError("Independent train reservations overlap")
    frozen_donor = a["donor"]
    donor = bind_existing_frozen_donor(path=frozen_donor["path"], expected_digest=frozen_donor["expected_digest"],
                                     verify_filesystem=True)
    donor_seeds = set()
    for _, batch in iter_shards(REPO / frozen_donor["path"]):
        donor_seeds.update(map(int, batch["effective_seed"]))
    if any(lo <= seed <= hi for seed in donor_seeds for group in intervals.values() for lo, hi in group):
        raise RuntimeError("Frozen donor overlaps the prospective scenario reservation")
    for cid, entry in a["candidate_configs"].items():
        require_reserved_panel(a, entry, resolve_eval_scenario(a, entry, kind="development"), 20)
    a.update(status="AUTHORIZED_H5_SCIENTIFIC_PHASE_A", execution_mode="LIVE_SCIENTIFIC_PILOT",
             authorization_id="h5-scientific-phase-a", experiment_id="h5-scientific-phase-a",
             policy="H5_PHASE_A_FIXED_PARENTS", generations_authorized=1, slots_per_generation=2,
             researcher_approved=True, authority=AUTHORITY, source_commit=BASE,
             interaction_limits=LIMITS, committed_training_ceiling=200000, attempted_gradient_update_ceiling=200000,
             development_episode_ceiling=80, verification_episode_ceiling=1, independent_verification_authorized=False,
             wall_ceiling_seconds=21600, cpu_ceiling_seconds=21600, elapsed_ceiling_seconds=21600,
             max_additional_disk_bytes=20 << 30, h5_ingest_development=True,
             protocol_sha256={p.relative_to(REPO).as_posix(): file_sha256(p) for p in protocols},
             controller_sha256=file_sha256(Path(__file__)), runtime_binding=campaign_runtime_binding())
    ram = memory_bytes()[0]
    disk = shutil.disk_usage(REPO).free
    if ram is None or ram < a["min_available_ram_bytes"] or disk < a["min_free_disk_bytes"] + a["max_additional_disk_bytes"]:
        raise RuntimeError("Insufficient RAM or disk headroom")
    issue = time()
    a.update(issued_epoch_seconds=issue, expires_epoch_seconds=issue + 21600,
             h5_development_reviews={cid: {"review_boundary_id": f"phase_a_{cid}", "looks": [
                 {"train_age": 50000, "cutoff_epoch_seconds": issue + 21599},
                 {"train_age": 100000, "cutoff_epoch_seconds": issue + 21600},
             ]} for cid in BLOCKS})
    a = seal_authorization(a)
    validate_review_schedule(a)
    verify_campaign_grant(a, RUN)
    write_json(HERE / "SEED_PREFLIGHT.json", {
        "blocks": {cid: {"network": seeds[0], "learner": seeds[1], "replay_sampler": seeds[1], "train_environment": seeds[2],
                         "development": seeds[3], "endpoint_reserved": seeds[4]} for cid, seeds in BLOCKS.items()},
        "effective_reserved_intervals": intervals, "donor_digest": donor.donor_digest,
        "donor_effective_seed_range": [min(donor_seeds), max(donor_seeds)], "donor_overlap": False,
        "source_trace": "learner.make_sac seed=config.seed; live_train sets learner RNG, environment scenario RNG and separate replay RandomState",
        "runtime_binding": a["runtime_binding"], "ram_available": ram, "disk_available": disk,
    })
    RUN.mkdir(parents=True)
    write_json(GRANT, a)
    return a


def execute(resume=False):
    a = read_json(GRANT)
    digest = verify_campaign_grant(a, RUN)
    if a["policy"] != "H5_PHASE_A_FIXED_PARENTS" or a["interaction_limits"] != LIMITS:
        raise RuntimeError("Scope mismatch")
    if file_sha256(Path(__file__)) != a["controller_sha256"] or any(
        file_sha256(REPO / name) != want for name, want in a["protocol_sha256"].items()
    ):
        raise RuntimeError("Frozen protocol or controller changed")
    verify_campaign_runtime(a)
    backend = SubprocessLiveBackend(authorization_path=GRANT, run_root=RUN, search_id=a["experiment_id"])
    owner = RUN / ".controller"
    owner.mkdir(exist_ok=True)
    with writer_lock(owner):
        if (RUN / "COMPLETE.json").exists():
            raise RuntimeError("Phase A already closed")
        if resume:
            require_gen1_worker_launch(a, RUN)
            backend.prepare_recovery()
        else:
            gen1_launch_ledger(RUN).seal_open(authorization_sha256=digest, attempt_key=str(RUN.resolve()),
                                             interactions=LIMITS, metadata={"policy": a["policy"]})
        blocks = {}
        for cid in BLOCKS:
            looks = []
            for age in (50000, 100000):
                train_id, eval_id = (f"phase-a-{kind}-{cid}-{age}" for kind in ("train", "eval"))
                train = backend.recovery_receipt(train_id, {"candidate_id": cid, "step": age}) if resume else None
                if train is None:
                    train = backend.train_until(candidate_id=cid, target=age, attempt_id=train_id,
                                                train_budget=50000, recon_budget=200 if age == 100000 else 0,
                                                resume=age == 100000)
                expected_seed = a["candidate_configs"][cid]["scenario"]
                actual_seed = read_json(RUN / "candidates" / cid / "init_fingerprint.json")
                if any(actual_seed[k] != expected_seed[k] for k in ("network_seed", "learner_seed", "train_env_seed")):
                    raise RuntimeError("Worker initialization fingerprint disagrees with frozen seeds")
                expected = {"candidate_id": cid, "train_age": age, "episodes": 20, "kind": "development",
                            "checkpoint_digest": train["checkpoint_digest"]}
                ev = backend.recovery_receipt(eval_id, expected) if resume else None
                if ev is None:
                    ev = backend.evaluate_development(candidate_id=cid, train_age=age, episodes=20, attempt_id=eval_id,
                                                      checkpoint_digest=train["checkpoint_digest"], development_budget=4000)
                looks.append({"train_receipt": train_id, "evaluation_receipt": eval_id, "age": age,
                              "clean": ev["clean"], "unsafe": ev["unsafe"], "checkpoint_digest": ev["checkpoint_digest"]})
                write_json(RUN / "progress.json", {**blocks, cid: {"looks": looks}})
                if ev["unsafe"] >= HARM_STOP_UNSAFE:
                    break
            decision = RUN / "evidence" / "validated_reviews" / f"phase_a_{cid}" / "decision.json"
            held = looks[-1]["unsafe"] >= HARM_STOP_UNSAFE
            if len(looks) == 2 and not decision.is_file():
                raise RuntimeError("Paired evaluation settled without canonical H5 decision")
            blocks[cid] = {"looks": looks, "status": "HARM_REVIEW" if held else "PREFIX_COMPLETE",
                           "h5_decision": read_json(decision) if decision.is_file() else None}
            write_json(RUN / "progress.json", blocks)
        journal = backend.accounting_snapshot(a)
        if backend.pending_replay or journal["unresolved_dispatch"] or journal["failed_attempts"] or journal["unknown_reserved"]:
            raise RuntimeError("Unresolved worker operations at Phase A boundary")
        write_json(RUN / "COMPLETE.json", {"boundary": STOP, "blocks": blocks, "accounting": journal})


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "prepare":
        prepare()
    elif command in ("start", "resume-detached"):
        a = read_json(GRANT)
        verify_campaign_grant(a, RUN)
        previous = RUN / "launcher.json"
        if previous.exists() and (command == "start" or process_alive(read_json(previous).get("pid"))):
            raise SystemExit("Previous controller launch is active or already recorded")
        result = launch_breakaway([sys.executable, "-B", str(Path(__file__).resolve()),
                                   "execute" if command == "start" else "resume"],
                                  cwd=REPO, log_path=RUN / "controller.log",
                                  env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (REPO / "src", REPO))),
                                       "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
        write_json(previous, result)
        print(json.dumps(result))
        raise SystemExit(0 if result["ok"] else 1)
    elif command in ("execute", "resume"):
        try:
            execute(resume=command == "resume")
        except BaseException as exc:
            write_json(RUN / "BLOCKER.json", {"error": str(exc), "type": type(exc).__name__})
            raise
