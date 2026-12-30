from __future__ import annotations

import json

from pathlib import Path

from typing import Any

from cardx.h4.composer import frozen_registry_manifest, registry_digest

from cardx.h4.contracts import (
    ARCHIVE_ONLY,
    MAX_COMPONENTS,
    PARAM_BOUNDS,
    SCHEMA_VERSION,
    WEIGHT_MAX,
    ModularSpecError,
)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ModularSpecError(f"duplicate JSON key rejected: {key}")
        out[key] = value
    return out


def load_json_strict(path: Path) -> Any:
    """Parse JSON rejecting duplicate object keys before dict conversion."""
    return parse_json_strict(Path(path).read_text(encoding="utf-8"))


def parse_json_strict(text: str) -> Any:
    def reject_nonfinite(value):
        raise ModularSpecError(f"Nonfinite JSON constant: {value}")

    return json.loads(text, object_pairs_hook=_reject_duplicate_keys, parse_constant=reject_nonfinite)


def h4_json_schema() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "type": "object",
        "required": ["schema_version", "components"],
        "additionalProperties": False,
        "properties": {
            "schema_version": {"const": SCHEMA_VERSION},
            "components": {
                "type": "array",
                "minItems": 1,
                "maxItems": MAX_COMPONENTS,
                "items": {
                    "type": "object",
                    "required": ["component", "params", "weight"],
                    "additionalProperties": False,
                    "properties": {
                        "component": {"type": "string", "enum": sorted(WEIGHT_MAX)},
                        "params": {"type": "object"},
                        "weight": {"type": "number"},
                    },
                },
            },
        },
        "archive_only_forbidden_for_external": sorted(ARCHIVE_ONLY),
    }


def active_component_registry() -> dict[str, Any]:
    man = frozen_registry_manifest()
    return {
        "registry": man,
        "registry_sha256": registry_digest(),
        "weight_max": dict(WEIGHT_MAX),
        "param_bounds": {k: {p: list(b) for p, b in v.items()} for k, v in PARAM_BOUNDS.items()},
        "units": {
            "margin_m": "meters",
            "floor_m": "meters",
            "clip_m": "meters",
            "speed_m_s": "meters_per_second",
            "goal_distance_m": "meters",
            "weight": "dimensionless_positive",
        },
    }


def protected_event_contract() -> dict[str, Any]:
    return {
        "rule": "unsafe_-20_precedes_success_+10; shaping suppressed on protected events",
        "implementation": "cardx.h4.composer.compose_modular_reward / fixed_task_reward",
        "invariants": [
            "unsafe_event yields fixed -20 and suppresses shaping",
            "success (when not unsafe) yields fixed +10 and suppresses shaping",
            "ordinary steps apply modular dense shaping only",
        ],
    }
