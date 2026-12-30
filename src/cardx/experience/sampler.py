"""Deterministic mixed own/shared sampling with recorded actual proportions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass
class SamplerStats:
    configured_shared_ratio: float
    requested_batches: int = 0
    requested_samples: int = 0
    own_samples: int = 0
    shared_samples: int = 0
    fallback_own_samples: int = 0
    fallback_shared_samples: int = 0
    empty_own_events: int = 0
    empty_shared_events: int = 0

    @property
    def actual_shared_ratio(self) -> float:
        total = self.own_samples + self.shared_samples
        return float(self.shared_samples / total) if total else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "configured_shared_ratio": self.configured_shared_ratio,
            "requested_batches": self.requested_batches,
            "requested_samples": self.requested_samples,
            "own_samples": self.own_samples,
            "shared_samples": self.shared_samples,
            "fallback_own_samples": self.fallback_own_samples,
            "fallback_shared_samples": self.fallback_shared_samples,
            "empty_own_events": self.empty_own_events,
            "empty_shared_events": self.empty_shared_events,
            "actual_shared_ratio": self.actual_shared_ratio,
        }


@dataclass
class MixedBatchPlan:
    n_own: int
    n_shared: int
    own_indices: np.ndarray
    shared_indices: np.ndarray
    notes: tuple[str, ...] = ()


@dataclass
class MixedSampler:
    """Plan mixed indices. Own capacity is the online SB3 buffer size available."""

    shared_ratio: float
    rng: np.random.RandomState
    stats: SamplerStats = field(init=False)

    def __post_init__(self) -> None:
        if not 0.0 <= self.shared_ratio <= 1.0:
            raise ValueError("shared_ratio must be in [0, 1]")
        self.stats = SamplerStats(configured_shared_ratio=float(self.shared_ratio))

    def state_dict(self) -> dict[str, Any]:
        return {
            "shared_ratio": self.shared_ratio,
            "rng": self.rng.get_state(),
            "stats": self.stats.to_dict(),
        }

    def load_state_dict(self, state: dict[str, Any]) -> None:
        if float(state["shared_ratio"]) != float(self.shared_ratio):
            raise ValueError("Sampler shared_ratio mismatch on restore")
        self.rng.set_state(state["rng"])
        s = state["stats"]
        self.stats = SamplerStats(
            configured_shared_ratio=float(s["configured_shared_ratio"]),
            requested_batches=int(s["requested_batches"]),
            requested_samples=int(s["requested_samples"]),
            own_samples=int(s["own_samples"]),
            shared_samples=int(s["shared_samples"]),
            fallback_own_samples=int(s["fallback_own_samples"]),
            fallback_shared_samples=int(s["fallback_shared_samples"]),
            empty_own_events=int(s["empty_own_events"]),
            empty_shared_events=int(s["empty_shared_events"]),
        )

    def plan(
        self,
        batch_size: int,
        *,
        own_size: int,
        shared_size: int,
    ) -> MixedBatchPlan:
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        self.stats.requested_batches += 1
        self.stats.requested_samples += batch_size
        notes: list[str] = []

        if self.shared_ratio <= 0.0 or shared_size < 1:
            if shared_size < 1 and self.shared_ratio > 0.0:
                self.stats.empty_shared_events += 1
                notes.append("shared_unavailable_fallback_own")
            if own_size < 1:
                self.stats.empty_own_events += 1
                raise RuntimeError("Online replay is empty; cannot sample")
            own_idx = self.rng.randint(0, own_size, size=batch_size)
            self.stats.own_samples += batch_size
            if self.shared_ratio > 0.0:
                self.stats.fallback_own_samples += batch_size
            return MixedBatchPlan(batch_size, 0, own_idx, np.zeros(0, dtype=np.int64), tuple(notes))

        if own_size < 1:
            # Early training before any online data: use shared only (documented fallback).
            self.stats.empty_own_events += 1
            notes.append("own_unavailable_fallback_shared")
            shared_idx = self.rng.randint(0, shared_size, size=batch_size)
            self.stats.shared_samples += batch_size
            self.stats.fallback_shared_samples += batch_size
            return MixedBatchPlan(0, batch_size, np.zeros(0, dtype=np.int64), shared_idx, tuple(notes))

        n_shared = int(round(batch_size * self.shared_ratio))
        n_shared = min(max(n_shared, 0), batch_size)
        n_own = batch_size - n_shared
        own_idx = self.rng.randint(0, own_size, size=n_own) if n_own else np.zeros(0, dtype=np.int64)
        shared_idx = self.rng.randint(0, shared_size, size=n_shared) if n_shared else np.zeros(0, dtype=np.int64)
        self.stats.own_samples += n_own
        self.stats.shared_samples += n_shared
        return MixedBatchPlan(n_own, n_shared, own_idx, shared_idx, tuple(notes))
