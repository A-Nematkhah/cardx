"""Authoritative search-level cost reconciliation from BudgetJournal settlements.

The smoke SEARCH_STATE.cost object under-counted because a fresh in-memory SearchState
was rebuilt on ``--continue-from restore`` and only the restore worker delta (+2000) was
applied. Journal settlements remain the source of truth.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Optional

from cardx.h2.contracts import SearchCostLedger, gradients_for_committed
from cardx.instrumentation import process_tree_rss_bytes
from cardx.resources import memory_bytes
from cardx.transitions import read_json, write_json


PURPOSE_TRAIN = frozenset({
    "h2_live_smoke",
    "h2_smoke_restore_continue",
    "h2_calibration_train",
    "recipient",
    "h1",
})
PURPOSE_RESTORE = frozenset({
    "h2_smoke_restore_continue",
    "h2_calibration_restore",
    "reconstruction",
})
PURPOSE_EVAL = frozenset({
    "h2_calibration_eval",
    "development",
    "evaluation",
})


def sample_peak_ram_bytes(current: int = 0) -> int:
    """Best-effort process-tree / working-set peak; never silently invent scientific zeros."""
    peak = int(current or 0)
    tree = process_tree_rss_bytes()
    if tree is not None:
        peak = max(peak, int(tree))
    avail, working, proc_peak = memory_bytes()
    if working is not None:
        peak = max(peak, int(working))
    if proc_peak is not None:
        peak = max(peak, int(proc_peak))
    return peak


def gradient_settlement_breakdown(journal: Mapping[str, Any]) -> dict[str, int]:
    """Separate proven-complete settlement updates from failed/interrupted charges.

    Do not treat the sum of all settlement ``updates_completed`` values as the
    committed learner trajectory: BudgetExceeded / interrupted attempts may leave
    discarded or partially overlapping work relative to final checkpoints.
    """
    complete = 0
    failed_completed = 0
    interrupted_upper = 0
    for row in dict(journal.get("settlements") or {}).values():
        uc = int(row.get("updates_completed") or row.get("updates_started") or 0)
        if row.get("status") == "complete":
            complete += uc
        else:
            failed_completed += uc
        if row.get("updates_upper") is not None:
            interrupted_upper += int(row["updates_upper"])
    return {
        "complete_settlement_updates": complete,
        "failed_settlement_updates_completed": failed_completed,
        "interrupted_updates_upper": interrupted_upper,
        "attempted_settlement_updates_sum": complete + failed_completed,
        "conservative_attempted_upper_bound": complete + failed_completed + interrupted_upper,
    }


def ledger_from_journal_snapshot(
    journal: Mapping[str, Any],
    *,
    restore_ops: int = 0,
    checkpoint_persist_ops: int = 0,
    evaluation_episodes: int = 0,
    donor_train: int = 0,
) -> SearchCostLedger:
    """Build a complete SearchCostLedger from BudgetJournal.snapshot()-shaped data.

    Uses settlement ``used`` / ``updates_completed`` / wall / cpu / peak_working_set_bytes.
    Does not double-count nested restore_worker receipts when settlements already include them.
    """
    settlements = dict(journal.get("settlements") or {})
    attempted = dict(journal.get("attempted") or {})
    committed = dict(journal.get("committed") or {})

    recipient_train = int(committed.get("train_probe") or attempted.get("train_probe") or 0)
    reconstruction = int(committed.get("reconstruction") or attempted.get("reconstruction") or 0)
    evaluation_interactions = int(committed.get("development") or attempted.get("development") or 0)

    # Proven complete-settlement gradient charges only (not final-ckpt truth by itself).
    # Failed/interrupted settlement update counters must not be summed in as committed.
    breakdown = gradient_settlement_breakdown(journal)
    gradient_updates = int(breakdown["complete_settlement_updates"])
    wall = 0.0
    cpu = 0.0
    peak = 0
    inferred_restores = 0
    for row in settlements.values():
        wall += float(row.get("wall_seconds") or 0.0)
        if row.get("cpu_seconds") is not None:
            cpu += float(row["cpu_seconds"])
        peak = max(peak, int(row.get("peak_working_set_bytes") or 0))
        aid = str(row.get("attempt_id") or "")
        purpose = str((row.get("metadata") or {}).get("purpose") or "")
        if aid.startswith("restore-") or purpose in PURPOSE_RESTORE:
            inferred_restores += 1

    # Prefer explicit restore_ops argument when provided (durable registry), else infer.
    restores = int(restore_ops) if restore_ops else inferred_restores

    return SearchCostLedger(
        donor_train=int(donor_train),
        recipient_train=recipient_train,
        protected_probe_train=0,
        evaluation_episodes=int(evaluation_episodes),
        evaluation_interactions=evaluation_interactions,
        verification_episodes=0,
        gradient_updates=gradient_updates,
        checkpoint_persist_ops=int(checkpoint_persist_ops),
        restore_ops=restores,
        reconstruction_interactions=reconstruction,
        failed_attempt_interactions=int((journal.get("failed_subset") or {}).get("train_probe") or 0),
        scheduler_overhead_seconds=0.0,
        cpu_seconds=cpu,
        active_wall_seconds=wall,
        peak_ram_bytes=peak,
        disk_bytes=0,
    )


def apply_train_delta(
    ledger: SearchCostLedger,
    *,
    train_delta: int,
    updates_delta: int,
    reconstruction_delta: int = 0,
    wall_delta: float = 0.0,
    cpu_delta: float = 0.0,
    peak_ram_bytes: int = 0,
    checkpoints: int = 0,
) -> SearchCostLedger:
    ledger.recipient_train += max(0, int(train_delta))
    ledger.gradient_updates += max(0, int(updates_delta))
    ledger.reconstruction_interactions += max(0, int(reconstruction_delta))
    ledger.active_wall_seconds += max(0.0, float(wall_delta))
    ledger.cpu_seconds += max(0.0, float(cpu_delta))
    ledger.peak_ram_bytes = max(int(ledger.peak_ram_bytes or 0), int(peak_ram_bytes or 0), sample_peak_ram_bytes())
    ledger.checkpoint_persist_ops += max(0, int(checkpoints))
    return ledger


def apply_eval_delta(
    ledger: SearchCostLedger,
    *,
    episodes: int,
    interactions: int,
    wall_delta: float = 0.0,
    cpu_delta: float = 0.0,
    peak_ram_bytes: int = 0,
) -> SearchCostLedger:
    ledger.evaluation_episodes += max(0, int(episodes))
    ledger.evaluation_interactions += max(0, int(interactions))
    ledger.active_wall_seconds += max(0.0, float(wall_delta))
    ledger.cpu_seconds += max(0.0, float(cpu_delta))
    ledger.peak_ram_bytes = max(int(ledger.peak_ram_bytes or 0), int(peak_ram_bytes or 0), sample_peak_ram_bytes())
    return ledger


def persist_ledger(path: Path | str, ledger: SearchCostLedger, *, extra: Optional[dict] = None) -> None:
    payload = {"cost": ledger.as_dict(), "authority": "SearchCostLedger"}
    if extra:
        payload.update(extra)
    write_json(Path(path), payload)


def load_ledger(path: Path | str) -> SearchCostLedger:
    raw = read_json(Path(path))
    cost = raw.get("cost") if isinstance(raw.get("cost"), dict) else raw
    known = {f.name for f in SearchCostLedger.__dataclass_fields__.values()}  # type: ignore[attr-defined]
    return SearchCostLedger(**{k: cost[k] for k in known if k in cost})


def reconcile_smoke_resource_report(
    original: Mapping[str, Any],
    *,
    search_state: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Offline correction for the live smoke RESOURCE_RECONCILIATION.json.

    Preserves the original document; returns a corrected sibling payload.
    """
    journal = deepcopy(dict(original.get("journal") or {}))
    settlements = journal.get("settlements") or {}
    # Count checkpoints from complete train settlements (each train segment published ≥1 ckpt).
    checkpoint_ops = sum(
        1 for k, row in settlements.items()
        if row.get("status") == "complete" and int((row.get("committed") or {}).get("train_probe") or 0) > 0
    )
    # Smoke published every 1000 steps: estimate from committed train / 1000.
    committed_train = int((journal.get("committed") or {}).get("train_probe") or 0)
    checkpoint_ops = max(checkpoint_ops, committed_train // 1000)

    restore_ops = 0
    if search_state is not None:
        restore_ops = int((search_state.get("cost") or {}).get("restore_ops") or 0)
    if not restore_ops:
        restore_ops = sum(1 for k in settlements if str(k).startswith("restore-"))

    corrected_ledger = ledger_from_journal_snapshot(
        journal,
        restore_ops=restore_ops,
        checkpoint_persist_ops=checkpoint_ops,
        evaluation_episodes=0,
        donor_train=0,
    )
    # Authoritative model-update cross-check from settlements (already used).
    planned = (
        gradients_for_committed(4000)
        + gradients_for_committed(4000)
        + gradients_for_committed(2000)
    )
    stale = dict((original.get("search_cost") or {}).get("cost") or {})
    diagnosis = {
        "classification": "STALE_IN_MEMORY_SEARCHSTATE_SNAPSHOT",
        "root_cause": (
            "Parent finish path rebuilt a fresh SearchState on --continue-from restore; "
            "only the restore-worker train delta (+2000) and restore_ops were applied. "
            "BudgetJournal settlements remained complete and authoritative."
        ),
        "stale_search_cost": stale,
        "authoritative_journal_committed_train": corrected_ledger.recipient_train,
        "authoritative_journal_gradient_updates": corrected_ledger.gradient_updates,
        "authoritative_journal_reconstruction": corrected_ledger.reconstruction_interactions,
        "peak_rss_parent_field_was_zero": int(original.get("peak_rss_bytes") or 0) == 0,
        "peak_rss_fix": (
            "SmokeWallGuard.peak_rss stayed 0 on the continue-from-restore finish path "
            "(no parent training samples). Settlement peak_working_set_bytes remain authoritative."
        ),
        "authoritative_peak_ram_bytes": corrected_ledger.peak_ram_bytes,
        "double_count_risk": "avoided_by_using_journal_settlements_only",
        "planned_gradient_updates": planned,
        "gradient_match_planned": corrected_ledger.gradient_updates == planned,
    }
    corrected = deepcopy(dict(original))
    corrected["search_cost"] = {
        "search_id": (original.get("search_cost") or {}).get("search_id"),
        "cost": corrected_ledger.as_dict(),
        "live_execution_enabled": (original.get("search_cost") or {}).get("live_execution_enabled"),
        "stopped": (original.get("search_cost") or {}).get("stopped"),
        "stop_reason": (original.get("search_cost") or {}).get("stop_reason"),
        "authority": "BudgetJournal.settlements",
        "correction": "OFFLINE_RECONCILED_FROM_JOURNAL",
    }
    corrected["peak_rss_bytes"] = corrected_ledger.peak_ram_bytes
    corrected["peak_rss_authority"] = "max(settlement.peak_working_set_bytes)"
    corrected["accounting_diagnosis"] = diagnosis
    corrected["original_search_cost_preserved_in"] = (
        "handover/phase_h1_h2_live_engineering_qualification/RESOURCE_RECONCILIATION.json"
    )
    return corrected


def candidate_cost_breakdown(journal: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Per-attempt costs; search total is the sum without double-counting."""
    out = {}
    for key, row in (journal.get("settlements") or {}).items():
        out[key] = {
            "train_probe_committed": int((row.get("committed") or {}).get("train_probe") or 0),
            "reconstruction_committed": int((row.get("committed") or {}).get("reconstruction") or 0),
            "development_committed": int((row.get("committed") or {}).get("development") or 0),
            "updates_completed": int(row.get("updates_completed") or 0),
            "wall_seconds": float(row.get("wall_seconds") or 0.0),
            "cpu_seconds": row.get("cpu_seconds"),
            "peak_working_set_bytes": int(row.get("peak_working_set_bytes") or 0),
        }
    return out
