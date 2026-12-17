"""Persistent cumulative campaign resource accounting across process restarts."""
from __future__ import annotations

import json
from math import isfinite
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
        charged = float(nested_dev) + float(nested_ver)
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
            raw["total_physical_interactions"] = float(parts[0]) + float(parts[1]) + float(parts[2])
    missing = [k for k in MANDATORY_CEILING_KEYS if raw.get(k) is None]
    if missing:
        raise H5Error(f"authorization missing mandatory campaign ceilings: {missing}")
    out = {k: _require_number(raw[k], key=k) for k in MANDATORY_CEILING_KEYS}
    for k, v in out.items():
        if v < 0:
            raise H5Error(f"campaign ceiling {k} cannot be negative")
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


def check_campaign_headroom(
    ledger: Mapping[str, Any],
    auth: Mapping[str, Any],
    *,
    delta: Mapping[str, int | float] | None = None,
) -> None:
    ceilings = ceilings_from_authorization(auth)
    totals = dict(ledger.get("totals") or _empty())
    for key, add in (delta or {}).items():
        if key in ("peak_process_tree_rss_bytes", "additional_disk_bytes"):
            totals[key] = max(totals.get(key, 0), add)
        else:
            totals[key] = totals.get(key, 0) + add
    for key, ceiling in ceilings.items():
        used = _require_number(totals.get(key, 0), key=key)
        if used < 0:
            raise H5Error(f"campaign usage {key} cannot be negative")
        if key in ZERO_MEANS_FORBIDDEN:
            if used > ceiling:
                raise BudgetExceeded(f"campaign ceiling exhausted: {key}")
            continue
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
    ledger = load_campaign_ledger(run_root)
    settled = list(ledger.get("settled_attempt_ids") or [])
    if attempt_id is not None and attempt_id in settled:
        return ledger
    if recovered:
        if journal_settlement is None:
            raise H5Error(
                f"recovered receipt for {attempt_id} lacks journal settlement; fail-closed"
            )
        if journal_settlement.get("status") != "complete":
            raise H5Error(f"recovered attempt {attempt_id} settlement not complete")
        # Continue to charge exactly once below using provided delta.
    for key, value in delta.items():
        if key not in CAMPAIGN_KEYS or key == "total_physical_interactions":
            raise H5Error(f"invalid campaign delta key: {key}")
        if _require_number(value, key=key) < 0:
            raise H5Error(f"campaign delta {key} cannot be negative")
    check_campaign_headroom(ledger, auth, delta=delta)
    totals = dict(ledger["totals"])
    for key, value in delta.items():
        if key in ("peak_process_tree_rss_bytes", "additional_disk_bytes"):
            totals[key] = max(totals.get(key, 0), value)
        else:
            totals[key] = totals.get(key, 0) + value
    totals["total_physical_interactions"] = (
        int(totals.get("physical_training_interactions") or 0)
        + int(totals.get("physical_evaluation_steps") or 0)
        + int(totals.get("reconstruction_interactions") or 0)
    )
    check_campaign_headroom({"totals": totals}, auth)
    events = list(ledger.get("events") or [])
    row: dict[str, Any] = {"event": event, "delta": dict(delta), "recovered": bool(recovered)}
    if attempt_id is not None:
        row["attempt_id"] = attempt_id
        settled.append(attempt_id)
    events.append(row)
    out = {"version": 1, "totals": totals, "events": events, "settled_attempt_ids": settled}
    save_campaign_ledger(run_root, out)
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
