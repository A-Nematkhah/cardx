"""Admission, resource limits and durable outputs for the standalone RQ-2 scout."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
import shutil
from pathlib import Path
from time import perf_counter

from cardx.checkpoint import verified_checkpoint
from cardx.config import Config
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID
from cardx.files import atomic_output, file_sha256
from cardx.instrumentation import process_tree_rss_bytes
from cardx.recording import checkpoint_link
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes, _disk_bytes
from cardx.run import _reward_and_identity, deterministic_cpu
from cardx.scenarios import study_panels
from cardx.transitions import read_json, write_json


BOUNDARIES = tuple(range(50_000, 300_001, 50_000))
RECOVERY_EVERY = 10_000
LIMITS = {"train_probe": 300_000, "development": 24_000, "reconstruction": 2_000}
GIB = 1 << 30


@dataclass(frozen=True)
class ScoutLimits:
    wall_seconds: int
    settle_seconds: int
    min_free_bytes: int
    max_scratch_bytes: int
    publication_reserve_bytes: int
    min_available_ram_bytes: int
    max_working_set_bytes: int

    def __post_init__(self):
        if (any(type(v) is not int or v <= 0 for v in vars(self).values())
                or not self.settle_seconds < self.wall_seconds <= 240 * 60
                or self.min_free_bytes < 10 * GIB
                or self.publication_reserve_bytes < 2 * GIB
                or self.min_available_ram_bytes < 2 * GIB
                or self.max_working_set_bytes > 8 * GIB
                or self.max_scratch_bytes < self.publication_reserve_bytes):
            raise ValueError("Invalid RQ-2 physical ceilings")


@dataclass(frozen=True)
class ScoutAdmission:
    attempt_id: str
    root: Path
    config: Config
    scenario: dict
    panels: object
    identity: dict
    authorization_sha256: str
    limits: ScoutLimits
    resume: bool


def _bound_document(root, location, expected):
    path = (root / location).resolve()
    if not path.is_relative_to(root):
        raise PermissionError("Authorized input identity mismatch")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise PermissionError("Authorized input identity mismatch")
    return json.loads(content)


def admit_scout(root, authorization, runner, *, resume, now=None):
    """Read-only admission anchored to the canonical record's explicit approval digest."""
    root = root.resolve()
    canonical = read_json(root / "research/master_plan/PROJECT_STATE.json")
    active = canonical.get("active_rq2_execution")
    if not isinstance(active, dict) or active.get("status") != "approved" or authorization is None:
        raise PermissionError("No current bound RQ-2 execution authorization")
    approval_bytes = authorization.read_bytes()
    approval_hash = hashlib.sha256(approval_bytes).hexdigest()
    if approval_hash != active.get("authorization_sha256"):
        raise PermissionError("Unregistered or stale RQ-2 authorization")
    approval = json.loads(approval_bytes)
    experiment, attempt = approval["experiment_id"], approval["attempt_id"]
    if (approval["version"] != 1 or attempt != active.get("attempt_id")
            or experiment != active.get("experiment_id")
            or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", v) for v in (experiment, attempt))
            or not isinstance(approval.get("authorization_reference"), str)
            or not approval["authorization_reference"].strip()
            or type(approval.get("allow_resume")) is not bool
            or (resume and not approval["allow_resume"])):
        raise PermissionError("Unrecognized RQ-2 experiment or attempt")
    issued = datetime.fromisoformat(approval["not_before"])
    expires = datetime.fromisoformat(approval["expires"])
    if (issued.utcoffset() is None or expires.utcoffset() is None
            or not issued <= (now or datetime.now(timezone.utc)) < expires):
        raise PermissionError("RQ-2 authorization is outside its validity window")
    output = root / "runs" / "rq2" / experiment / attempt
    if approval["output"] != output.relative_to(root).as_posix() or output.resolve() != output:
        raise PermissionError("Authorization does not bind this output location")
    if resume != output.is_dir() or (not resume and output.exists()):
        raise PermissionError("Fresh execution requires unused output; resume requires the approved run")
    if approval["interactions"] != LIMITS or file_sha256(runner) != approval["runner_sha256"]:
        raise PermissionError("RQ-2 physical interaction or runner contract differs")
    limits = ScoutLimits(**approval["resources"])
    config = Config(**_bound_document(root, approval["configuration"], approval["configuration_file_sha256"]))
    if (config.steps, config.checkpoint_every, config.shard_size, config.threads,
            config.validation_episodes, config.sac_profile) != (300_000, 50_000, 10_000, 1, 20, "legacy"):
        raise ValueError("Configuration differs from the frozen scout contract")
    registry = _bound_document(root, approval["scenario_registry"], approval["scenario_registry_sha256"])
    scenario = {**approval["scenario"], "registry_sha256": approval["scenario_registry_sha256"]}
    panels = study_panels(registry, scenario, config)
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID, scenario_contract=scenario
        )
    if approval["identity"] != identity or approval["reward_id"] != REFERENCE_REWARD_ID:
        raise PermissionError("Effective RQ-2 reward, runtime or configuration differs")
    if resume:
        stored = read_json(output / "run.json")
        if (stored.get("identity") != identity or stored.get("scenario_contract") != scenario
                or stored.get("attempt_id") != attempt or stored.get("authorization_sha256") != approval_hash):
            raise PermissionError("Stored RQ-2 identity or authorization varies from current execution")
        if not any((output / name).is_file() for name in ("checkpoint_link.json", "checkpoint_pending.json")):
            raise PermissionError("No checkpoint transaction exists for exact resume")
        if (output / "result.json").exists():
            raise PermissionError("Completed RQ-2 attempt is closed")
        budget = BudgetJournal(output / "budget", LIMITS, create=False).snapshot()
        check_budget(budget, limits)
        if not (output / "checkpoint_pending.json").exists():
            path, cursor = checkpoint_link(output)
            verified_checkpoint(path, identity)
            check_budget(budget, limits, step=cursor["step"])
        needed_episodes = 20 * sum(not (output / "evaluation" / f"{step:012}.json").is_file()
                                   for step in BOUNDARIES)
        if budget["remaining"]["development"] < needed_episodes:
            raise BudgetExceeded("The remaining development budget cannot cover the required episodes")
    return ScoutAdmission(attempt, output, config, scenario, panels, identity, approval_hash, limits, resume)


def check_budget(budget, limits, *, step=None):
    if budget["unknown_reserved"]:
        raise BudgetExceeded("Unsettled work requires explicit physical budget reconciliation")
    if (budget["wall_seconds"] >= limits.wall_seconds - limits.settle_seconds
            or (step is not None and budget["remaining"]["train_probe"] < LIMITS["train_probe"] - step)):
        raise BudgetExceeded("The remaining physical budget cannot finish this authorized horizon")


class ScoutGuard:
    """Bound the hot-path probe frequency and keep a separate settlement margin."""

    def __init__(self, path, limits, *, spent_wall=0.0, clock=perf_counter):
        self.path, self.limits, self.clock = path, limits, clock
        self.start = clock() - spent_wall
        self.next_probe = 0.0
        self.samples = 0
        self.probe_seconds = 0.0
        self.peak_tree = self.peak_process = self.peak_scratch = None

    def __call__(self, *, publication=False, initial=False):
        now = self.clock()
        limits = self.limits
        if now - self.start >= limits.wall_seconds - limits.settle_seconds:
            raise BudgetExceeded("Cumulative active wall budget reached the settlement reserve")
        if not (publication or initial) and now < self.next_probe:
            return
        self.next_probe = now + 1
        free = shutil.disk_usage(self.path).free
        charged = limits.publication_reserve_bytes if publication or initial else 0
        scratch = _disk_bytes(self.path)
        if free < limits.min_free_bytes + charged or scratch + charged > limits.max_scratch_bytes:
            raise BudgetExceeded("RQ-2 disk or scratch reservation exhausted")
        available, working, peak = memory_bytes()
        tree = process_tree_rss_bytes()
        if available is not None and available < limits.min_available_ram_bytes:
            raise BudgetExceeded("RQ-2 available memory minimum")
        if any(value is not None and value >= limits.max_working_set_bytes for value in (working, tree)):
            raise BudgetExceeded("RQ-2 process or process-tree memory limit")
        self.samples += 1
        self.peak_scratch = max(scratch, self.peak_scratch or 0)
        if peak is not None:
            self.peak_process = max(peak, self.peak_process or 0)
        if tree is not None:
            self.peak_tree = max(tree, self.peak_tree or 0)
        self.probe_seconds += self.clock() - now

    def receipt(self):
        return {
            "samples": self.samples, "probe_seconds_subset_of_wall": self.probe_seconds,
            "process_tree_sampled_peak_bytes": self.peak_tree if self.peak_tree is not None else "UNAVAILABLE",
            "process_peak_working_set_bytes": self.peak_process if self.peak_process is not None else "UNAVAILABLE",
            "sampled_peak_scratch_bytes": self.peak_scratch if self.peak_scratch is not None else "UNAVAILABLE",
            "scientific_child_processes": 0,
        }


def _entry(root, step):
    return root / "recovery_index" / f"{step:012}.json"


def restore_scene_receipts(root, panels):
    for path in sorted((root / "scenes").glob("*.json")):
        record = read_json(path)
        role, scene = record["role"], record["scene"]
        if path.name != f"{role}-{scene['effective_seed']:010}.json":
            raise ValueError("Scene receipt key disagrees with effective seed")
        panels.remember(role, scene)


def save_scene_receipt(root, role, scene):
    path = root / "scenes" / f"{role}-{scene['effective_seed']:010}.json"
    record = {"role": role, "scene": scene}
    if path.exists():
        if read_json(path) != record:
            raise ValueError("Observed scenario identity disagrees with durable receipt")
    else:
        path.parent.mkdir(exist_ok=True)
        write_json(path, record)


def index_checkpoint(root, identity):
    """Publish a verified ledger entry even if a process died just after linking."""
    directory, cursor = checkpoint_link(root)
    step = cursor["step"]
    manifest = verified_checkpoint(directory, identity)
    path = _entry(root, step)
    policy_path = None
    if step in BOUNDARIES:
        policy = root / "policies" / f"{step:012}"
        policy.mkdir(parents=True, exist_ok=True)
        # A policy archive contains the original manifest and model only.
        for name in ("checkpoint.json", "model.zip"):
            target = policy / name
            source = directory / name
            if not target.exists():
                with source.open("rb") as stream, atomic_output(target) as sink:
                    shutil.copyfileobj(stream, sink)
            if file_sha256(target) != file_sha256(source):
                raise ValueError("Policy archive disagrees with source checkpoint")
        verified_checkpoint(policy, identity, model_only=True)
        policy_path = policy.relative_to(root).as_posix()
    entry = {
        "state": "full", "step": step, "cursor": cursor,
        "directory": directory.relative_to(root).as_posix(),
        "policy_directory": policy_path, "manifest_sha256": file_sha256(directory / "checkpoint.json"),
        "artifact_sha256": manifest["files"], "updates": manifest["updates"],
    }
    if path.exists():
        if read_json(path) != entry:
            raise ValueError("Checkpoint index disagrees with verified linked checkpoint")
    else:
        path.parent.mkdir(exist_ok=True)
        write_json(path, entry)
    return step


def prune_recovery(root, identity):
    """Retain the latest two verified bundles and a digest receipt for every older bundle."""
    current, _ = checkpoint_link(root)
    paths = sorted((root / "recovery_index").glob("*.json"))
    entries = [(p, read_json(p)) for p in paths]
    recovery_root = (root / "checkpoints").resolve()
    for path, entry in entries[-2:]:
        directory = (root / entry["directory"]).resolve()
        if (directory.parent != recovery_root or entry["state"] != "full"
                or file_sha256(directory / "checkpoint.json") != entry["manifest_sha256"]):
            raise ValueError("Latest recovery index entries are not intact")
        verified_checkpoint(directory, identity)
    for path, entry in entries[:-2]:
        if entry["state"] == "pruned":
            continue
        directory = (root / entry["directory"]).resolve()
        if directory == current or directory.parent != recovery_root:
            raise ValueError("Cannot prune linked or out-of-run checkpoint")
        if (file_sha256(directory / "checkpoint.json") != entry["manifest_sha256"]
                or read_json(directory / "checkpoint.json")["identity"] != identity):
            raise ValueError("Cannot prune a checkpoint with mismatched provenance")
        if entry["step"] in BOUNDARIES:
            if not (root / "evaluation" / path.name).is_file():
                raise ValueError("Cannot prune a checkpoint with pending evaluation")
            policy = (root / entry["policy_directory"]).resolve()
            if file_sha256(policy / "checkpoint.json") != entry["manifest_sha256"]:
                raise ValueError("Policy manifest differs from checkpoint")
            verified_checkpoint(policy, identity, model_only=True)
        write_json(path, {**entry, "state": "pruning"})
        for name in ("model.zip", "state.pkl", "replay.pkl.gz"):
            (directory / name).unlink(missing_ok=True)
        write_json(path, {**entry, "state": "pruned"})


def reconcile_evaluations(root, identity, step, evaluate, *, development=None):
    """Recover pending evaluation first; immutable per-boundary receipts drive aggregation."""
    completed = []
    for boundary in (n for n in BOUNDARIES if n <= step):
        entry = read_json(_entry(root, boundary))
        policy = (root / "policies" / f"{boundary:012}").resolve()
        if (entry["policy_directory"] != policy.relative_to(root).as_posix()
                or file_sha256(policy / "checkpoint.json") != entry["manifest_sha256"]):
            raise ValueError("Scientific checkpoint provenance mismatch")
        manifest = verified_checkpoint(policy, identity, model_only=True)
        if manifest["training_steps"] != boundary:
            raise ValueError("Scientific checkpoint boundary mismatch")
        path = root / "evaluation" / f"{boundary:012}.json"
        binding = {
            "policy_sha256": manifest["files"]["model.zip"],
            "checkpoint_step": boundary,
            "scenario_manifest_sha256": identity["scenario_manifest_sha256"],
        }
        if not path.is_file():
            path.parent.mkdir(exist_ok=True)
            evaluate(policy, path, binding)
        result = read_json(path)
        episodes = result["episodes"]
        seeds = {row["effective_seed"] for row in episodes}
        if (result["evaluation_binding"] != binding or result["checkpoint_step"] != boundary
                or len(episodes) != 20 or len(seeds) != 20
                or (development is not None and seeds != set(range(
                    development.seed + development.start_case,
                    development.seed + development.start_case + development.resets,
                )))
                or result["environment_steps"] != sum(row["steps"] for row in episodes)):
            raise ValueError("Invalid scientific evaluation journal receipt")
        completed.append(result)
    return completed
