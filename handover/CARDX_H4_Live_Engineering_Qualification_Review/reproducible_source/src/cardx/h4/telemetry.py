"""Minimal H4 component telemetry (offline aggregates; no causal credit)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

import numpy as np

from cardx.event_reward import CanonicalEvents
from cardx.h4.composer import compose_modular_reward, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec


@dataclass
class TermAccum:
    raw_sum: float = 0.0
    weighted_sum: float = 0.0
    abs_weighted_sum: float = 0.0
    count: int = 0
    nonzero: int = 0
    negative: int = 0
    raw_min: float = float("inf")
    raw_max: float = float("-inf")


@dataclass
class TelemetryAccumulator:
    spec: ModularRewardSpec
    population: str
    n_steps: int = 0
    n_protected: int = 0
    n_unsafe: int = 0
    n_success: int = 0
    n_timeout: int = 0
    suppressed_terms: int = 0
    missing_evidence: int = 0
    terms: dict[str, TermAccum] = field(default_factory=dict)
    identity: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.identity = modular_reward_identity(self.spec)
        for t in self.spec.components:
            self.terms[t.component] = TermAccum()

    def update(
        self,
        pre_obs,
        action,
        next_obs,
        events: CanonicalEvents,
        *,
        missing: bool = False,
    ) -> float:
        if missing:
            self.missing_evidence += 1
            return float("nan")
        total, _comps, telem = compose_modular_reward(
            pre_obs, action, next_obs, events, spec=self.spec, telemetry=True
        )
        self.n_steps += 1
        if telem["protected"]:
            self.n_protected += 1
            self.suppressed_terms += int(telem["suppressed_terms"])
        if events.unsafe_event:
            self.n_unsafe += 1
        if events.success:
            self.n_success += 1
        if events.timeout:
            self.n_timeout += 1
        for name, info in telem["terms"].items():
            acc = self.terms[name]
            if info["suppressed"]:
                continue
            raw = float(info["raw"])
            w = float(info["weighted"])
            acc.raw_sum += raw
            acc.weighted_sum += w
            acc.abs_weighted_sum += abs(w)
            acc.count += 1
            if raw != 0.0:
                acc.nonzero += 1
            if raw < 0.0:
                acc.negative += 1
            acc.raw_min = min(acc.raw_min, raw)
            acc.raw_max = max(acc.raw_max, raw)
        return float(total)

    def export(self) -> dict[str, Any]:
        """Canonical export fields; no causal rank."""
        denom = sum(t.abs_weighted_sum for t in self.terms.values())
        term_out = {}
        for name, acc in self.terms.items():
            share = (acc.abs_weighted_sum / denom) if denom > 0.0 else None
            term_out[name] = {
                "raw_sum": acc.raw_sum,
                "weighted_sum": acc.weighted_sum,
                "abs_weighted_sum": acc.abs_weighted_sum,
                "count": acc.count,
                "fraction_nonzero": (acc.nonzero / acc.count) if acc.count else None,
                "fraction_negative": (acc.negative / acc.count) if acc.count else None,
                "raw_min": None if acc.count == 0 else acc.raw_min,
                "raw_max": None if acc.count == 0 else acc.raw_max,
                "abs_weighted_share": share,
            }
        return {
            "schema": "h4_component_telemetry_v0",
            "population": self.population,
            "identity": dict(self.identity),
            "n_steps": self.n_steps,
            "n_protected": self.n_protected,
            "n_unsafe": self.n_unsafe,
            "n_success": self.n_success,
            "n_timeout": self.n_timeout,
            "suppressed_terms": self.suppressed_terms,
            "missing_evidence": self.missing_evidence,
            "terms": term_out,
            # Canonical eval field names retained for export parity checks
            "canonical_fields": {
                "unsafe_episode": "use evaluator receipt; not inferred here",
                "normalized_goal_progress": "use evaluator receipt; not inferred here",
            },
        }


def float32_label(total: float) -> np.float32:
    return np.float32(total)
