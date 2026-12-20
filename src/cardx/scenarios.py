"""Preflight for explicit CrowdNav reset reservations and scene identities."""

from dataclasses import asdict, dataclass
import hashlib
from itertools import combinations
import json
import numpy as np

OFFSETS = {"val": 0, "test": 1000, "train": 2000}
ROLES = ("train", "development", "calibration", "validation", "final")
MAX_SEED = 2**32 - 1
CASE_SIZES = {"train": MAX_SEED - 2000, "val": 100, "test": 500}


def canonical_digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()


def state_digest(robot, humans):
    """Hash initial physical agent records in simulator order, without nominal case identifiers."""
    return canonical_digest({"robot": robot, "humans": humans})


@dataclass(frozen=True)
class Reservation:
    phase: str
    seed: int
    start_case: int
    resets: int
    case_size: int
    workers: int = 1

    def intervals(self):
        """Inclusive effective-seed intervals with SB3 seed + rank and unit case stride."""
        if (self.phase not in OFFSETS or self.seed < 0 or self.start_case < 0 or
                min(self.resets, self.case_size, self.workers) < 1):
            raise ValueError(f"Invalid reset reservation: {self}")
        # An explicit first case can exceed case_size. The following reset wraps.
        start = self.start_case
        following = self.resets - 1
        first = (start + 1) % self.case_size
        count = min(following, self.case_size)
        stop = min(first + count, self.case_size)
        cases = [(start, start)]
        if count:
            cases.append((first, stop - 1))
        if first + count > self.case_size:
            cases.append((0, first + count - self.case_size - 1))
        for worker in range(self.workers):
            shift = OFFSETS[self.phase] + self.seed + worker
            for a, b in cases:
                if b + shift > MAX_SEED:
                    raise ValueError(f"Effective seed outside uint32 range: {self}")
                yield a + shift, b + shift


def check_isolation(partitions, identities=None, *, require_all=False):
    """Reject any cross-role overlap in effective seeds or supplied physical/observation hashes."""
    if set(partitions) - set(ROLES):
        raise ValueError("Unknown scenario partition role")
    if require_all and (set(partitions) != set(ROLES) or any(not partitions[r] for r in ROLES)):
        raise ValueError("All five scenario partitions require nonempty reservations")
    intervals = {role: sorted({pair for item in rows for pair in item.intervals()})
                 for role, rows in partitions.items()}
    for left, right in combinations(intervals, 2):
        # Two-pointer scan is linear in the number of reservations.
        a, b = intervals[left], intervals[right]
        i = j = 0
        while i < len(a) and j < len(b):
            low, high = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
            if low <= high:
                raise ValueError(f"Effective seed overlap {left}/{right}: {low}..{high}")
            if a[i][1] < b[j][1]:
                i += 1
            else:
                j += 1
    for field in ("initial_observation_sha256", "initial_state_sha256"):
        seen = {}
        for role, rows in (identities or {}).items():
            for row in rows:
                value = row.get(field)
                if value:
                    prior = seen.setdefault(value, role)
                    if prior != role:
                        raise ValueError(f"{field} overlap {prior}/{role}: {value}")
    return intervals


def scene_identity(environment, observation):
    sim = environment.env.sim
    fields = ("px", "py", "vx", "vy", "gx", "gy", "theta", "radius", "v_pref")
    agents = [[float(getattr(agent, key)) for key in fields] for agent in (sim.robot, *sim.humans)]
    identity = {"scenario_case": environment.start_case, "effective_seed": int(sim.rand_seed),
            "initial_state_sha256": state_digest(agents[0], agents[1:]),
            "initial_observation_sha256": hashlib.sha256(np.asarray(observation, dtype="<f4").tobytes()).hexdigest()}
    if getattr(environment, "environment_profile", "H10") != "H10":
        identity["environment_contract"] = environment.environment_contract
    return identity


class PanelRegistry:
    """Explicit train/development admission, with sealed later scientific roles."""
    def __init__(self, partitions):
        self.partitions = {role: tuple(blocks) for role, blocks in partitions.items()}
        if set(self.partitions) - set(ROLES):
            raise ValueError("Unknown panel role")
        if self.partitions.get("final"):
            raise PermissionError("Final panel cannot be registered for Phase 1")
        for role, blocks in self.partitions.items():
            phase = "train" if role == "train" else "val"
            for r in blocks:
                if (r.phase != phase or r.case_size != CASE_SIZES[phase] or r.workers != 1
                        or not 0 <= r.start_case < r.start_case + r.resets <= r.case_size):
                    raise ValueError(f"Invalid or wrapping panel reservation: {role}")
        self.intervals = check_isolation(self.partitions)
        for role, blocks in self.partitions.items():
            spans = sorted(span for block in blocks for span in block.intervals())
            if any(left[1] >= right[0] for left, right in zip(spans, spans[1:])):
                raise ValueError(f"Overlapping reservations within panel: {role}")
        self.identities = {}
        self.owners = {}

    def authorize(self, role, seed, start, count):
        if role not in {"train", "development"}:
            raise PermissionError(f"Panel unavailable for execution: {role}")
        if type(count) is not int or count < 1:
            raise ValueError("Panel count must be positive")
        if not any(r.seed == seed and r.start_case <= start and start + count <= r.start_case + r.resets
                   for r in self.partitions.get(role, ())):
            raise ValueError(f"Unreserved scenario request: {role}")

    def observe(self, role, environment, observation, *, identities=None):
        row = scene_identity(environment, observation) if identities is None else identities
        sim = environment.env.sim
        expected_phase = "train" if role == "train" else "val"
        self.authorize(role, sim.thisSeed, row["scenario_case"], 1)
        if sim.phase != expected_phase or row["effective_seed"] != OFFSETS[expected_phase] + sim.thisSeed + row["scenario_case"]:
            raise ValueError("Observed scenario seed differs from the reservation")
        self.remember(role, row)
        return row

    def remember(self, role, row):
        phase = "train" if role == "train" else "val"
        seed = row["effective_seed"] - OFFSETS[phase] - row["scenario_case"]
        self.authorize(role, seed, row["scenario_case"], 1)
        seed_key = (role, row["effective_seed"])
        if self.identities.get(seed_key, row) != row:
            raise ValueError("Scenario identity changed for an effective seed")
        hash_keys = [(kind, row[kind]) for kind in ("initial_observation_sha256", "initial_state_sha256")]
        if any(self.owners.get(key, role) != role for key in hash_keys):
            raise ValueError("Initial state or observation overlaps roles")
        self.owners.update(dict.fromkeys(hash_keys, role))
        self.identities[seed_key] = dict(row)

    def document(self):
        return {"version": 1, "roles": {
            role: {"state": "enabled" if role in {"train", "development"} and self.partitions.get(role) else "sealed",
                   "reservations": [asdict(r) for r in self.partitions.get(role, ())],
                   "effective_intervals": self.intervals.get(role, []),
                   "observed": [value for (record_role, _), value in sorted(self.identities.items())
                                if record_role == role]}
            for role in ROLES}}


def study_panels(registry, contract, config):
    """Validate a pinned study registry and select exactly one pair of reservations."""
    if registry["version"] != 1:
        raise ValueError("Unsupported study scenario registry")
    blocks = registry["blocks"]
    spans = []
    for block, entry in blocks.items():
        role = entry["role"]
        if role not in {"train", "development"}:
            raise ValueError("Only training and development blocks may be opened")
        reservation = Reservation(**entry["reservation"])
        panel = PanelRegistry({role: [reservation]})
        spans.extend((start, stop, block) for start, stop in panel.intervals[role])
        members = entry.get("matched_members", [])
        if len(set(members)) != len(members) or (members and role != "train"):
            raise ValueError("Invalid matched scenario block")
    for left, right in combinations(spans, 2):
        if left[2] != right[2] and max(left[0], right[0]) <= min(left[1], right[1]):
            raise ValueError(f"Unintended effective scenario overlap: {left[2]} / {right[2]}")
    for start, stop in registry["historical_intervals"]:
        if not 0 <= start <= stop <= MAX_SEED:
            raise ValueError("Invalid historical effective seed interval")
        if any(max(start, a) <= min(stop, b) for a, b, _ in spans):
            raise ValueError("Reserved scenarios overlap historical consumption")

    train = blocks[contract["outer_replicate_id"]]
    development = blocks[contract["development_panel_id"]]
    if train["role"] != "train" or development["role"] != "development":
        raise ValueError("Scenario reservation role mismatch")
    members = train.get("matched_members", [])
    if members and contract["member_id"] not in members:
        raise ValueError("Run is not an explicitly matched member of the training block")
    if not members and contract["member_id"] != contract["outer_replicate_id"]:
        raise ValueError("Independent block cannot be reused by an undeclared member")
    seeds = [contract["network_seed"], contract["learner_seed"], train["reservation"]["seed"]]
    if any(type(seed) is not int or not 0 <= seed <= MAX_SEED for seed in seeds):
        raise ValueError("Invalid network, learner or environment seed")
    if len(set(seeds)) != 3 or seeds[0] != config.seed:
        raise ValueError("Network, learner and environment seed declarations disagree")
    training = Reservation(**train["reservation"])
    validation = Reservation(**development["reservation"])
    if (training.resets != config.steps + 1
            or (validation.seed, validation.start_case, validation.resets) != (
                config.validation_seed, config.validation_start_case, config.validation_episodes,
            )):
        raise ValueError("Configured horizon or development panel differs from the reserved block")
    panels = PanelRegistry({"train": [training], "development": [validation]})
    for field in ("initial_observation_sha256", "initial_state_sha256"):
        panels.owners.update({(field, value): "historical" for value in registry.get(field, [])})
    return panels

