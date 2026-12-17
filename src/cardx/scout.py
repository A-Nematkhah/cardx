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
from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    EVENT_AWARE_REWARD_IDS,
    REWARD_ABI,
    REFERENCE_REWARD_ID,
)
from cardx.files import atomic_output, file_sha256
from cardx.instrumentation import process_tree_rss_bytes
from cardx.recording import checkpoint_link
from cardx.accounting_integrity import (
    H1_BLOCK2_PHYSICAL_INTERACTIONS,
    H1_BLOCK2_SCIENTIFIC_HORIZON,
    H1_BLOCK2_WASTE_ALLOWANCE,
    H1_REWARD_C_BLOCK_ID,
    H1_REWARD_C_PHYSICAL_INTERACTIONS,
    H1_REWARD_C_SCIENTIFIC_HORIZON,
    H1_REWARD_C_WASTE_ALLOWANCE,
    check_dual_ceiling_budget,
    dual_ceiling_interactions,
)
from cardx.resources import AuthorizationLedger, BudgetExceeded, BudgetJournal, memory_bytes, _disk_bytes
from cardx.run import _reward_and_identity, deterministic_cpu
from cardx.scenarios import study_panels
from cardx.transitions import read_json, write_json


BOUNDARIES = tuple(range(50_000, 300_001, 50_000))
RECOVERY_EVERY = 10_000
H1_DONOR_ARCHIVE = "runs/rq2/scout/attempt-fresh-postfrq/transitions"
H1_DONOR_DIGEST = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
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
    reward_id: str = REFERENCE_REWARD_ID
    shared_ratio: float = 0.0
    arm: str = "control"
    family: str = "rq2"
    quality_target: tuple = (5, 4)
    interaction_limits: dict | None = None
    scientific_committed_horizon: int = 300_000
    recovery_waste_allowance: int = 0
    experimental_block_id: str = ""
    dual_ceiling: bool = False
    evidence: Path | None = None


def _bound_document(root, location, expected):
    path = (root / location).resolve()
    if not path.is_relative_to(root):
        raise PermissionError("Authorized input identity mismatch")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise PermissionError("Authorized input identity mismatch")
    return json.loads(content)


def authorization_ledger(root, *, family="rq2"):
    """Ledger outside per-attempt output so deleting the run tree cannot reopen a spent auth."""
    if family not in {"rq2", "rq3", "h1"}:
        raise ValueError(f"Unsupported authorization family: {family}")
    return AuthorizationLedger(Path(root) / "runs" / family / ".authorization_ledger" / "seals.jsonl")


def _active_execution(canonical, family):
    if family == "rq2":
        key = "active_rq2_execution"
    elif family == "rq3":
        key = "active_rq3_execution"
    else:
        key = "active_h1_execution"
    active = canonical.get(key)
    if not isinstance(active, dict) or active.get("status") != "approved":
        raise PermissionError(f"No current bound {family.upper()} execution authorization")
    return active


def admit_scout(root, authorization, runner, *, resume, now=None):
    """Admission anchored to the canonical record's explicit approval digest.

    Fresh admission is single-use: a durable seal is written outside the attempt
    output directory so wiping the attempt tree cannot reset the physical authorization.
    Supports RQ-2 and RQ-3 families via approval output path / active_*_execution.
    """
    root = root.resolve()
    if authorization is None:
        raise PermissionError("No current bound scout execution authorization")
    approval_bytes = authorization.read_bytes()
    approval_hash = hashlib.sha256(approval_bytes).hexdigest()
    approval = json.loads(approval_bytes)
    output_rel = approval.get("output", "")
    if output_rel.startswith("runs/rq3/"):
        family = "rq3"
    elif output_rel.startswith("runs/rq2/"):
        family = "rq2"
    else:
        raise PermissionError("Authorization output must bind runs/rq2/ or runs/rq3/")
    canonical = read_json(root / "research/master_plan/PROJECT_STATE.json")
    active = _active_execution(canonical, family)
    if approval_hash != active.get("authorization_sha256"):
        raise PermissionError(f"Unregistered or stale {family.upper()} authorization")
    experiment, attempt = approval["experiment_id"], approval["attempt_id"]
    if (approval["version"] != 1 or attempt != active.get("attempt_id")
            or experiment != active.get("experiment_id")
            or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", v) for v in (experiment, attempt))
            or not isinstance(approval.get("authorization_reference"), str)
            or not approval["authorization_reference"].strip()
            or type(approval.get("allow_resume")) is not bool
            or (resume and not approval["allow_resume"])):
        raise PermissionError(f"Unrecognized {family.upper()} experiment or attempt")
    issued = datetime.fromisoformat(approval["not_before"])
    expires = datetime.fromisoformat(approval["expires"])
    if (issued.utcoffset() is None or expires.utcoffset() is None
            or not issued <= (now or datetime.now(timezone.utc)) < expires):
        raise PermissionError(f"{family.upper()} authorization is outside its validity window")
    output = root / "runs" / family / experiment / attempt
    if approval["output"] != output.relative_to(root).as_posix() or output.resolve() != output:
        raise PermissionError("Authorization does not bind this output location")
    if resume != output.is_dir() or (not resume and output.exists()):
        raise PermissionError("Fresh execution requires unused output; resume requires the approved run")
    if approval["interactions"] != LIMITS or file_sha256(runner) != approval["runner_sha256"]:
        raise PermissionError(f"{family.upper()} physical interaction or runner contract differs")
    limits = ScoutLimits(**approval["resources"])
    config = Config(**_bound_document(root, approval["configuration"], approval["configuration_file_sha256"]))
    if (config.steps, config.checkpoint_every, config.shard_size, config.threads,
            config.validation_episodes, config.sac_profile) != (300_000, 50_000, 10_000, 1, 20, "legacy"):
        raise ValueError("Configuration differs from the frozen scout contract")
    registry = _bound_document(root, approval["scenario_registry"], approval["scenario_registry_sha256"])
    scenario = {**approval["scenario"], "registry_sha256": approval["scenario_registry_sha256"]}
    panels = study_panels(registry, scenario, config)
    reward_id = approval.get("reward_id", REFERENCE_REWARD_ID)
    if reward_id not in EVENT_AWARE_REWARD_IDS:
        raise PermissionError("Unsupported event-aware reward_id in authorization")
    if family == "rq2" and reward_id != REFERENCE_REWARD_ID:
        raise PermissionError("RQ-2 authorization must bind Reward A")
    if family == "rq3" and reward_id != CANDIDATE_B_REWARD_ID:
        raise PermissionError("RQ-3 authorization must bind Reward B")
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=reward_id, scenario_contract=scenario
        )
    if approval["identity"] != identity or approval["reward_id"] != reward_id:
        raise PermissionError("Effective scout reward, runtime or configuration differs")
    attempt_key = f"{experiment}/{attempt}"
    ledger = authorization_ledger(root, family=family)
    if resume:
        if not ledger.find(authorization_sha256=approval_hash):
            raise PermissionError("Resume requires a sealed fresh admission")
        stored = read_json(output / "run.json")
        if (stored.get("identity") != identity or stored.get("scenario_contract") != scenario
                or stored.get("attempt_id") != attempt or stored.get("authorization_sha256") != approval_hash):
            raise PermissionError("Stored scout identity or authorization varies from current execution")
        if not any((output / name).is_file() for name in ("checkpoint_link.json", "checkpoint_pending.json")):
            raise PermissionError("No checkpoint transaction exists for exact resume")
        if (output / "result.json").exists():
            raise PermissionError("Completed scout attempt is closed")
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
    else:
        # Seal before any simulator spend so output deletion cannot reopen the same auth.
        ledger.seal_open(
            authorization_sha256=approval_hash,
            attempt_key=attempt_key,
            interactions=approval["interactions"],
            metadata={"experiment_id": experiment, "attempt_id": attempt, "output": approval["output"],
                      "family": family},
        )
    return ScoutAdmission(
        attempt, output, config, scenario, panels, identity, approval_hash, limits, resume, reward_id,
        shared_ratio=0.0, arm="control" if family != "rq3" else "unpaired", family=family,
        quality_target=(5, 4),
    )


def admit_h1(root, authorization, runner, *, resume, now=None):
    """Admit one arm of the matched H1 block. Each arm has its own sealed authorization."""
    root = root.resolve()
    if authorization is None:
        raise PermissionError("No current bound H1 arm authorization")
    approval_bytes = authorization.read_bytes()
    approval_hash = hashlib.sha256(approval_bytes).hexdigest()
    approval = json.loads(approval_bytes)
    if approval.get("family") != "h1" or not str(approval.get("output", "")).startswith("runs/h1/"):
        raise PermissionError("Authorization must bind family=h1 and runs/h1/")
    canonical = read_json(root / "research/master_plan/PROJECT_STATE.json")
    block = canonical.get("active_h1_execution")
    if not isinstance(block, dict) or block.get("status") != "approved":
        raise PermissionError("No current bound H1 execution authorization")
    arm = approval.get("arm")
    if arm not in {"control", "treatment"}:
        raise PermissionError("H1 authorization arm must be control or treatment")
    if block.get("current_arm") != arm:
        raise PermissionError("H1 arm is not current")
    evidence = (root / block["evidence"]).resolve()
    if not evidence.is_relative_to(root / "handover") or evidence != authorization.resolve().parent:
        raise PermissionError("H1 evidence directory is not bound to this authorization")
    expected_donor = ({"archive": H1_DONOR_ARCHIVE, "content_digest": H1_DONOR_DIGEST}
                      if arm == "treatment" else None)
    if approval.get("donor") != expected_donor:
        raise PermissionError("H1 donor contract differs")
    arm_rec = (block.get("arms") or {}).get(arm)
    if not isinstance(arm_rec, dict) or approval_hash != arm_rec.get("authorization_sha256"):
        raise PermissionError(f"Unregistered or stale H1 {arm} authorization")
    if arm_rec.get("attempt_id") != approval["attempt_id"] or arm_rec.get("experiment_id") != approval["experiment_id"]:
        raise PermissionError("H1 arm attempt/experiment identity mismatch")
    experiment, attempt = approval["experiment_id"], approval["attempt_id"]
    if (approval["version"] != 1
            or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", v) for v in (experiment, attempt))
            or not isinstance(approval.get("authorization_reference"), str)
            or not approval["authorization_reference"].strip()
            or type(approval.get("allow_resume")) is not bool
            or (resume and not approval["allow_resume"])):
        raise PermissionError("Unrecognized H1 experiment or attempt")
    issued = datetime.fromisoformat(approval["not_before"])
    expires = datetime.fromisoformat(approval["expires"])
    if (issued.utcoffset() is None or expires.utcoffset() is None
            or not issued <= (now or datetime.now(timezone.utc)) < expires):
        raise PermissionError("H1 authorization is outside its validity window")
    output = root / "runs" / "h1" / experiment / attempt
    if approval["output"] != output.relative_to(root).as_posix() or output.resolve() != output:
        raise PermissionError("Authorization does not bind this output location")
    if resume != output.is_dir() or (not resume and output.exists()):
        raise PermissionError("Fresh execution requires unused output; resume requires the approved run")
    if file_sha256(runner) != approval["runner_sha256"]:
        raise PermissionError("H1 runner contract differs")
    dual = dual_ceiling_interactions(approval)
    block_id = str(approval.get("experimental_block_id") or block.get("experimental_block_id") or "")
    reward_c_block = block_id == H1_REWARD_C_BLOCK_ID
    if dual is None:
        if approval["interactions"] != LIMITS:
            raise PermissionError("H1 physical interaction or runner contract differs")
        interaction_limits = dict(LIMITS)
        scientific_horizon = 300_000
        waste_allowance = 0
        dual_ceiling = False
    else:
        interaction_limits = dual
        if reward_c_block:
            scientific_horizon = H1_REWARD_C_SCIENTIFIC_HORIZON
            waste_allowance = H1_REWARD_C_WASTE_ALLOWANCE
            if interaction_limits != H1_REWARD_C_PHYSICAL_INTERACTIONS:
                raise PermissionError("Reward C interactions must match authorized physical ceilings")
        else:
            scientific_horizon = H1_BLOCK2_SCIENTIFIC_HORIZON
            waste_allowance = H1_BLOCK2_WASTE_ALLOWANCE
            if interaction_limits != H1_BLOCK2_PHYSICAL_INTERACTIONS:
                raise PermissionError("H1 interactions must equal the absolute physical ceiling contract")
        dual_ceiling = True
    shared_ratio = float(approval.get("shared_ratio", 0.0))
    if arm == "control" and shared_ratio != 0.0:
        raise PermissionError("H1 control must use shared_ratio=0")
    if arm == "treatment" and shared_ratio != 0.5:
        raise PermissionError("H1 treatment must use shared_ratio=0.5")
    quality = approval.get("quality_target") or {}
    quality_target = (
        int(quality.get("min_clean_successes_per_20", 9)),
        int(quality.get("max_unsafe_episodes_per_20", 3)),
    )
    if quality_target != (9, 3):
        raise PermissionError("H1 quality target must be frozen at 9 clean / 3 unsafe")
    limits = ScoutLimits(**approval["resources"])
    config = Config(**_bound_document(root, approval["configuration"], approval["configuration_file_sha256"]))
    if (config.steps, config.checkpoint_every, config.shard_size, config.threads,
            config.validation_episodes, config.sac_profile) != (300_000, 50_000, 10_000, 1, 20, "legacy"):
        raise ValueError("Configuration differs from the frozen H1 contract")
    if config.steps != scientific_horizon:
        raise ValueError("Configured steps disagree with scientific committed horizon")
    matching = block.get("matching") or approval.get("matching") or {}
    network_seed = int(matching.get("network_seed", approval["scenario"]["network_seed"]))
    learner_seed = int(matching.get("learner_seed", approval["scenario"]["learner_seed"]))
    train_member = str(matching.get("train_member", approval["scenario"]["member_id"]))
    if config.seed != network_seed:
        raise ValueError(f"H1 network seed must be {network_seed}")
    registry = _bound_document(root, approval["scenario_registry"], approval["scenario_registry_sha256"])
    scenario = {**approval["scenario"], "registry_sha256": approval["scenario_registry_sha256"]}
    if (scenario.get("network_seed"), scenario.get("learner_seed")) != (network_seed, learner_seed):
        raise PermissionError(f"H1 matched seeds must be network={network_seed} learner={learner_seed}")
    allowed_dev = {"reward-c-dev"} if reward_c_block else {"rq2-fresh-dev"}
    if scenario.get("development_panel_id") not in allowed_dev:
        raise PermissionError(f"H1 development panel must be one of {sorted(allowed_dev)}")
    if matching.get("development_panel_id") and matching["development_panel_id"] != scenario.get("development_panel_id"):
        raise PermissionError("H1 matching development panel disagrees with scenario binding")
    if scenario.get("member_id") != train_member or scenario.get("outer_replicate_id") != train_member:
        raise PermissionError(f"H1 must use the matched train reservation {train_member}")
    panels = study_panels(registry, scenario, config)
    reward_id = approval.get("reward_id", CANDIDATE_B_REWARD_ID)
    if reward_c_block:
        if reward_id != CANDIDATE_C_REWARD_ID:
            raise PermissionError("Reward C block must bind frozen Reward C")
    elif reward_id != CANDIDATE_B_REWARD_ID:
        raise PermissionError("H1 authorization must bind frozen Reward B")
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=reward_id, scenario_contract=scenario
        )
    if approval["identity"] != identity or approval["reward_id"] != reward_id:
        raise PermissionError("Effective H1 reward, runtime or configuration differs")
    if approval.get("experimental_block_id") != block.get("experimental_block_id"):
        raise PermissionError("H1 experimental block identity mismatch")
    attempt_key = f"h1/{experiment}/{attempt}"
    ledger = authorization_ledger(root, family="h1")
    if resume:
        seals = ledger.find(authorization_sha256=approval_hash)
        if (len(seals) != 1 or seals[0]["attempt_key"] != attempt_key
                or seals[0]["interactions"] != interaction_limits):
            raise PermissionError("Resume requires a matching sealed fresh admission")
        stored = read_json(output / "run.json")
        if (stored.get("identity") != identity or stored.get("scenario_contract") != scenario
                or stored.get("attempt_id") != attempt or stored.get("authorization_sha256") != approval_hash
                or float(stored.get("shared_ratio", 0.0)) != shared_ratio):
            raise PermissionError("Stored H1 identity or authorization varies from current execution")
        if not any((output / name).is_file() for name in ("checkpoint_link.json", "checkpoint_pending.json")):
            raise PermissionError("No checkpoint transaction exists for exact resume")
        if (output / "result.json").exists():
            raise PermissionError("Completed H1 arm attempt is closed")
        budget = BudgetJournal(output / "budget", interaction_limits, create=False).snapshot()
        check_budget(budget, limits, step=None, scientific_horizon=scientific_horizon, dual_ceiling=dual_ceiling)
        if not (output / "checkpoint_pending.json").exists():
            path, cursor = checkpoint_link(output)
            if shared_ratio > 0.0:
                from cardx.experience.checkpoint_ext import verify_shared_checkpoint
                verify_shared_checkpoint(path, identity=identity)
            else:
                verified_checkpoint(path, identity)
            check_budget(
                budget, limits, step=cursor["step"],
                scientific_horizon=scientific_horizon, dual_ceiling=dual_ceiling,
            )
        needed_episodes = 20 * sum(not (output / "evaluation" / f"{step:012}.json").is_file()
                                   for step in BOUNDARIES)
        if budget["remaining"]["development"] < needed_episodes:
            raise BudgetExceeded("The remaining development budget cannot cover the required episodes")
    else:
        ledger.seal_open(
            authorization_sha256=approval_hash,
            attempt_key=attempt_key,
            interactions=approval["interactions"],
            metadata={"experiment_id": experiment, "attempt_id": attempt, "output": approval["output"],
                      "family": "h1", "arm": arm, "shared_ratio": shared_ratio,
                      "dual_ceiling": dual_ceiling, "scientific_horizon": scientific_horizon,
                      "waste_allowance": waste_allowance},
        )
    return ScoutAdmission(
        attempt, output, config, scenario, panels, identity, approval_hash, limits, resume, reward_id,
        shared_ratio=shared_ratio, arm=arm, family="h1", quality_target=quality_target,
        interaction_limits=interaction_limits, scientific_committed_horizon=scientific_horizon,
        recovery_waste_allowance=waste_allowance,
        experimental_block_id=str(approval.get("experimental_block_id") or ""),
        dual_ceiling=dual_ceiling, evidence=evidence,
    )


def check_budget(budget, limits, *, step=None, scientific_horizon=300_000, dual_ceiling=False):
    if budget["unknown_reserved"]:
        raise BudgetExceeded("Unsettled work requires explicit physical budget reconciliation")
    if budget["wall_seconds"] >= limits.wall_seconds - limits.settle_seconds:
        raise BudgetExceeded("The remaining physical budget cannot finish this authorized horizon")
    if step is None:
        return
    if dual_ceiling:
        check_dual_ceiling_budget(budget, committed_step=step, scientific_horizon=scientific_horizon)
        return
    if budget["remaining"]["train_probe"] < LIMITS["train_probe"] - step:
        raise BudgetExceeded("The remaining physical budget cannot finish this authorized horizon")


def experiment_scratch_bytes(path):
    """Bytes belonging only to the authorized experiment output tree.

    A not-yet-created fresh output directory contributes zero. Historical
    siblings under the repository root must never count toward this ceiling.
    """
    path = Path(path)
    if not path.exists():
        return 0
    return _disk_bytes(path)


def volume_path_for_free_space(path):
    """Nearest existing ancestor used solely for filesystem free-space probes."""
    cursor = Path(path)
    if not cursor.exists():
        cursor = cursor.parent
    while not cursor.exists():
        if cursor.parent == cursor:
            raise FileNotFoundError(f"No existing volume path for free-space check: {path}")
        cursor = cursor.parent
    return cursor


class ScoutGuard:
    """Bound the hot-path probe frequency and keep a separate settlement margin."""

    def __init__(self, path, limits, *, spent_wall=0.0, clock=perf_counter):
        # ``path`` is the authorized experiment output directory (scratch scope).
        # Free-space checks use an existing ancestor; scratch uses experiment-only bytes.
        self.path, self.limits, self.clock = Path(path), limits, clock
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
        free = shutil.disk_usage(volume_path_for_free_space(self.path)).free
        charged = limits.publication_reserve_bytes if publication or initial else 0
        scratch = experiment_scratch_bytes(self.path)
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
    root = Path(root).resolve()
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
