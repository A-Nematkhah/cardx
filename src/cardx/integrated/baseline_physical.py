"""Authorization boundary and standalone SAC adapter for the shared A7 ledger."""

import os
import shutil
from hashlib import sha256
from math import prod
from pathlib import Path
from time import time

from cardx import run
from cardx.checkpoint import resolve_identity, verified_checkpoint
from cardx.config import Config
from cardx.files import file_sha256
from cardx.instrumentation import process_tree_rss_bytes
from cardx.integrated.architecture_a_worker import (
    DISK_FLOOR,
    DISK_LIMIT,
    RAM_FLOOR,
    RSS_LIMIT,
    START_DISK_FLOOR,
)
from cardx.integrated.baseline_pipeline import (
    VERSION,
    _checkpoint_path,
    _load_checkpoint,
    _operations,
    _run_schedule,
)
from cardx.integrated.contracts import H5Error
from cardx.integrated.external_llm_interface import parse_json_strict
from cardx.integrated.seed_blocks import allocation
from cardx.learner import resolved_sac
from cardx.recording import checkpoint_link
from cardx.resources import BUCKETS, BudgetExceeded, _disk_bytes, memory_bytes
from cardx.scenarios import canonical_digest
from cardx.transitions import SCHEMA, read_json, write_json

PIN = Path(__file__).resolve().parents[3] / "research/architecture_a/BASELINE_PHYSICAL_APPROVED_SHA256.txt"
AGES = [50_000, 100_000, 300_000]


def validate_run_paths(root):
    # Reserve room for temporary suffixes and the deepest checkpoint path.
    tail = "g3-Pm/candidates/slot_2/checkpoints/population_300000.XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX.partial/replay.pkl.gz"
    artifact = "b100-handwritten/checkpoints/step_000000300000_XXXXXXXXXXXX_XXXXXXXX.XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX.partial/replay.pkl.gz"
    for suffix in (tail, artifact):
        if len(str(root.resolve() / suffix).encode("utf-16-le")) // 2 >= 260:
            raise H5Error("Campaign path too long for Windows atomic publication")


def execution_plan(manifest):
    if manifest.get("version") != VERSION:
        from cardx.integrated.population_physical import validated_operations

        return validated_operations(manifest)
    if manifest.get("mode") != "physical":
        raise ValueError("Expected a physical A7 baseline manifest")
    operations = _operations(dict(manifest, mode="offline"))
    design = manifest["design"]["body"]
    if design["development_ages"] != AGES:
        raise ValueError("Physical runs require the A7 300k schedule")
    for block_id, block in design["blocks"].items():
        cfg = Config(**block["configuration"])
        seeds = allocation(cfg.environment_profile, int(block_id))["registry"]["1"]
        if (cfg.seed, cfg.validation_seed, cfg.validation_start_case) != (
            seeds["train_env_seed"], seeds["validation_seed"], 0
        ):
            raise ValueError("Baseline seeds differ from the declared block")
        if (
            cfg.sac_profile != "explicit-sb3-2.9"
            or cfg.checkpoint_every != 50_000
            or block["development"]["horizon"] != 200
            or cfg.validation_episodes != 20
            or canonical_digest(block["learner"]) != canonical_digest(resolved_sac(cfg))
        ):
            raise ValueError("Physical learner or development schedule differs from the A7 plan")
    maxima = {k: sum(spec["maxima"][k] for spec in operations.values()) for k in BUCKETS}
    if manifest["limits"] != maxima:
        raise ValueError("Physical budget must match the planned operation reservations")
    return operations


def runtime_identity():
    with run.deterministic_cpu(1):
        return resolve_identity("", "", "")


def projection(manifest):
    import numpy as np

    operations = execution_plan(manifest)
    if manifest["version"] != VERSION:
        from cardx.integrated.population_physical import population_projection

        return population_projection(manifest, operations)
    blocks = manifest["design"]["body"]["blocks"]
    capacity = max(block["learner"]["kwargs"]["buffer_size"] for block in blocks.values())
    replay = capacity * (2 * 116 + 2 + 3) * 4
    # Uncompressed replay bound, with separate room for model/state and archive headers.
    checkpoint = replay + (32 << 20)
    row = sum(np.dtype(dtype).itemsize * prod(shape) for dtype, shape in SCHEMA.values())
    archived = 2 * len(blocks) * (6 * checkpoint + AGES[-1] * (row + 64))
    return dict(
        replay_bytes=replay,
        projected_additional_ram_bytes=2 * replay + (256 << 20),
        projected_disk_bytes=archived + checkpoint,
        interaction_limits=manifest["limits"],
        gradient_updates=sum(
            max(0, spec["age"] - spec["starts"]) - max(0, spec["prior"] - spec["starts"])
            for spec in operations.values()
            if "prior" in spec
        ),
    )


def resource_margins(projected, *, available, rss, free):
    ram = projected["projected_additional_ram_bytes"]
    disk = projected["projected_disk_bytes"]
    return dict(
        available_ram=available - RAM_FLOOR - ram,
        process_rss=RSS_LIMIT - rss - ram,
        disk_start=free - START_DISK_FLOOR,
        disk_runtime=free - DISK_FLOOR - disk,
        disk_quota=DISK_LIMIT - disk,
    )


def authorize(root, manifest, path):
    baseline = manifest.get("version") == VERSION
    pin = PIN if baseline else PIN.with_name("POPULATION_PHYSICAL_APPROVED_SHA256.txt")
    if (
        os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved"
        or path is None
        or not pin.is_file()
        or not path.is_file()
    ):
        raise PermissionError(
            "Physical runs require an independently pinned authorization and reserved scope"
        )
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != pin.read_text(encoding="ascii").strip():
        raise PermissionError("Unrecognized physical authorization")
    grant = parse_json_strict(raw.decode("utf-8"))
    if (
        grant.get("kind") != ("A7_PHYSICAL_BASELINES_V1" if baseline else "A7_PHYSICAL_POPULATION_V1")
        or grant.get("root") != str(root)
        or root.drive.casefold() != "d:"
        or grant.get("manifest_sha256") != canonical_digest(manifest)
        or grant.get("runtime") != runtime_identity()
        or type(grant.get("expires")) is not int
        or grant["expires"] <= time()
    ):
        raise PermissionError("Physical authorization differs or expired")
    return grant


class PhysicalWorker:
    def __init__(self, root, manifest, grant):
        self.root = root
        self.manifest = manifest
        self.grant = grant
        self.binding = canonical_digest(grant)

    def guard(self, *, start=False, boundary=False):
        if time() >= self.grant["expires"]:
            raise BudgetExceeded("Physical deadline expired")
        available, worker_rss, _ = memory_bytes()
        rss = process_tree_rss_bytes() if start or boundary else worker_rss
        free = shutil.disk_usage(self.root if self.root.exists() else self.root.parent).free
        if (
            available is None
            or rss is None
            or available < RAM_FLOOR
            or rss >= RSS_LIMIT
            or free < (START_DISK_FLOOR if start else DISK_FLOOR)
            or ((start or boundary) and self.root.exists() and _disk_bytes(self.root) >= DISK_LIMIT)
        ):
            raise BudgetExceeded("Physical RAM or D disk guard")
        if (
            start
            and min(resource_margins(self.projected, available=available, rss=rss, free=free).values()) < 0
        ):
            raise BudgetExceeded("Projected physical capacity does not fit")


class BaselineWorker(PhysicalWorker):
    def verify(self, root, key, spec, receipt):
        reference = _load_checkpoint(root, key, receipt)
        worker = root / f"b{spec['block']}-{spec['arm']}"
        directory = (root / reference["path"]).resolve()
        if (
            not directory.is_relative_to((worker / "checkpoints").resolve())
            or reference["age"] != spec["age"]
            or file_sha256(directory / "checkpoint.json") != reference["manifest_sha256"]
        ):
            raise ValueError("Physical checkpoint receipt differs")
        identity = read_json(worker / "run.json")["identity"]
        checkpoint = verified_checkpoint(directory, identity)
        if (
            identity["reward_sha256"] != spec["reward_sha256"]
            or checkpoint["training_steps"] != spec["age"]
            or checkpoint["updates"] != max(0, spec["age"] - spec["starts"])
        ):
            raise ValueError("Physical checkpoint reward or counters differ")
        return directory

    def execute(self, root, key, spec, receipts, attempt):
        worker = root / f"b{spec['block']}-{spec['arm']}"
        if "panel" in spec:
            parent = receipts[spec["checkpoint"]]
            ref = _load_checkpoint(root, spec["checkpoint"], parent)
            directory = root / ref["path"]
            panel = spec["panel"]
            checkpoint = read_json(directory / "checkpoint.json")
            result = run.validate_checkpoint(
                worker,
                directory,
                episodes=panel["episodes"],
                start_case=panel["start_case"],
                max_episode_steps=panel["horizon"],
                evaluation_binding=dict(
                    policy_sha256=checkpoint["files"]["model.zip"],
                    checkpoint_step=spec["age"],
                    scenario_manifest_sha256=checkpoint["identity"]["scenario_manifest_sha256"],
                ),
            )
            fields = ("scenario_case", "effective_seed", "initial_state_sha256", "initial_observation_sha256")
            cases = [{k: row[k] for k in fields} for row in result["episodes"]]
            expected = range(panel["start_case"], panel["start_case"] + panel["episodes"])
            if (
                [(row["scenario_case"], row["effective_seed"]) for row in cases]
                != [(i, panel["seed"] + i) for i in expected]
                or any(
                    row.get("block") == spec["block"] and row.get("panel_cases", cases) != cases
                    for row in receipts.values()
                )
                or result["environment_steps"] != attempt.used["development"]
                or attempt.committed["development"] != attempt.used["development"]
            ):
                raise ValueError("Development panel or accounting differs")
            return dict(
                block=spec["block"], panel_cases=cases, checkpoint=spec["checkpoint"], evaluation=result
            )

        parent = spec["parent"]
        if parent:
            prior = _load_checkpoint(root, parent, receipts[parent])
            directory, _ = checkpoint_link(worker)
            if directory != (root / prior["path"]).resolve() or (worker / "checkpoint_pending.json").exists():
                raise ValueError("Active worker checkpoint differs from the settled frontier")
            result = run.train(worker, resume=True, until=spec["age"])
        else:
            cfg = root / f"b{spec['block']}-config.json"
            write_json(cfg, self.manifest["design"]["body"]["blocks"][spec["block"]]["configuration"])
            result = run.train(worker, config_file=cfg, reward_mode=spec["mode"], until=spec["age"])
        updates = max(0, spec["age"] - spec["starts"]) - max(0, spec["prior"] - spec["starts"])
        steps = spec["maxima"]["train_probe"]
        if (
            result["start_step"] != spec["prior"]
            or result["end_step"] != spec["age"]
            or result["optimizer_updates"] != updates
            or attempt.update_iterations_started != updates
            or attempt.update_iterations_completed != updates
            or attempt.used["train_probe"] != steps
            or attempt.committed["train_probe"] != steps
        ):
            raise ValueError("Standalone stage counters differ from the reservation")
        directory, _ = checkpoint_link(worker)
        pointer = _checkpoint_path(root, key)
        write_json(
            pointer,
            dict(
                age=spec["age"],
                path=directory.relative_to(root).as_posix(),
                manifest_sha256=file_sha256(directory / "checkpoint.json"),
            ),
        )
        receipt = dict(checkpoint_sha256=file_sha256(pointer), training=result, restored_from=parent)
        self.verify(root, key, spec, receipt)
        return receipt


def run_physical(root, manifest, approval, *, resume=False):
    root = Path(root).resolve()
    grant = authorize(root, manifest, approval)
    operations = execution_plan(manifest)
    if manifest.get("source")=="http":
        from cardx.integrated.providers import provider_identity
        if (manifest["version"]==VERSION or grant.get("provider_sha256")!=provider_identity()
                or grant.get("max_requests")!=3*manifest.get("generations",3)):
            raise PermissionError("Missing provider identity or request allowance")
    validate_run_paths(root)
    if manifest["version"] == VERSION:
        backend = BaselineWorker(root, manifest, grant)
    else:
        from cardx.integrated.population_physical import PopulationWorker

        backend = PopulationWorker(root, manifest, grant)
    backend.projected = projection(manifest)
    backend.guard(start=True)
    with run.deterministic_cpu(1):
        return _run_schedule(root, manifest, operations, resume=resume, backend=backend)
