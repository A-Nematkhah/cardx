"""Append-only physical waste tracking and dual-ceiling helpers for H1.

Physical attempted consumption must not be reconciled downward to committed
scientific progress. Waste remains charged against the absolute physical ceiling.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter, process_time
from typing import Any, Mapping

from cardx.resources import BUCKETS, BudgetExceeded, _counts
from cardx.transitions import write_json


H1_SCIENTIFIC_INTERACTIONS = {
    "train_probe": 300_000,
    "development": 24_000,
    "reconstruction": 2_000,
}
H1_BLOCK2_PHYSICAL_INTERACTIONS = {
    "train_probe": 302_000,
    "development": 24_000,
    "reconstruction": 2_000,
}
H1_BLOCK2_WASTE_ALLOWANCE = 2_000
H1_BLOCK2_SCIENTIFIC_HORIZON = 300_000
H1_BLOCK2_PHYSICAL_CEILING = 302_000
# Reward C exploratory transfer (authorized ceilings; development headroom 36k/arm).
H1_REWARD_C_PHYSICAL_INTERACTIONS = {
    "train_probe": 302_000,
    "development": 36_000,
    "reconstruction": 2_000,
}
H1_REWARD_C_WASTE_ALLOWANCE = 2_000
H1_REWARD_C_SCIENTIFIC_HORIZON = 300_000
H1_REWARD_C_PHYSICAL_CEILING = 302_000
H1_REWARD_C_BLOCK_ID = "h1-reward-c-transfer-v0"


class PhysicalWasteLedger:
    """Durable waste records that remain chargeable after interrupted segments."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.path = self.root / "physical_waste.jsonl"

    def _rows(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def record(self, *, attempt_id: str, used: Mapping[str, int], reason: str, metadata: Mapping[str, Any] | None = None):
        used = _counts(used)
        if min(used.values()) < 0 or sum(used.values()) < 1:
            raise ValueError("Waste record requires positive physical consumption")
        self.root.mkdir(parents=True, exist_ok=True)
        event = {
            "kind": "physical_waste",
            "attempt_id": attempt_id,
            "used": used,
            "reason": reason,
            "metadata": dict(metadata or {}),
        }
        with self.path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(event, allow_nan=False, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        return event

    def totals(self) -> dict[str, int]:
        totals = {key: 0 for key in BUCKETS}
        for row in self._rows():
            for key, value in _counts(row["used"]).items():
                totals[key] += value
        return totals


def physical_attempted_with_waste(journal_attempted: Mapping[str, int], waste_totals: Mapping[str, int]) -> dict[str, int]:
    """Combine journal used totals with explicit waste charges (monotonic)."""
    return {key: int(journal_attempted.get(key, 0)) + int(waste_totals.get(key, 0)) for key in BUCKETS}


def assert_no_downward_physical_reconcile(before: Mapping[str, int], after: Mapping[str, int]) -> None:
    for key in BUCKETS:
        if int(after.get(key, 0)) < int(before.get(key, 0)):
            raise ValueError(f"Physical attempted {key} decreased from {before[key]} to {after[key]}")


def dual_ceiling_interactions(approval: Mapping[str, Any]) -> dict[str, int] | None:
    """Return physical journal interactions when dual ceilings are bound; else None (legacy)."""
    physical = approval.get("physical_training_ceiling")
    scientific = approval.get("scientific_committed_horizon")
    waste = approval.get("recovery_waste_allowance")
    interactions = approval.get("interactions")
    if physical is None and scientific is None and waste is None:
        return None
    block2_ok = (
        physical == H1_BLOCK2_PHYSICAL_CEILING
        and scientific == H1_BLOCK2_SCIENTIFIC_HORIZON
        and waste == H1_BLOCK2_WASTE_ALLOWANCE
        and interactions == H1_BLOCK2_PHYSICAL_INTERACTIONS
    )
    reward_c_ok = (
        physical == H1_REWARD_C_PHYSICAL_CEILING
        and scientific == H1_REWARD_C_SCIENTIFIC_HORIZON
        and waste == H1_REWARD_C_WASTE_ALLOWANCE
        and interactions == H1_REWARD_C_PHYSICAL_INTERACTIONS
    )
    if block2_ok:
        resolved = dict(H1_BLOCK2_PHYSICAL_INTERACTIONS)
    elif reward_c_ok:
        if approval.get("experimental_block_id") != H1_REWARD_C_BLOCK_ID:
            raise PermissionError("Reward C dual-ceiling requires experimental_block_id binding")
        resolved = dict(H1_REWARD_C_PHYSICAL_INTERACTIONS)
    else:
        raise PermissionError("H1 dual-ceiling contract differs from authorized values")
    if physical != scientific + waste:
        raise PermissionError("Physical ceiling must equal scientific horizon plus waste allowance")
    return resolved


def check_dual_ceiling_budget(budget: Mapping[str, Any], *, committed_step: int | None, scientific_horizon: int) -> None:
    """Enforce remaining physical capacity can finish the scientific horizon from committed_step."""
    if budget.get("unknown_reserved"):
        raise BudgetExceeded("Unsettled work requires explicit physical budget reconciliation")
    if committed_step is None:
        return
    if committed_step > scientific_horizon:
        raise BudgetExceeded("Committed training exceeds the scientific horizon")
    need = scientific_horizon - committed_step
    if int(budget["remaining"]["train_probe"]) < need:
        raise BudgetExceeded("Remaining physical training cannot finish the scientific horizon")


def uncommitted_train_delta(settlement: Mapping[str, Any]) -> int:
    used = int((settlement.get("used") or {}).get("train_probe") or 0)
    committed = int((settlement.get("committed") or {}).get("train_probe") or 0)
    if committed > used:
        raise ValueError("Settlement committed train exceeds used")
    return used - committed


@dataclass
class CheckpointCostProfiler:
    """Persist measured cumulative cost snapshots at scientific boundaries."""

    root: Path
    scientific_horizon: int = H1_BLOCK2_SCIENTIFIC_HORIZON
    rows: list[dict[str, Any]] = field(default_factory=list)
    segment_wall0: float = 0.0
    segment_cpu0: float = 0.0
    cumulative_wall_prior_segments: float = 0.0
    cumulative_cpu_prior_segments: float = 0.0
    donor_build_seconds: float = 0.0
    donor_spot_relabel_seconds: float = 0.0
    eval_wall_this_boundary: float = 0.0
    checkpoint_seconds_this_boundary: float = 0.0

    def __post_init__(self):
        self.root = Path(self.root)
        self.path = self.root / "checkpoint_cost_profile.jsonl"

    def bind_segment(self, *, prior_wall: float, prior_cpu: float):
        self.cumulative_wall_prior_segments = float(prior_wall)
        self.cumulative_cpu_prior_segments = float(prior_cpu)
        self.segment_wall0 = perf_counter()
        self.segment_cpu0 = process_time()

    def mark_donor(self, build_seconds: float, spot_relabel_seconds: float = 0.0):
        self.donor_build_seconds = float(build_seconds)
        self.donor_spot_relabel_seconds = float(spot_relabel_seconds)

    def active_wall(self) -> float:
        return self.cumulative_wall_prior_segments + (perf_counter() - self.segment_wall0)

    def active_cpu(self) -> float:
        return self.cumulative_cpu_prior_segments + (process_time() - self.segment_cpu0)

    def snapshot(
        self,
        *,
        phase: str,
        committed_step: int,
        journal_snapshot: Mapping[str, Any],
        attempt_used: Mapping[str, int] | None = None,
        attempt_committed: Mapping[str, int] | None = None,
        updates_completed: int | None = None,
        shared_meta: Mapping[str, Any] | None = None,
        peak_tree_bytes: Any = None,
        extra: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        attempted = dict(journal_snapshot.get("attempted") or {})
        committed = dict(journal_snapshot.get("committed") or {})
        if attempt_used:
            for key in BUCKETS:
                attempted[key] = int(attempted.get(key, 0)) + int(attempt_used.get(key, 0))
        if attempt_committed:
            for key in BUCKETS:
                committed[key] = int(committed.get(key, 0)) + int(attempt_committed.get(key, 0))
        wasted_train = max(0, int(attempted.get("train_probe", 0)) - int(committed.get("train_probe", 0)))
        row = {
            "phase": phase,
            "committed_train": int(committed_step),
            "physical_attempted_train": int(attempted.get("train_probe", 0)),
            "committed_train_journal": int(committed.get("train_probe", 0)),
            "wasted_train_interactions": wasted_train,
            "physical_gradient_updates": updates_completed,
            "committed_gradient_updates": None if updates_completed is None else min(updates_completed, self.scientific_horizon),
            "evaluation_interactions_attempted": int(attempted.get("development", 0)),
            "reconstruction_interactions_attempted": int(attempted.get("reconstruction", 0)),
            "active_wall_seconds": self.active_wall(),
            "active_cpu_seconds": self.active_cpu(),
            "donor_bank_build_seconds": self.donor_build_seconds,
            "donor_spot_relabel_seconds": self.donor_spot_relabel_seconds,
            "shared_sampling": dict(shared_meta or {}),
            "checkpoint_publication_seconds_this_boundary": self.checkpoint_seconds_this_boundary,
            "evaluation_wall_seconds_this_boundary": self.eval_wall_this_boundary,
            "peak_process_tree_bytes": peak_tree_bytes,
            "failed_segment_cost_note": "included_in_journal_attempted_and_prior_segment_wall_cpu",
        }
        if extra:
            row.update(dict(extra))
        self.root.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(row, allow_nan=False, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.rows.append(row)
        write_json(self.root / "checkpoint_cost_profile_latest.json", row)
        return row


def refuse_downward_settlement_edit(original_used: Mapping[str, int], proposed_used: Mapping[str, int]) -> None:
    """Production guard: settlements may not shrink physical used totals."""
    assert_no_downward_physical_reconcile(original_used, proposed_used)
