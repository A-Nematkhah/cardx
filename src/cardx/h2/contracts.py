"""H2 immutable contracts — offline-safe; no simulator or SB3 imports."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Mapping, Optional, Sequence


H = 300_000
BLOCK = 50_000
GRID = (50_000, 100_000, 150_000, 200_000, 250_000, 300_000)
LEARNING_STARTS = 100
DEV_EPISODES = 20
VERIFY_EPISODES = 100
TASK_A_MIN_CLEAN = 9
TASK_A_MAX_UNSAFE = 2
TASK_B_MIN_CLEAN = 9
TASK_B_MAX_UNSAFE = 3
TASK_B_CONSECUTIVE = 2
HARM_STOP_UNSAFE = 16
VERIFY_MIN_CLEAN = 56
VERIFY_MAX_UNSAFE = 4
DEFAULT_SHARED_RATIO = 0.5
EXPECTED_DONOR_DIGEST = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
EXPECTED_DONOR_PATH = "runs/rq2/scout/attempt-fresh-postfrq/transitions"


class ReplayRegime(str, Enum):
    ISOLATED_REPLAY = "ISOLATED_REPLAY"
    FROZEN_SHARED_REPLAY = "FROZEN_SHARED_REPLAY"
    IN_SEARCH_DONOR = "IN_SEARCH_DONOR"


class Lifecycle(str, Enum):
    REGISTERED = "REGISTERED"
    ACTIVE = "ACTIVE"
    EVALUATION_PENDING = "EVALUATION_PENDING"
    EVALUATED = "EVALUATED"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    LOCKED = "LOCKED"
    QUALIFIED = "QUALIFIED"
    ABSTAINED = "ABSTAINED"
    RECOVERY = "RECOVERY"
    FAILED = "FAILED"


class TaskMode(str, Enum):
    A_BEST_FEASIBLE_AT_H = "A_BEST_FEASIBLE_AT_H"
    B_FIRST_SATISFACTORY = "B_FIRST_SATISFACTORY"
    C_BUDGET_CONSTRAINED = "C_BUDGET_CONSTRAINED"


class DonorMode(str, Enum):
    EXISTING_FROZEN = "EXISTING_FROZEN"
    IN_SEARCH = "IN_SEARCH"
    NONE = "NONE"


class DonorSelectionPolicy(str, Enum):
    EXPLICIT = "EXPLICIT"
    PRECOMMITTED_ORDINAL = "PRECOMMITTED_ORDINAL"
    SEEDED_RANDOM = "SEEDED_RANDOM"


ASTRA_POLICIES = (
    "A",
    "B",
    "C",
    "D",
    "D_no_probe",
    "RR19",
    "U3",
)

SHARED_POLICIES = (
    "SHARED_PPT_V1",
    "SHARED_PPT_NO_PROBE_V1",
    "SHARED_UNIFORM_FULL",
    "SHARED_THIN_3_V1",
    "SHARED_THIN_3_SMOKE_V1",
)

ALL_POLICIES = ASTRA_POLICIES + SHARED_POLICIES

# Scientific-reference Thin-3 milestones (engineering baseline; NOT scientifically qualified).
THIN3_SCREEN = 50_000
THIN3_PROMOTE = 100_000
THIN3_FULL = H
THIN3_MAX_NOMINAL_TRAIN = 450_000  # 3*50k + 2*50k + 1*200k

# Separately versioned engineering-smoke milestones — do not mutate production GRID/BLOCK/H.
THIN3_SMOKE_SCREEN = 500
THIN3_SMOKE_PROMOTE = 1_000
THIN3_SMOKE_FULL = 2_000
THIN3_SMOKE_MAX_NOMINAL_TRAIN = 3_500  # 3*500 + 2*500 + 1*1000

POLICY_MILESTONES = {
    "SHARED_THIN_3_V1": {
        "screen": THIN3_SCREEN,
        "promote": THIN3_PROMOTE,
        "full": THIN3_FULL,
        "max_nominal_train": THIN3_MAX_NOMINAL_TRAIN,
        "scientific_qualification": "NOT_CLAIMED",
        "profile": "scientific_reference",
    },
    "SHARED_THIN_3_SMOKE_V1": {
        "screen": THIN3_SMOKE_SCREEN,
        "promote": THIN3_SMOKE_PROMOTE,
        "full": THIN3_SMOKE_FULL,
        "max_nominal_train": THIN3_SMOKE_MAX_NOMINAL_TRAIN,
        "scientific_qualification": "NOT_CLAIMED",
        "profile": "engineering_smoke_only",
    },
}


def priority_key(clean: int, unsafe: int, ordinal: int) -> tuple:
    """Astra lexicographic priority (minimize)."""
    return (
        1 if unsafe > TASK_A_MAX_UNSAFE else 0,
        max(0, unsafe - TASK_A_MAX_UNSAFE),
        -int(clean),
        int(unsafe),
        int(ordinal),
    )


def feasible_task_a(clean: int, unsafe: int) -> bool:
    return int(clean) >= TASK_A_MIN_CLEAN and int(unsafe) <= TASK_A_MAX_UNSAFE


def reference_feasible_set_recall(
    *,
    reference_feasible_ids: Sequence[str],
    retained_and_evaluated_at_h: Sequence[str],
) -> float:
    """Recall of reference-horizon feasible candidates that were retained and evaluated at H.

    Denominator: feasible candidates in the complete reference panel.
    Numerator: those among them that the scheduler actually retained to H with a valid look.
    Distinct from (a) whether the selected policy is feasible, (b) winner retention,
    (c) whether a checkpoint file still exists on disk after exclusion from the search.
    """
    ref = {str(x) for x in reference_feasible_ids}
    if not ref:
        return float("nan")
    kept = {str(x) for x in retained_and_evaluated_at_h}
    return len(ref & kept) / len(ref)


def feasible_task_b(clean: int, unsafe: int) -> bool:
    return int(clean) >= TASK_B_MIN_CLEAN and int(unsafe) <= TASK_B_MAX_UNSAFE


def gradients_for_committed(t: int) -> int:
    return max(0, int(t) - LEARNING_STARTS)


@dataclass(frozen=True)
class Observation:
    candidate_id: str
    t: int
    clean: int
    unsafe: int
    seconds_train: float = 0.0
    event: str = "ok"

    @property
    def priority(self) -> tuple:
        raise RuntimeError("priority requires ordinal; use priority_key")


@dataclass(frozen=True)
class ArmSpec:
    candidate_id: str
    reward_id: str
    reward_sha256: str
    lineage: str
    ordinal: int
    network_seed: int
    learner_seed: int
    train_env_seed: int
    regime: ReplayRegime = ReplayRegime.ISOLATED_REPLAY
    shared_ratio: float = 0.0
    donor_digest: Optional[str] = None
    is_donor: bool = False


@dataclass(frozen=True)
class DonorProvenance:
    mode: DonorMode
    selection_policy: DonorSelectionPolicy
    selected_candidate_id: Optional[str]
    selection_seed: Optional[int]
    pool_digest: str
    available_information: str
    donor_digest: Optional[str]
    donor_path: Optional[str]
    donor_horizon: int = H
    sealed: bool = False
    selection_notes: str = ""


@dataclass
class SearchCostLedger:
    donor_train: int = 0
    recipient_train: int = 0
    protected_probe_train: int = 0
    evaluation_episodes: int = 0
    evaluation_interactions: int = 0
    verification_episodes: int = 0
    gradient_updates: int = 0
    checkpoint_persist_ops: int = 0
    restore_ops: int = 0
    reconstruction_interactions: int = 0
    failed_attempt_interactions: int = 0
    scheduler_overhead_seconds: float = 0.0
    cpu_seconds: float = 0.0
    active_wall_seconds: float = 0.0
    peak_ram_bytes: int = 0
    disk_bytes: int = 0

    @property
    def total_train(self) -> int:
        return int(self.donor_train) + int(self.recipient_train) + int(self.protected_probe_train)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["total_train"] = self.total_train
        return d


def planned_shared_ppt_cost(
    *,
    n_total: int = 6,
    n_donor: int = 1,
    n_recipients: int = 5,
    donor_horizon: int = H,
    initial_fidelity: int = 50_000,
    second_fidelity: int = 100_000,
    final_fidelity: int = H,
    n_promoted_to_second: int = 3,
    n_finalists: int = 2,
    probe: bool = True,
    donor_in_pool: bool = True,
) -> dict[str, Any]:
    """Exact planned schedule arithmetic (not measured savings)."""
    if n_recipients != n_total - (n_donor if donor_in_pool else 0) and donor_in_pool:
        # allow explicit overrides but record inconsistency
        pass
    donor = int(donor_horizon) if donor_in_pool or n_donor else 0
    stage1 = n_recipients * initial_fidelity
    # advance (n_promoted_to_second) from initial to second
    stage2 = n_promoted_to_second * (second_fidelity - initial_fidelity)
    # finalists from second to final
    stage3 = n_finalists * (final_fidelity - second_fidelity)
    total = donor + stage1 + stage2 + stage3
    uniform = n_total * final_fidelity if donor_in_pool else (n_recipients * final_fidelity + donor)
    return {
        "donor_train": donor,
        "recipient_initial": stage1,
        "recipient_to_second": stage2,
        "recipient_to_final": stage3,
        "total_committed_train": total,
        "uniform_full_train": uniform,
        "nominal_reduction": (uniform - total) / uniform if uniform else None,
        "probe_included": probe,
        "n_promoted_to_second": n_promoted_to_second,
        "n_finalists": n_finalists,
        "note": "Planned schedule costs only; not measured scientific savings.",
    }


REFERENCE_SHARED_PPT_6 = planned_shared_ppt_cost(
    n_total=6,
    n_donor=1,
    n_recipients=5,
    n_promoted_to_second=3,
    n_finalists=2,
    probe=True,
)
REFERENCE_SHARED_PPT_6_NO_PROBE = planned_shared_ppt_cost(
    n_total=6,
    n_donor=1,
    n_recipients=5,
    n_promoted_to_second=2,
    n_finalists=2,
    probe=False,
)
REFERENCE_ASTRA_4_UNIFORM = {"K": 4, "total_committed_train": 4 * H, "blocks": 24}
REFERENCE_ASTRA_4_D = {"K": 4, "total_committed_train": 950_000, "blocks": 19}
REFERENCE_ASTRA_4_D_NO_PROBE = {"K": 4, "total_committed_train": 900_000, "blocks": 18}


def planned_shared_thin_3_cost(
    *,
    n_recipients: int = 3,
    screen: int = THIN3_SCREEN,
    promote: int = THIN3_PROMOTE,
    full: int = THIN3_FULL,
    n_promoted: int = 2,
    n_finalists: int = 1,
) -> dict[str, Any]:
    """Planned Thin-3 schedule arithmetic (not measured savings; not scientifically qualified)."""
    stage1 = n_recipients * screen
    stage2 = n_promoted * (promote - screen)
    stage3 = n_finalists * (full - promote)
    total = stage1 + stage2 + stage3
    return {
        "recipient_screen": stage1,
        "recipient_promote": stage2,
        "recipient_full": stage3,
        "total_committed_train": total,
        "n_recipients": n_recipients,
        "n_promoted": n_promoted,
        "n_finalists": n_finalists,
        "scientific_qualification": "NOT_CLAIMED",
        "note": "Planned Thin-3 costs only; not measured scientific savings.",
    }


REFERENCE_SHARED_THIN_3 = planned_shared_thin_3_cost()
REFERENCE_SHARED_THIN_3_SMOKE = planned_shared_thin_3_cost(
    screen=THIN3_SMOKE_SCREEN,
    promote=THIN3_SMOKE_PROMOTE,
    full=THIN3_SMOKE_FULL,
)


@dataclass
class ArmRuntime:
    spec: ArmSpec
    lifecycle: Lifecycle = Lifecycle.REGISTERED
    age: int = 0
    looks: dict[int, Observation] = field(default_factory=dict)
    probe_due: bool = False
    paused: bool = False
    closed: bool = False
    close_reason: str = ""
    regime: ReplayRegime = ReplayRegime.ISOLATED_REPLAY
    donor_digest: Optional[str] = None

    def visible_look(self, t: int) -> Optional[Observation]:
        return self.looks.get(int(t))


@dataclass
class SearchState:
    search_id: str
    task: TaskMode
    policy: str
    ordinals: Sequence[str]
    arms: dict[str, ArmRuntime]
    donor: Optional[DonorProvenance] = None
    cost: SearchCostLedger = field(default_factory=SearchCostLedger)
    revision: int = 0
    stopped: bool = False
    stop_reason: str = ""
    selected: Optional[str] = None
    abstained: bool = False
    live_execution_enabled: bool = False
    decisions: list[dict] = field(default_factory=list)
    horizon: int = H
    verification_passed: Optional[bool] = None
    verification_clean: Optional[int] = None
    verification_unsafe: Optional[int] = None

    def ordered(self, ids: Optional[Sequence[str]] = None) -> list[str]:
        pool = list(ids) if ids is not None else list(self.ordinals)
        rank = {cid: i for i, cid in enumerate(self.ordinals)}
        return sorted(pool, key=lambda c: rank[c])
