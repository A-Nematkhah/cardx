"""Immutable H4 modular reward specs and registry manifests."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

REGISTRY_VERSION = "h4_catalog_design_v0.1"
SCHEMA_VERSION = "h4_modular_v1"
MAX_COMPONENTS = 6

# Engineering guardrails (proposed, not SAC-tuned).
WEIGHT_MAX = {
    "progress_delta@1": 4.0,
    "progress_clip@1": 4.0,
    "goal_distance_penalty@1": 1.0,
    "clearance_linear@1": 5.0,
    "clearance_normalized@1": 2.0,
    "clearance_quadratic@1": 5.0,
    "stall@1": 1.0,
    "legacy_absolute_alignment@1": 1.0,
}

ARCHIVE_ONLY = frozenset({"legacy_absolute_alignment@1"})

PARAM_BOUNDS = {
    "progress_clip@1": {"clip_m": (0.01, 1.0)},
    "clearance_linear@1": {"margin_m": (0.05, 1.0), "floor_m": (-1.0, 0.0)},
    "clearance_normalized@1": {"margin_m": (0.05, 1.0)},
    "clearance_quadratic@1": {"margin_m": (0.05, 1.0)},
    "stall@1": {"speed_m_s": (0.01, 0.3), "goal_distance_m": (0.1, 3.0)},
}


class ModularSpecError(ValueError):
    """Strict schema / registry rejection."""


def _reject_json_constant(name: str):
    raise ModularSpecError(f"non-finite JSON constant: {name}")


def _canonical_number(x: Any) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ModularSpecError("non-numeric weight/param")
    v = float(x)
    if not (v == v) or v in (float("inf"), float("-inf")):
        raise ModularSpecError("non-finite weight/param")
    return v


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _freeze_str_map(raw: Mapping[str, Any] | None) -> MappingProxyType[str, str] | None:
    if raw is None:
        return None
    return MappingProxyType({str(k): str(v) for k, v in raw.items()})


def _freeze_params(raw: Mapping[str, float]) -> MappingProxyType[str, float]:
    return MappingProxyType({str(k): float(raw[k]) for k in sorted(raw)})


@dataclass(frozen=True)
class TermSpec:
    component: str
    params: Mapping[str, float]
    weight: float
    _validated: bool = field(default=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        # Re-validate even on direct construction; freeze nested params.
        name = self.component
        if not isinstance(name, str) or name not in WEIGHT_MAX:
            raise ModularSpecError(f"unknown component: {name}")
        expected = set(PARAM_BOUNDS.get(name, {}))
        got = set(self.params)
        if got != expected:
            raise ModularSpecError(f"params mismatch for {name}: {sorted(got)} vs {sorted(expected)}")
        frozen: dict[str, float] = {}
        for k, v in self.params.items():
            fv = _canonical_number(v)
            lo, hi = PARAM_BOUNDS[name][k]
            if fv < lo or fv > hi:
                raise ModularSpecError(f"param {k} out of bounds for {name}")
            frozen[k] = fv
        weight = _canonical_number(self.weight)
        if weight <= 0.0 or weight > WEIGHT_MAX[name]:
            raise ModularSpecError(f"weight out of range for {name}")
        object.__setattr__(self, "params", _freeze_params(frozen))
        object.__setattr__(self, "weight", weight)
        object.__setattr__(self, "_validated", True)

    def to_dict(self) -> dict[str, Any]:
        return {
            "component": self.component,
            "params": {k: float(self.params[k]) for k in sorted(self.params)},
            "weight": float(self.weight),
        }


@dataclass(frozen=True)
class ModularRewardSpec:
    schema_version: str
    components: tuple[TermSpec, ...]
    allow_archive_only: bool = False
    parent_metadata: Mapping[str, str] | None = None
    _validated: bool = field(default=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise ModularSpecError("unsupported schema_version")
        if not isinstance(self.components, tuple) or not (1 <= len(self.components) <= MAX_COMPONENTS):
            raise ModularSpecError("components size invalid")
        names: list[str] = []
        validated_terms: list[TermSpec] = []
        for term in self.components:
            if not isinstance(term, TermSpec):
                raise ModularSpecError("component entry must be TermSpec")
            if not getattr(term, "_validated", False):
                # Force validation path
                term = TermSpec(term.component, dict(term.params), term.weight)
            if term.component in ARCHIVE_ONLY and not self.allow_archive_only:
                raise ModularSpecError("archive-only component not allowed in proposals")
            names.append(term.component)
            validated_terms.append(term)
        if len(names) != len(set(names)):
            raise ModularSpecError("duplicate component instance")
        object.__setattr__(self, "components", tuple(validated_terms))
        object.__setattr__(self, "parent_metadata", _freeze_str_map(self.parent_metadata))
        object.__setattr__(self, "_validated", True)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "components": [t.to_dict() for t in self.components],
        }

    def canonical_bytes(self) -> bytes:
        return _canonical_json(self.to_dict()).encode("utf-8")

    def content_digest(self) -> str:
        return sha256(self.canonical_bytes()).hexdigest()


def _validate_term(raw: Mapping[str, Any], *, allow_archive_only: bool) -> TermSpec:
    if set(raw.keys()) - {"component", "params", "weight"}:
        raise ModularSpecError("unknown term field")
    for req in ("component", "params", "weight"):
        if req not in raw:
            raise ModularSpecError(f"missing term field {req}")
    name = raw["component"]
    if name in ARCHIVE_ONLY and not allow_archive_only:
        raise ModularSpecError("archive-only component not allowed in proposals")
    if not isinstance(raw["params"], Mapping):
        raise ModularSpecError("params must be object")
    # TermSpec.__post_init__ enforces bounds / freeze
    return TermSpec(component=name, params=dict(raw["params"]), weight=raw["weight"])


def parse_modular_spec(
    payload: Mapping[str, Any] | str | bytes,
    *,
    allow_archive_only: bool = False,
    allow_parent_metadata: bool = True,
) -> ModularRewardSpec:
    if isinstance(payload, (bytes, bytearray)):
        text = bytes(payload).decode("utf-8")

        def _hook(pairs):
            keys = [k for k, _ in pairs]
            if len(keys) != len(set(keys)):
                raise ModularSpecError("duplicate JSON key")
            return dict(pairs)

        decoder = json.JSONDecoder(object_pairs_hook=_hook, parse_constant=_reject_json_constant)
        obj, idx = decoder.raw_decode(text)
        if text[idx:].strip():
            raise ModularSpecError("trailing JSON content")
    elif isinstance(payload, str):

        def _hook(pairs):
            keys = [k for k, _ in pairs]
            if len(keys) != len(set(keys)):
                raise ModularSpecError("duplicate JSON key")
            return dict(pairs)

        obj = json.loads(
            payload, object_pairs_hook=_hook, parse_constant=_reject_json_constant
        )
    else:
        obj = dict(payload)

    parent_meta = None
    if "parent_metadata" in obj:
        if not allow_parent_metadata:
            raise ModularSpecError("parent_metadata not allowed")
        parent_meta = {str(k): str(v) for k, v in dict(obj["parent_metadata"]).items()}
        obj = {k: v for k, v in obj.items() if k != "parent_metadata"}

    if set(obj.keys()) != {"schema_version", "components"}:
        raise ModularSpecError("unexpected top-level fields")
    if obj["schema_version"] != SCHEMA_VERSION:
        raise ModularSpecError("unsupported schema_version")
    comps = obj["components"]
    if not isinstance(comps, list) or not (1 <= len(comps) <= MAX_COMPONENTS):
        raise ModularSpecError("components size invalid")
    terms = []
    for item in comps:
        if not isinstance(item, Mapping):
            raise ModularSpecError("component entry must be object")
        terms.append(_validate_term(item, allow_archive_only=allow_archive_only))
    return ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=tuple(terms),
        allow_archive_only=allow_archive_only,
        parent_metadata=parent_meta,
    )


def registry_manifest(*, kernel_source: str) -> dict[str, Any]:
    """Content-addressed registry including kernel source hash."""
    return {
        "registry_version": REGISTRY_VERSION,
        "schema_version": SCHEMA_VERSION,
        "kernel_source_sha256": sha256(kernel_source.encode("utf-8")).hexdigest(),
        "weight_max": dict(WEIGHT_MAX),
        "param_bounds": {k: {p: list(b) for p, b in v.items()} for k, v in PARAM_BOUNDS.items()},
        "archive_only": sorted(ARCHIVE_ONLY),
    }


def reject_live_launch() -> None:
    """H4 modular rewards are fail-closed for live/training until separately authorized."""
    raise ModularSpecError("H4_LIVE_LAUNCH_FORBIDDEN_OFFLINE_ONLY")


def load_archived_mapping(path: Path | None = None) -> dict[str, ModularRewardSpec]:
    """Load eight legacy mappings; archive-only components permitted.

    Compatibility notes (documented, not silent reinterpretations of legacy hashes):
    - clearance_quadratic@1 zeros when c < 0 (Reward C legacy gate).
    - floor_m=0 for E/IV_C matches ordinary non-overlap steps; unsafe suppresses shaping.
    """
    if path is None:
        path = (
            Path(__file__).resolve().parents[3]
            / "handover"
            / "CARDX_H4_Deep_Research_and_Modular_Reward_Architecture"
            / "ARCHIVED_REWARD_MAPPING.json"
        )
    raw = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for slot, spec in raw.items():
        out[slot] = parse_modular_spec(spec, allow_archive_only=True)
    return out
