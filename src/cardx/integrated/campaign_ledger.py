"""Persistent cumulative campaign resource accounting across process restarts."""
from __future__ import annotations

import json
from hashlib import sha256
from math import isfinite
from pathlib import Path
from typing import Any, Mapping

from cardx.h5.contracts import H5Error
from cardx.resources import AuthorizationLedger, BudgetExceeded, BudgetJournal
from cardx.transitions import write_json, writer_lock

LEDGER_NAME = "campaign_resource_ledger.json"
PEAK_KEYS = frozenset({"peak_process_tree_rss_bytes", "additional_disk_bytes"})
DURATION_KEYS = frozenset({"wall_seconds", "cpu_seconds", "elapsed_seconds"})
PHYSICAL_KEYS = ("physical_training_interactions", "physical_evaluation_steps", "reconstruction_interactions")

CAMPAIGN_KEYS = (
    "committed_training",
    "physical_training_interactions",
    "attempted_gradient_updates",
    "development_episodes",
    "verification_episodes",
    "physical_evaluation_steps",
    "charged_evaluation_interactions",
    "reconstruction_interactions",
    "total_physical_interactions",
    "wall_seconds",
    "cpu_seconds",
    "elapsed_seconds",
    "peak_process_tree_rss_bytes",
    "additional_disk_bytes",
    "provider_calls",
)

# Always enforced; ceiling 0 means zero allowance (not unlimited).
ZERO_MEANS_FORBIDDEN = frozenset({"provider_calls"})

MANDATORY_CEILING_KEYS = (
    "committed_training",
    "physical_training_interactions",
    "attempted_gradient_updates",
    "development_episodes",
    "verification_episodes",
    "charged_evaluation_interactions",
    "reconstruction_interactions",
    "total_physical_interactions",
    "wall_seconds",
    "cpu_seconds",
    "elapsed_seconds",
    "peak_process_tree_rss_bytes",
    "additional_disk_bytes",
    "provider_calls",
)


def _empty() -> dict[str, float | int]:
    return {k: 0 for k in CAMPAIGN_KEYS}


def ledger_path(run_root: Path) -> Path:
    return Path(run_root) / LEDGER_NAME


def load_campaign_ledger(run_root: Path) -> dict[str, Any]:
    path = ledger_path(run_root)
    if not path.is_file():
        return {"version": 1, "totals": _empty(), "events": [], "settled_attempt_ids": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    totals = _empty()
    totals.update({k: data.get("totals", {}).get(k, 0) for k in CAMPAIGN_KEYS})
    return {
        "version": 1,
        "totals": totals,
        "events": list(data.get("events") or []),
        "settled_attempt_ids": list(data.get("settled_attempt_ids") or []),
    }


def save_campaign_ledger(run_root: Path, ledger: Mapping[str, Any]) -> Path:
    path = ledger_path(run_root)
    write_json(path, dict(ledger))
    return path


def _require_number(value: Any, *, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise H5Error(f"campaign ceiling {key} must be a number")
    if not isfinite(value):
        raise H5Error(f"campaign ceiling {key} must be finite")
    return float(value)


def ceilings_from_authorization(auth: Mapping[str, Any]) -> dict[str, float]:
    """Flatten nested proposal ceilings into ledger keys; require mandatory fields."""
    limits = dict(auth.get("interaction_limits") or {})
    nested = dict(auth.get("ceilings") or {})

    def pick(*names: str, default: Any = None) -> Any:
        for name in names:
            if name in auth and auth[name] is not None:
                return auth[name]
            if name in nested and nested[name] is not None:
                return nested[name]
        return default

    nested_dev = nested.get("development_interactions")
    if nested_dev is None:
        nested_dev = nested.get("development_interactions_conservative")
    nested_ver = nested.get("independent_verification_interactions_conservative")
    if nested_ver is None:
        nested_ver = nested.get("independent_verification_interactions")
    if auth.get("charged_evaluation_interaction_ceiling") is not None:
        charged = auth.get("charged_evaluation_interaction_ceiling")
    elif nested_dev is not None and nested_ver is not None:
        charged = _require_number(nested_dev, key="development") + _require_number(nested_ver, key="verification")
    elif limits.get("development") is not None:
        charged = limits.get("development")
    else:
        charged = nested_dev

    raw = {
        "committed_training": pick("committed_training_ceiling", "committed_training"),
        "physical_training_interactions": pick(
            "physical_training_ceiling", "physical_training", default=limits.get("train_probe")
        ),
        "attempted_gradient_updates": pick(
            "attempted_gradient_update_ceiling", "attempted_gradient_updates"
        ),
        "development_episodes": pick("development_episode_ceiling", "development_episodes"),
        "verification_episodes": pick("verification_episode_ceiling", "independent_verification_episodes"),
        "charged_evaluation_interactions": charged,
        "reconstruction_interactions": pick(
            "reconstruction_ceiling", "reconstruction", default=limits.get("reconstruction")
        ),
        "total_physical_interactions": pick(
            "total_physical_interaction_ceiling", "total_physical_interactions"
        ),
        "wall_seconds": pick("wall_ceiling_seconds", "active_wall_seconds"),
        "cpu_seconds": pick("cpu_ceiling_seconds", "cpu_seconds"),
        "elapsed_seconds": pick("elapsed_ceiling_seconds", "total_elapsed_seconds"),
        "peak_process_tree_rss_bytes": pick(
            "peak_process_tree_ram_bytes", "process_tree_rss_bytes"
        ),
        "additional_disk_bytes": pick("max_additional_disk_bytes", "additional_disk_footprint"),
        "provider_calls": pick("provider_calls", default=0),
    }
    if raw["total_physical_interactions"] is None:
        parts = [
            raw.get("physical_training_interactions"),
            raw.get("charged_evaluation_interactions"),
            raw.get("reconstruction_interactions"),
        ]
        if all(p is not None for p in parts):
            raw["total_physical_interactions"] = sum(
                _require_number(part, key="total_physical_interactions") for part in parts
            )
    missing = [k for k in MANDATORY_CEILING_KEYS if raw.get(k) is None]
    if missing:
        raise H5Error(f"authorization missing mandatory campaign ceilings: {missing}")
    out = {k: _require_number(raw[k], key=k) for k in MANDATORY_CEILING_KEYS}
    for k, v in out.items():
        if v < 0:
            raise H5Error(f"campaign ceiling {k} cannot be negative")
        if k not in DURATION_KEYS and not v.is_integer():
            raise H5Error(f"campaign ceiling {k} must be integral")
        if k in ZERO_MEANS_FORBIDDEN:
            continue
        if k in (
            "committed_training",
            "physical_training_interactions",
            "attempted_gradient_updates",
            "development_episodes",
            "verification_episodes",
            "charged_evaluation_interactions",
            "reconstruction_interactions",
            "total_physical_interactions",
            "wall_seconds",
            "cpu_seconds",
            "elapsed_seconds",
            "peak_process_tree_rss_bytes",
            "additional_disk_bytes",
        ) and v == 0:
            raise H5Error(f"mandatory positive campaign ceiling is zero: {k}")
    return out


def _project_totals(totals: Mapping[str, Any], delta: Mapping[str, Any]) -> dict[str, Any]:
    projected = _empty()
    for key in (*totals, *delta):
        if key not in CAMPAIGN_KEYS or (key in delta and key == "total_physical_interactions"):
            raise H5Error(f"invalid campaign delta key: {key}")
        used, add = totals.get(key, 0), delta.get(key, 0)
        for value in (used, add):
            number = _require_number(value, key=key)
            if number < 0 or (key not in DURATION_KEYS and not number.is_integer()):
                raise H5Error(f"invalid campaign quantity for {key}: {value}")
        projected[key] = max(used, add) if key in PEAK_KEYS else used + add
    projected["total_physical_interactions"] = sum(projected[k] for k in PHYSICAL_KEYS)
    return projected


def check_campaign_headroom(
    ledger: Mapping[str, Any],
    auth: Mapping[str, Any],
    *,
    delta: Mapping[str, int | float] | None = None,
) -> None:
    ceilings = ceilings_from_authorization(auth)
    totals = _project_totals(ledger.get("totals", {}), delta or {})
    for key, ceiling in ceilings.items():
        used = _require_number(totals.get(key, 0), key=key)
        if used > ceiling:
            raise BudgetExceeded(f"campaign ceiling exhausted: {key}")


def record_campaign_event(
    run_root: Path,
    auth: Mapping[str, Any],
    *,
    event: str,
    delta: Mapping[str, int | float],
    attempt_id: str | None = None,
    recovered: bool = False,
    journal_settlement: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist a settled campaign event.

    Recovery rules:
    - If attempt_id already in campaign ledger → no double-charge (return as-is).
    - If recovered receipt has authoritative journal settlement not yet charged → charge once.
    - If recovered but settlement missing/inconsistent → fail closed.
    """
    run_root.mkdir(parents=True, exist_ok=True)
    with writer_lock(run_root):
        return _record_campaign_event(
            run_root, auth, event=event, delta=delta, attempt_id=attempt_id,
            recovered=recovered, journal_settlement=journal_settlement,
        )


def _record_campaign_event(run_root, auth, *, event, delta, attempt_id, recovered, journal_settlement):
    ledger = load_campaign_ledger(run_root)
    settled = list(ledger.get("settled_attempt_ids") or [])
    totals = _project_totals(ledger["totals"], delta)
    if attempt_id is not None and attempt_id in settled:
        rows = [row for row in ledger["events"] if row.get("attempt_id") == attempt_id]
        if len(rows) != 1 or rows[0]["event"] != event or rows[0]["delta"] != dict(delta):
            raise H5Error(f"conflicting campaign settlement: {attempt_id}")
        check_campaign_headroom(ledger, auth)
        return ledger
    if recovered:
        if journal_settlement is None:
            raise H5Error(
                f"recovered receipt for {attempt_id} lacks journal settlement; fail-closed"
            )
        if journal_settlement.get("status") != "complete" or journal_settlement.get("attempt_id") != attempt_id:
            raise H5Error(f"recovered attempt {attempt_id} settlement not complete")
        journal = BudgetJournal(run_root / "budget", auth["interaction_limits"], create=False, sealed_authorization=auth)
        if journal.snapshot()["settlements"].get(attempt_id) != journal_settlement:
            raise H5Error(f"recovered attempt {attempt_id} does not match the durable journal")
    events = list(ledger.get("events") or [])
    row: dict[str, Any] = {"event": event, "delta": dict(delta), "recovered": bool(recovered)}
    if attempt_id is not None:
        row["attempt_id"] = attempt_id
        settled.append(attempt_id)
    events.append(row)
    out = {"version": 1, "totals": totals, "events": events, "settled_attempt_ids": settled}
    save_campaign_ledger(run_root, out)
    # Work has already happened. Preserve its accounting even when it exposes an overrun.
    check_campaign_headroom(out, auth)
    return out


def conservative_reconstruction_budget(
    *,
    resume: bool,
    episode_max_steps: int,
    remaining_reconstruction: int,
) -> int:
    """Prefix reconstruction is bounded by episode length, not training age."""
    if not resume:
        return 0
    # episode prefix replay + fixed reset/fingerprint overhead
    need = int(episode_max_steps) + 64
    return max(0, min(need, int(remaining_reconstruction)))


def read_settled_worker_receipt(
    path: Path, attempt_id: str, expected: Mapping[str, Any], snapshot: Mapping[str, Any],
) -> dict[str, Any]:
    from cardx.integrated.external_llm_interface import parse_json_strict

    if not path.is_file():
        raise H5Error(f"missing settled worker receipt: {attempt_id}")
    raw = path.read_bytes()
    settlement = snapshot["settlements"].get(attempt_id)
    if (
        not settlement or settlement.get("status") != "complete"
        or settlement.get("receipt_sha256") != sha256(raw).hexdigest()
    ):
        raise H5Error(f"unbound receipt or incomplete journal settlement: {attempt_id}")
    payload = parse_json_strict(raw.decode("utf-8"))
    if (not isinstance(payload, dict) or payload.get("attempt_id") != attempt_id
            or any(payload.get(key) != value for key, value in expected.items())):
        raise H5Error(f"worker receipt differs from dispatched identity: {attempt_id}")
    used = settlement["used"]
    if "step" in expected:
        if (payload.get("train_charged") != used["train_probe"]
                or payload.get("train_committed") != settlement["committed"]["train_probe"]
                or payload.get("recon_charged") != used["reconstruction"]):
            raise H5Error(f"training receipt disagrees with journal cost: {attempt_id}")
    elif (
        payload.get("charged_evaluation_interactions") != used["development"]
        or payload.get("physical_evaluation_steps") != settlement.get("physical", {}).get("development")
    ):
        raise H5Error(f"evaluation receipt disagrees with journal cost: {attempt_id}")
    return {
        **payload, "settlement_status": "complete", "journal_settlement": settlement,
        **{key: settlement[key] for key in ("wall_seconds", "cpu_seconds", "updates_started", "updates_completed")},
    }


def summarize_worker_journal(root: Path, auth: Mapping[str, Any]) -> dict[str, Any]:
    """Report durable costs, with unknown work kept reserved until reconciled."""
    from time import time

    directory = root / ".dispatch"
    claims = AuthorizationLedger(directory / "claims.jsonl").entries()
    starts = AuthorizationLedger(directory / "started.jsonl").entries()
    limits = auth["interaction_limits"]
    journal = BudgetJournal(root / "budget", limits, create=False, sealed_authorization=auth)
    if not journal.path.exists():
        journal.reopening = False
    snapshot = journal.snapshot()
    reservations = snapshot["reservations"]
    settled = snapshot["settlements"]
    order = [row["attempt_key"] for row in claims]
    started = {row["attempt_key"] for row in starts}
    if (
        len(set(order)) != len(order) or len(started) != len(starts)
        or not set(reservations) <= started <= set(order)
    ):
        raise H5Error("dispatch claims, worker starts and journal reservations disagree")
    unreserved = {}
    for row in claims:
        key = row["attempt_key"]
        grant = row["interactions"]
        if key in reservations and reservations[key] != grant:
            raise H5Error(f"worker reservation differs from dispatch claim: {key}")
        if key not in reservations:
            unreserved[key] = grant
    unknown = {**snapshot["unknown_reserved"], **unreserved}
    remaining = {
        key: snapshot["remaining"][key] - sum(value[key] for value in unreserved.values())
        for key in snapshot["remaining"]
    }
    if min(remaining.values()) < 0:
        raise H5Error("unresolved dispatches exceed remaining authorization")
    physical_lower = dict.fromkeys(remaining, 0)
    physical_upper = dict.fromkeys(remaining, 0)
    for row in settled.values():
        lower = row.get("measured_lower", row.get("physical", row["used"]))
        upper = row.get("physical_upper", row.get("physical", row["used"]))
        for key in remaining:
            physical_lower[key] += lower[key]
            physical_upper[key] += upper[key]
    for key in remaining:
        physical_upper[key] += sum(value[key] for value in unknown.values())
    return {
        "reserved": reservations, "unknown_reserved": unknown,
        "charged": snapshot["attempted"], "committed": snapshot["committed"],
        "physical_lower": physical_lower, "physical_upper": physical_upper,
        "uncertain_physical": {k: physical_upper[k] - physical_lower[k] for k in remaining},
        "remaining_after_reservations": remaining,
        "updates_started_upper": sum(
            row.get("updates_upper", row.get("updates_started", 0)) for row in settled.values()
        ) + sum(grant["train_probe"] for grant in unknown.values()),
        "updates_completed_lower": sum(
            row.get("updates_completed_lower", row.get("updates_completed", 0)) for row in settled.values()
        ),
        "settled_wall_seconds": snapshot["wall_seconds"],
        "measured_cpu_seconds": sum(row["cpu_seconds"] for row in settled.values() if row.get("cpu_seconds") is not None),
        "elapsed_since_grant_issue_seconds": (
            max(0.0, time() - auth["issued_epoch_seconds"]) if "issued_epoch_seconds" in auth else None
        ),
        "cpu_unmeasured_attempts": sum(row.get("cpu_seconds") is None for row in settled.values()) + len(unknown),
        "failed_attempts": {key: row["status"] for key, row in settled.items() if row["status"] != "complete"},
        "unresolved_dispatch": [key for key in order if key not in settled],
        "settled_dispatch_order": [key for key in order if key in settled],
    }
