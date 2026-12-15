"""Persistent cumulative campaign resource accounting across process restarts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from cardx.h5.contracts import H5Error
from cardx.resources import BudgetExceeded
from cardx.transitions import write_json

LEDGER_NAME = "campaign_resource_ledger.json"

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


def _empty() -> dict[str, float | int]:
    return {k: 0 for k in CAMPAIGN_KEYS}


def ledger_path(run_root: Path) -> Path:
    return Path(run_root) / LEDGER_NAME


def load_campaign_ledger(run_root: Path) -> dict[str, Any]:
    path = ledger_path(run_root)
    if not path.is_file():
        return {"version": 1, "totals": _empty(), "events": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    totals = _empty()
    totals.update({k: data.get("totals", {}).get(k, 0) for k in CAMPAIGN_KEYS})
    return {"version": 1, "totals": totals, "events": list(data.get("events") or [])}


def save_campaign_ledger(run_root: Path, ledger: Mapping[str, Any]) -> Path:
    path = ledger_path(run_root)
    write_json(path, dict(ledger))
    return path


def ceilings_from_authorization(auth: Mapping[str, Any]) -> dict[str, int | float]:
    limits = auth.get("interaction_limits") or {}
    return {
        "committed_training": int(auth.get("committed_training_ceiling") or limits.get("train_probe") or 0),
        "physical_training_interactions": int(limits.get("train_probe") or 0),
        "attempted_gradient_updates": int(auth.get("attempted_gradient_update_ceiling") or 0),
        "development_episodes": int(auth.get("development_episode_ceiling") or 0),
        "verification_episodes": int(auth.get("verification_episode_ceiling") or 0),
        "charged_evaluation_interactions": int(limits.get("development") or 0),
        "reconstruction_interactions": int(limits.get("reconstruction") or 0),
        "total_physical_interactions": int(auth.get("total_physical_interaction_ceiling") or 0)
        or (
            int(limits.get("train_probe") or 0)
            + int(limits.get("development") or 0)
            + int(limits.get("reconstruction") or 0)
        ),
        "wall_seconds": float(auth.get("wall_ceiling_seconds") or 0),
        "cpu_seconds": float(auth.get("cpu_ceiling_seconds") or 0),
        "elapsed_seconds": float(auth.get("elapsed_ceiling_seconds") or 0),
        "peak_process_tree_rss_bytes": int(auth.get("peak_process_tree_ram_bytes") or 0),
        "additional_disk_bytes": int(auth.get("max_additional_disk_bytes") or 0),
        "provider_calls": int(auth.get("provider_calls") if auth.get("provider_calls") is not None else 0),
    }


def check_campaign_headroom(
    ledger: Mapping[str, Any],
    auth: Mapping[str, Any],
    *,
    delta: Mapping[str, int | float] | None = None,
) -> None:
    ceilings = ceilings_from_authorization(auth)
    totals = dict(ledger.get("totals") or _empty())
    for key, add in (delta or {}).items():
        totals[key] = totals.get(key, 0) + add
    for key, ceiling in ceilings.items():
        if ceiling <= 0:
            continue
        if float(totals.get(key, 0)) > float(ceiling):
            raise BudgetExceeded(f"campaign ceiling exhausted: {key}")


def record_campaign_event(
    run_root: Path,
    auth: Mapping[str, Any],
    *,
    event: str,
    delta: Mapping[str, int | float],
) -> dict[str, Any]:
    ledger = load_campaign_ledger(run_root)
    check_campaign_headroom(ledger, auth, delta=delta)
    totals = dict(ledger["totals"])
    for key, value in delta.items():
        if key not in CAMPAIGN_KEYS:
            raise H5Error(f"unknown campaign key: {key}")
        totals[key] = totals.get(key, 0) + value
    # Maintain derived total physical interactions when components change.
    totals["total_physical_interactions"] = (
        int(totals.get("physical_training_interactions") or 0)
        + int(totals.get("physical_evaluation_steps") or 0)
        + int(totals.get("reconstruction_interactions") or 0)
    )
    check_campaign_headroom({"totals": totals}, auth)
    events = list(ledger.get("events") or [])
    events.append({"event": event, "delta": dict(delta)})
    out = {"version": 1, "totals": totals, "events": events}
    save_campaign_ledger(run_root, out)
    return out
