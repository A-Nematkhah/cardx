"""Optional bounded raw-component cache. Default OFF unless benchmark enables it."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Mapping

import numpy as np

from cardx.h4.contracts import ModularRewardSpec

# Default policy: do not use component cache in production paths.
COMPONENT_CACHE_DEFAULT_ENABLED = False
RAW_CACHE_BYTES_CAP = 64 * 1024 * 1024


@dataclass
class CacheDecision:
    enabled: bool
    reason: str
    cold_uncached_s: float | None = None
    warm_cached_s: float | None = None
    warm_total_relabel_s: float | None = None
    median_improvement: float | None = None
    details: Mapping[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "reason": self.reason,
            "cold_uncached_s": self.cold_uncached_s,
            "warm_cached_s": self.warm_cached_s,
            "warm_total_relabel_s": self.warm_total_relabel_s,
            "median_improvement": self.median_improvement,
            "details": dict(self.details) if self.details else None,
            "default_policy": COMPONENT_CACHE_DEFAULT_ENABLED,
        }


@dataclass
class ComponentColumnCache:
    """In-memory float64 raw columns bound to bank and kernel identities."""

    bank_digest: str
    kernel_digest: str
    columns: dict[str, np.ndarray]
    bytes_used: int = 0

    def key(self, component: str, params: Mapping[str, float]) -> str:
        payload = {
            "bank": self.bank_digest,
            "kernel": self.kernel_digest,
            "c": component,
            "p": {k: float(params[k]) for k in sorted(params)},
        }
        return sha256(repr(sorted(payload.items())).encode("utf-8")).hexdigest()

    def get(self, component: str, params: Mapping[str, float]) -> np.ndarray | None:
        return self.columns.get(self.key(component, params))

    def put(self, component: str, params: Mapping[str, float], raw: np.ndarray) -> bool:
        arr = np.asarray(raw, dtype=np.float64)
        key = self.key(component, params)
        previous = self.columns.get(key)
        used = sum(column.nbytes for column in self.columns.values())
        need = arr.nbytes - (previous.nbytes if previous is not None else 0)
        if used + need > RAW_CACHE_BYTES_CAP:
            return False
        self.columns[key] = np.frombuffer(arr.tobytes(), dtype=np.float64).reshape(arr.shape)
        self.bytes_used = used + need
        return True

    def recombine(self, spec: ModularRewardSpec, fixed: np.ndarray) -> np.ndarray:
        """Weight-only recombination from cached raw columns + fixed_task."""
        out = np.asarray(fixed, dtype=np.float64).copy()
        for term in spec.components:
            col = self.get(term.component, term.params)
            if col is None:
                raise KeyError(f"missing cached column {term.component}")
            out = out + float(term.weight) * col
        return out


def decide_component_cache(
    *,
    cold_uncached_s: float,
    warm_cached_s: float,
    warm_total_relabel_s: float,
    parity_ok: bool,
    repeats_improvement: list[float],
    gate_improvement: float = 0.20,
    cold_penalty_max: float = 0.05,
) -> CacheDecision:
    """Apply proposed engineering gate; default remains OFF on failure/no gain."""
    if not parity_ok:
        return CacheDecision(False, "parity_failed", cold_uncached_s, warm_cached_s, warm_total_relabel_s)
    if not repeats_improvement:
        return CacheDecision(False, "no_benchmark", cold_uncached_s, warm_cached_s, warm_total_relabel_s)
    med = float(np.median(np.asarray(repeats_improvement, dtype=np.float64)))
    # improvement vs warm total-label path
    if warm_total_relabel_s <= 0:
        return CacheDecision(False, "invalid_baseline", cold_uncached_s, warm_cached_s, warm_total_relabel_s, med)
    # cold penalty relative to uncached cold
    cold_pen = (warm_cached_s - cold_uncached_s) / cold_uncached_s if cold_uncached_s > 0 else 0.0
    # For warm path, improvement = (total_relabel - component_warm) / total_relabel
    if med < gate_improvement:
        return CacheDecision(
            False,
            "improvement_below_gate",
            cold_uncached_s,
            warm_cached_s,
            warm_total_relabel_s,
            med,
            {"gate": gate_improvement, "cold_penalty": cold_pen},
        )
    if cold_pen > cold_penalty_max:
        return CacheDecision(
            False,
            "cold_penalty_exceeded",
            cold_uncached_s,
            warm_cached_s,
            warm_total_relabel_s,
            med,
            {"cold_penalty": cold_pen, "max": cold_penalty_max},
        )
    return CacheDecision(
        True,
        "gate_passed",
        cold_uncached_s,
        warm_cached_s,
        warm_total_relabel_s,
        med,
        {"gate": gate_improvement, "cold_penalty": cold_pen},
    )
