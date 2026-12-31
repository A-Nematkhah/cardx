"""Physical paired SAC and search. Only the outer controller owns reservations."""

from pathlib import Path

import numpy as np

from cardx.checkpoint import load_frozen_model, verified_checkpoint
from cardx.evaluation import evaluate
from cardx.experience.paired import PairedReplay
from cardx.files import atomic_output, file_sha256
from cardx.h2.contracts import HARM_STOP_UNSAFE
from cardx.h2.population import _warmup
from cardx.h4.contracts import parse_modular_spec
from cardx.integrated import population_pipeline as paired
from cardx.integrated import search_pipeline as search
from cardx.integrated.architecture_a import (
    PREFIX,
    SLOTS,
    decide,
    grant,
    require_headroom,
)
from cardx.integrated.architecture_a_physical import _stage, stage_setup
from cardx.integrated.architecture_a_worker import ROW_BYTES
from cardx.integrated.baseline_physical import PhysicalWorker
from cardx.resources import BUCKETS
from cardx.scenarios import canonical_digest
from cardx.transitions import read_json


def physical_config(config):
    """Materialize the physical clock and worst-case reservations without launching."""
    if "fixture_backend" in config:
        raise ValueError("Synthetic backend cannot enter physical execution")
    manifest = dict(config, mode="physical")
    if manifest["version"] == paired.VERSION:
        manifest.update(ages=[50000, 100000], warmup=PREFIX, with_development=True)
        ops = paired.population_operations(manifest)
        limits = {k: sum(op["maxima"][k] for op in ops.values()) for k in BUCKETS}
        updates = sum(op.get("updates", 0) for op in ops.values())
    elif manifest["version"] == search.VERSION:
        cfg, batches = search.inputs(manifest)
        budget = grant(cfg)
        require_headroom(budget)
        n = len(batches)
        charges = budget["charges"]
        limits = dict(
            train_probe=PREFIX + n * sum(x["own"] for x in charges),
            development=n * sum(x["evaluation"] for x in charges) + cfg["verification"] * 200,
            reconstruction=n * sum(x["reconstruction"] for x in charges),
        )
        updates = n * budget["maximum"]["updates"]
    else:
        raise ValueError("Unknown population workflow")
    return dict(manifest, limits=limits, updates=updates)


def validated_operations(manifest):
    if canonical_digest(physical_config(manifest)) != canonical_digest(manifest):
        raise ValueError("Physical population schedule or budget mismatch")
    if manifest["version"] == paired.VERSION:
        return paired.population_operations(manifest)
    return search.inputs(manifest)


def population_projection(manifest, operations):
    if manifest["version"] == paired.VERSION:
        plans = [v["plan"] for v in operations.values() if "arm" in v]
        peak = max(p["replay_allocation"] for p in plans)
        disk = sum(p["payloads"][-1] for p in plans)
        members = len(plans) * len(SLOTS)
    else:
        cfg, batches = operations
        n = len(batches)
        private = cfg["method"] == "Im"
        rows = (
            3 * (PREFIX + cfg["stages"][-1][0])
            if private
            else (manifest["limits"]["train_probe"] - PREFIX) // n + PREFIX
        )
        peak = rows * ROW_BYTES
        disk = peak * n * len(cfg["stages"])
        members = n * sum(count for _, count in cfg["stages"])
    return dict(
        replay_bytes=peak,
        projected_additional_ram_bytes=2 * peak + (512 << 20),
        projected_disk_bytes=disk + peak + PREFIX * ROW_BYTES + members * (32 << 20),
        interaction_limits=manifest["limits"],
        gradient_updates=manifest["updates"],
    )


def _prefix(path, approval):
    auth, specs, configs, options = stage_setup(approval)
    count = approval["manifest"]["warmup"]
    seed = auth["warmup_seed"]
    pool = PairedReplay(specs, seed=seed, **dict(options, capacity=count, method="Pm"))
    _warmup(pool, configs[SLOTS[0]], specs[SLOTS[0]], seed, count)
    pool.validate_columns()
    with atomic_output(path) as stream:
        np.save(stream, pool.ring(SLOTS[0]).rows, allow_pickle=False)
    return dict(seed=seed, rows=count, sha256=file_sha256(path))


def _directory(root, spec):
    return root / f"g{spec.get('generation', 1)}-{spec['arm']}"


def _member(directory, member):
    index = directory / "checkpoint.json"
    if str(directory) != member["checkpoint_directory"] or file_sha256(index) != member["checkpoint_digest"]:
        raise ValueError("Population member checkpoint changed")
    return read_json(index)["identity"]


class PopulationWorker(PhysicalWorker):
    def verify(self, root, key, spec, receipt):
        directory = _directory(root, spec)
        pool = directory / "population" / str(spec["age"]) / "pool.pkl"
        active = spec.get("active", SLOTS)
        if (
            not pool.resolve().is_relative_to(root.resolve())
            or str(pool) != receipt["path"]
            or file_sha256(pool) != receipt["sha256"]
            or set(receipt["members"]) != set(active)
            or receipt["step"] != spec["age"]
            or receipt["generation"] != spec.get("generation", 1)
        ):
            raise ValueError("Invalid population snapshot")
        for cid in active:
            member = receipt["members"][cid]
            path = directory / "candidates" / cid / "checkpoints" / f"population_{spec['age']}"
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("Checkpoint outside approved root")
            identity = _member(path, member)
            checkpoint = verified_checkpoint(path, identity)
            if (
                identity["population_candidate"] != cid
                or identity["generation"] != receipt["generation"]
                or checkpoint["training_steps"] != spec["age"]
                or checkpoint["updates"] != member["updates"]
            ):
                raise ValueError("Population checkpoint frontier mismatch")

    def execute(self, root, key, spec, receipts, attempt):
        if spec.get("kind") == "verification":
            return verify_finalist(root, spec, receipts, attempt)
        if spec.get("kind") == "population-development":
            return self.development(spec, receipts, attempt)
        plan = spec["plan"]
        approval = dict(manifest=plan, generation=spec.get("generation", 1), grant=self.binding)
        if spec["artifact"] == "prefix.npy":
            result = _prefix(paired.artifact_path(root, key, spec), approval)
        else:
            prefix = receipts[spec["prefix"]]
            parent = spec["parent"]
            previous = receipts[parent] if parent else None
            if previous and previous["prefix_sha256"] != prefix["sha256"]:
                raise ValueError("Shared prefix changed")
            rows = None if parent else paired.prefix_rows(root, spec["prefix"], prefix, plan)
            active = spec.get("active", SLOTS)
            result = _stage(
                _directory(root, spec),
                approval,
                prior=spec["prior"],
                target=spec["age"],
                previous=previous,
                attempt=attempt,
                prefix_rows=rows,
                active=active,
            )
            start = previous["total"] if parent else plan["warmup"]
            if result["total"] != start + spec["maxima"]["train_probe"] or result["warmup"]:
                raise ValueError("Invalid replay growth")
            result.update(restored_from=parent, prefix_sha256=prefix["sha256"], triplet=plan["triplet"])
            self.verify(root, key, spec, result)
        updates = spec.get("updates", 0)
        if (
            attempt.used["train_probe"] != spec["maxima"]["train_probe"]
            or attempt.update_iterations_started != updates
            or attempt.update_iterations_completed != updates
        ):
            raise ValueError("Unexpected physical population cost")
        attempt.mark_committed(train_probe=attempt.used["train_probe"])
        return result

    def development(self, spec, receipts, attempt):
        key = spec["checkpoint"]
        train = receipts[key]
        panel = spec["panel"]
        seed = panel["development_seed"]
        known = next((r["cases"] for r in receipts.values() if "cases" in r), None)
        outcomes, telemetry = {}, {}
        total = 0
        for cid in spec["active"]:
            member = train["members"][cid]
            path = Path(member["checkpoint_directory"])
            identity = _member(path, member)
            policy = load_frozen_model(path, identity)
            reward = parse_modular_spec(train["triplet"][cid])
            rows, _ = evaluate(
                policy,
                seed,
                panel["episodes"],
                frozen=True,
                capture_events=True,
                development_spec=reward,
                environment_profile=panel["environment"],
                max_episode_steps=panel["horizon"],
            )
            cases = []
            if len(rows) != panel["episodes"]:
                raise ValueError("Incomplete development panel")
            for case, row in zip(panel["case_ids"], rows):
                if (
                    row["scenario_case"] != case
                    or row["effective_seed"] != seed + case
                    or not 1 <= row["steps"] <= panel["horizon"]
                    or any(type(row[k]) is not bool for k in ("clean_success", "unsafe_episode", "timeout"))
                    or row["clean_success"]
                    and (row["unsafe_episode"] or row["timeout"])
                ):
                    raise ValueError("Invalid development episode")
                cases.append(
                    [case, seed + case, row["initial_state_sha256"], row["initial_observation_sha256"]]
                )
            if known is not None and cases != known:
                raise ValueError("Development scenarios changed")
            known = cases
            steps = sum(r["steps"] for r in rows)
            total += steps
            outcomes[cid] = dict(
                age=spec["age"],
                episodes=len(rows),
                clean=sum(r["clean_success"] for r in rows),
                unsafe=sum(r["unsafe_episode"] for r in rows),
            )
            means = {
                t.component: round(
                    float(sum(r["development_telemetry"]["weighted_sum"][t.component] for r in rows)) / steps,
                    8,
                )
                for t in reward.components
            }
            telemetry[cid] = dict(steps=steps, timeout=sum(r["timeout"] for r in rows), mean_weighted=means)
            if self.manifest["version"] == paired.VERSION and outcomes[cid]["unsafe"] >= HARM_STOP_UNSAFE:
                break
        if total != attempt.used["development"]:
            raise ValueError("Development cost mismatch")
        decision = (
            dict(action="HARM_STOP", age=spec["age"], active_next=[], selected=None)
            if len(outcomes) < len(spec["active"])
            else decide(spec["decision_profile"], spec["stage"], spec["active"], outcomes)
        )
        attempt.mark_committed(development=total)
        return dict(
            checkpoint=key,
            checkpoint_sha256=train["sha256"],
            panel=outcomes,
            panel_identity=panel,
            telemetry=telemetry,
            cases=known,
            decision=decision,
        )


def verify_finalist(root, spec, receipts, attempt):
    """Read exactly one locked model. No training, proposal or decision callbacks."""
    lock = receipts["search-lock"]
    if lock["outcome"] != "LOCK" or canonical_digest(lock) != spec["lock_sha256"]:
        raise ValueError("Unverified search lock")
    selected = lock["selection"]
    train = receipts[selected["checkpoint"]]
    member = train["members"][selected["slot"]]
    path = Path(selected["checkpoint_directory"])
    if (
        not path.resolve().is_relative_to(root.resolve())
        or train["generation"] != selected["generation"]
        or train["sha256"] != selected["replay_sha256"]
        or member["checkpoint_digest"] != selected["checkpoint_sha256"]
    ):
        raise ValueError("Locked checkpoint mismatch")
    identity = _member(path, member)
    if (
        identity["population_candidate"] != selected["slot"]
        or identity["generation"] != selected["generation"]
    ):
        raise ValueError("Locked model identity mismatch")
    model = load_frozen_model(path, identity)
    rows, _ = evaluate(
        model,
        spec["seed"],
        spec["episodes"],
        frozen=True,
        capture_events=True,
        environment_profile=spec["environment"],
        max_episode_steps=spec["horizon"],
    )
    if len(rows) != spec["episodes"]:
        raise ValueError("Incomplete verification panel")
    for case, row in enumerate(rows):
        if (
            row["scenario_case"] != case
            or row["effective_seed"] != spec["seed"] + case
            or not 1 <= row["steps"] <= spec["horizon"]
            or any(type(row[k]) is not bool for k in ("clean_success", "unsafe_episode", "timeout"))
            or row["clean_success"]
            and (row["timeout"] or row["unsafe_episode"])
        ):
            raise ValueError("Invalid verification case")
    steps = sum(r["steps"] for r in rows)
    if attempt.used["development"] != steps:
        raise ValueError("Verification accounting mismatch")
    attempt.mark_committed(development=steps)
    return dict(
        lock_sha256=spec["lock_sha256"],
        checkpoint_sha256=selected["checkpoint_sha256"],
        seed=spec["seed"],
        episodes=len(rows),
        steps=steps,
        rows=rows,
        clean=sum(r["clean_success"] for r in rows),
        unsafe=sum(r["unsafe_episode"] for r in rows),
        timeout=sum(r["timeout"] for r in rows),
    )
