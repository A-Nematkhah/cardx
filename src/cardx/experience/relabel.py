"""Deterministic reward relabeling with identity-keyed caches (numeric + event-aware)."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Mapping

import numpy as np

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    EVENT_AWARE_REWARD_IDS,
    REWARD_ABI,
    REFERENCE_REWARD_ID,
    EventAwareReward,
    event_aware_reward_identity,
    events_from_archive_row,
    make_event_aware_reward,
    reference_reward_identity,
)
from cardx.reward import RewardEvaluationError, _scalar_reward, compile_numeric_reward


class RelabelError(ValueError):
    """Rejected reward, missing inputs, or non-finite / non-parity labels."""


@dataclass(frozen=True)
class RewardSpec:
    """Scientific identity for a candidate reward used with shared experience."""

    reward_id: str
    source: str
    family: str
    relabelable: bool
    required_fields: tuple[str, ...] = ("pre_obs", "action", "next_obs")
    notes: str = ""
    reward_abi: str = "numeric_flat_v1"
    # H4 modular binding (optional). Legacy hashes unchanged when these are None.
    modular_spec_sha256: str | None = None
    modular_artifact: str | None = None
    modular_json: str | None = None

    @property
    def source_sha256(self) -> str:
        if self.modular_spec_sha256 is not None:
            from cardx.h4.composer import modular_reward_identity
            from cardx.h4.contracts import parse_modular_spec

            if not self.modular_json:
                raise RelabelError("modular RewardSpec missing modular_json")
            spec = parse_modular_spec(
                self.modular_json,
                allow_archive_only=("legacy_absolute_alignment@1" in self.modular_json),
            )
            return modular_reward_identity(spec, reward_id=self.reward_id)["composer_sha256"]
        if self.reward_abi == REWARD_ABI:
            return event_aware_reward_identity(self.reward_id)["composer_sha256"]
        return sha256(self.source.encode("utf-8")).hexdigest()

    def ensure_relabelable(self) -> None:
        if not self.relabelable:
            raise RelabelError(
                f"Reward {self.reward_id!r} is not relabelable from isolated flat transitions"
            )
        if self.modular_spec_sha256 is not None:
            if self.reward_abi != REWARD_ABI:
                raise RelabelError("modular rewards require event_aware_v1 ABI")
            if not self.modular_json:
                raise RelabelError("modular RewardSpec missing modular_json")
            return
        if self.reward_abi == REWARD_ABI:
            from cardx.independent_panel_rewards import INDEPENDENT_PANEL_REWARD_IDS

            if self.reward_id not in (EVENT_AWARE_REWARD_IDS | INDEPENDENT_PANEL_REWARD_IDS):
                raise RelabelError(f"Unsupported event-aware reward_id: {self.reward_id}")
            return
        if "compute_dense_reward" not in self.source:
            raise RelabelError(f"Reward {self.reward_id!r} lacks compute_dense_reward")


def h4_modular_reward_spec(
    modular_json: str,
    *,
    reward_id: str | None = None,
    artifact: str | None = None,
    allow_archive_only: bool = False,
    notes: str = "H4 modular offline; live launch forbidden until authorized",
) -> RewardSpec:
    """Bind an immutable ModularRewardSpec into existing RewardSpec / RelabelCache path."""
    from cardx.h4.composer import modular_reward_identity
    from cardx.h4.contracts import parse_modular_spec

    mspec = parse_modular_spec(modular_json, allow_archive_only=allow_archive_only)
    identity = modular_reward_identity(mspec, reward_id=reward_id)
    rid = reward_id or identity["reward_id"]
    canonical = mspec.canonical_bytes().decode("utf-8")
    return RewardSpec(
        reward_id=rid,
        source=f"# H4_MODULAR_V1 — {mspec.content_digest()}\n",
        family="h4_modular_v1",
        relabelable=True,
        required_fields=(
            "pre_obs",
            "action",
            "next_obs",
            "success",
            "sim_collision",
            "geometric_overlap",
            "timeout",
            "terminated",
            "truncated",
            "minimum_clearance",
        ),
        notes=notes,
        reward_abi=REWARD_ABI,
        modular_spec_sha256=mspec.content_digest(),
        modular_artifact=artifact,
        modular_json=canonical,
    )


def native_reference_spec() -> RewardSpec:
    """Frozen marker: Native stateful potential cannot be forced into flat relabel."""
    return RewardSpec(
        reward_id="native_reference",
        source="# REFERENCE_NOT_NUMERIC — CrowdSimVarNum.calc_reward is stateful\n",
        family="native_reference",
        relabelable=False,
        required_fields=("simulator_state",),
        notes="Reject exact flat-obs relabel; see handover/NATIVE_REWARD_SPECIFICATION.md",
        reward_abi="native",
    )


def event_aware_reference_spec() -> RewardSpec:
    """Fixed-task + progress_clip025 reference under event_aware_v1 (Reward A)."""
    _ = reference_reward_identity()
    return RewardSpec(
        reward_id=REFERENCE_REWARD_ID,
        source="# EVENT_AWARE_V1 — fixed_task_v0 + progress_clip025_v0\n",
        family="event_aware_fixed_task",
        relabelable=True,
        required_fields=(
            "pre_obs", "action", "next_obs",
            "success", "sim_collision", "geometric_overlap",
            "timeout", "terminated", "truncated", "minimum_clearance",
        ),
        notes="Not PBRS; not a safety guarantee; unsafe precedes success",
        reward_abi=REWARD_ABI,
    )


def event_aware_candidate_b_spec() -> RewardSpec:
    """Reward B: fixed-task + progress + clearance025 under event_aware_v1."""
    _ = event_aware_reward_identity(CANDIDATE_B_REWARD_ID)
    return RewardSpec(
        reward_id=CANDIDATE_B_REWARD_ID,
        source="# EVENT_AWARE_V1 — fixed_task_v0 + progress_clip025 + clearance025_v0\n",
        family="event_aware_fixed_task",
        relabelable=True,
        required_fields=(
            "pre_obs", "action", "next_obs",
            "success", "sim_collision", "geometric_overlap",
            "timeout", "terminated", "truncated", "minimum_clearance",
        ),
        notes="Not PBRS; not a safety guarantee; clearance coeff is a research proposal",
        reward_abi=REWARD_ABI,
    )


def event_aware_candidate_c_spec() -> RewardSpec:
    """Reward C: fixed-task + progress + quadratic clearance + stall under event_aware_v1."""
    _ = event_aware_reward_identity(CANDIDATE_C_REWARD_ID)
    return RewardSpec(
        reward_id=CANDIDATE_C_REWARD_ID,
        source="# EVENT_AWARE_V1 — fixed_task_v0 + progress_clip025 + quadclear03 + stall005_v0\n",
        family="event_aware_fixed_task",
        relabelable=True,
        required_fields=(
            "pre_obs", "action", "next_obs",
            "success", "sim_collision", "geometric_overlap",
            "timeout", "terminated", "truncated", "minimum_clearance",
        ),
        notes=(
            "Adapted from catalog hist_llm_r60369b51; geometric archive terminals excluded; "
            "not PBRS; not a safety guarantee; coefficients are research proposals"
        ),
        reward_abi=REWARD_ABI,
    )


def event_aware_candidate_e_spec() -> RewardSpec:
    """Reward E: fixed-task + progress + clearance@0.5 + velocity align under event_aware_v1."""
    from cardx.event_reward import CANDIDATE_E_REWARD_ID

    _ = event_aware_reward_identity(CANDIDATE_E_REWARD_ID)
    return RewardSpec(
        reward_id=CANDIDATE_E_REWARD_ID,
        source="# EVENT_AWARE_V1 — fixed_task_v0 + progress_clip025 + clear05 + velalign01_v0\n",
        family="event_aware_fixed_task",
        relabelable=True,
        required_fields=(
            "pre_obs", "action", "next_obs",
            "success", "sim_collision", "geometric_overlap",
            "timeout", "terminated", "truncated", "minimum_clearance",
        ),
        notes=(
            "Adapted from catalog hist_llm_r27011545; geometric early terminals excluded; "
            "progress uses CARD-X clip025; not PBRS; not a safety guarantee"
        ),
        reward_abi=REWARD_ABI,
    )


def _independent_panel_spec(reward_id: str, source_line: str, notes: str) -> RewardSpec:
    from cardx.independent_panel_rewards import CATALOG_LINEAGE

    _ = event_aware_reward_identity(reward_id)
    lineage = CATALOG_LINEAGE[reward_id]
    return RewardSpec(
        reward_id=reward_id,
        source=source_line,
        family=f"event_aware_independent_panel:{lineage['family']}",
        relabelable=True,
        required_fields=(
            "pre_obs", "action", "next_obs",
            "success", "sim_collision", "geometric_overlap",
            "timeout", "terminated", "truncated", "minimum_clearance",
        ),
        notes=notes,
        reward_abi=REWARD_ABI,
    )


def event_aware_iv_a_spec() -> RewardSpec:
    from cardx.independent_panel_rewards import IV_A_REWARD_ID

    return _independent_panel_spec(
        IV_A_REWARD_ID,
        "# EVENT_AWARE_V1 — IV_A ctrl_dense_progress adapted (fixed_task + unclipped progress)\n",
        "Adapted from catalog ctrl_dense_progress; missing-pre_obs zero removed (reject); not PBRS",
    )


def event_aware_iv_b_spec() -> RewardSpec:
    from cardx.independent_panel_rewards import IV_B_REWARD_ID

    return _independent_panel_spec(
        IV_B_REWARD_ID,
        "# EVENT_AWARE_V1 — IV_B ctrl_goal_oriented adapted (fixed_task + distance shaping)\n",
        "Adapted from catalog ctrl_goal_oriented; geometric +10 success removed; not PBRS",
    )


def event_aware_iv_c_spec() -> RewardSpec:
    from cardx.independent_panel_rewards import IV_C_REWARD_ID

    return _independent_panel_spec(
        IV_C_REWARD_ID,
        "# EVENT_AWARE_V1 — IV_C ctrl_safety_oriented adapted (fixed_task + discomfort hinge)\n",
        "Adapted from catalog ctrl_safety_oriented; archived clear<0/-20 removed; not PBRS",
    )


def event_aware_iv_d_spec() -> RewardSpec:
    from cardx.independent_panel_rewards import IV_D_REWARD_ID

    return _independent_panel_spec(
        IV_D_REWARD_ID,
        "# EVENT_AWARE_V1 — IV_D hist_llm_r94a8d024 adapted (fixed_task + progress/clear/stall)\n",
        "Adapted from catalog hist_llm_r94a8d024; archived geometric +/- terminals removed; not PBRS",
    )


def event_aware_spec_for(reward_id: str) -> RewardSpec:
    """Resolve RewardSpec for any supported event_aware_v1 reward_id."""
    from cardx.event_reward import (
        CANDIDATE_B_REWARD_ID,
        CANDIDATE_C_REWARD_ID,
        CANDIDATE_E_REWARD_ID,
        REFERENCE_REWARD_ID,
    )
    from cardx.independent_panel_rewards import (
        IV_A_REWARD_ID,
        IV_B_REWARD_ID,
        IV_C_REWARD_ID,
        IV_D_REWARD_ID,
    )

    mapping = {
        REFERENCE_REWARD_ID: event_aware_reference_spec,
        CANDIDATE_B_REWARD_ID: event_aware_candidate_b_spec,
        CANDIDATE_C_REWARD_ID: event_aware_candidate_c_spec,
        CANDIDATE_E_REWARD_ID: event_aware_candidate_e_spec,
        IV_A_REWARD_ID: event_aware_iv_a_spec,
        IV_B_REWARD_ID: event_aware_iv_b_spec,
        IV_C_REWARD_ID: event_aware_iv_c_spec,
        IV_D_REWARD_ID: event_aware_iv_d_spec,
    }
    if reward_id not in mapping:
        raise ValueError(f"Unsupported event_aware reward_id for RewardSpec: {reward_id}")
    return mapping[reward_id]()


class RelabelCache:
    """Immutable transition facts + reward-specific float32 labels keyed by (tid, reward_sha)."""

    def __init__(self, spec: RewardSpec):
        spec.ensure_relabelable()
        self.spec = spec
        self._digest = spec.source_sha256
        self._event_aware: EventAwareReward | None = None
        self._modular_call = None
        self._evaluate = None
        if spec.modular_spec_sha256 is not None:
            from cardx.h4.composer import make_modular_callable
            from cardx.h4.contracts import parse_modular_spec

            # Modular binding; live requires sealed authorization via h2_reward_spec_for_live.
            mspec = parse_modular_spec(
                spec.modular_json or "",
                allow_archive_only=("legacy_absolute_alignment@1" in (spec.modular_json or "")),
            )
            if mspec.content_digest() != spec.modular_spec_sha256:
                raise RelabelError("modular_spec_sha256 mismatch vs modular_json")
            self._modular_call = make_modular_callable(mspec)
        elif spec.reward_abi == REWARD_ABI:
            self._event_aware = make_event_aware_reward(spec.reward_id)
        else:
            self._evaluate = compile_numeric_reward(spec.source)
        self._cache: dict[tuple[str, str], np.float32] = {}
        self.hits = 0
        self.misses = 0
        self.rejects = 0

    def __getstate__(self) -> dict[str, Any]:
        return {
            "spec": self.spec,
            "cache": dict(self._cache),
            "hits": self.hits,
            "misses": self.misses,
            "rejects": self.rejects,
        }

    def __setstate__(self, state: dict[str, Any]) -> None:
        self.__init__(state["spec"])
        self._cache = dict(state.get("cache") or {})
        self.hits = int(state.get("hits", 0))
        self.misses = int(state.get("misses", 0))
        self.rejects = int(state.get("rejects", 0))

    @property
    def reward_sha256(self) -> str:
        return self._digest

    def invalidate(self) -> None:
        self._cache.clear()
        self.hits = self.misses = 0

    def export_state(self) -> dict[str, Any]:
        return {
            "reward_id": self.spec.reward_id,
            "reward_sha256": self.reward_sha256,
            "reward_abi": self.spec.reward_abi,
            "family": self.spec.family,
            "cache_size": len(self._cache),
            "hits": self.hits,
            "misses": self.misses,
            "rejects": self.rejects,
            "entries": {f"{tid}|{rsha}": float(val) for (tid, rsha), val in self._cache.items()},
        }

    def load_state(self, state: Mapping[str, Any]) -> None:
        if state.get("reward_sha256") != self.reward_sha256:
            raise RelabelError("Cache reward identity mismatch; refusing to load")
        if state.get("reward_abi", self.spec.reward_abi) != self.spec.reward_abi:
            raise RelabelError("Cache reward ABI mismatch")
        entries = state["entries"]
        if state.get("cache_size", len(entries)) != len(entries):
            raise RelabelError("Cache entry count mismatch")
        counters = [state.get(k, 0) for k in ("hits", "misses", "rejects")]
        if any(type(n) is not int or n < 0 for n in counters):
            raise RelabelError("Invalid cache counters")
        restored = {}
        for key, value in entries.items():
            tid, _, rsha = key.partition("|")
            if not tid or rsha != self.reward_sha256:
                raise RelabelError("Corrupt cache key reward identity")
            if type(value) not in (int, float) or not abs(value) <= float(np.finfo(np.float32).max):
                raise RelabelError("Invalid cached reward")
            restored[(tid, rsha)] = np.float32(value)
        self._cache = restored
        self.hits, self.misses, self.rejects = counters

    def label(
        self,
        *,
        transition_id: str,
        pre_obs: np.ndarray,
        action: np.ndarray,
        next_obs: np.ndarray,
        require_pre_obs: bool = True,
        events: Mapping[str, Any] | None = None,
    ) -> np.float32:
        key = (transition_id, self.reward_sha256)
        cached = self._cache.get(key)
        if cached is not None:
            self.hits += 1
            return cached
        self.misses += 1
        if require_pre_obs and pre_obs is None:
            self.rejects += 1
            raise RelabelError("Missing pre_obs required for relabel")
        try:
            if self._modular_call is not None or self._event_aware is not None:
                if events is None:
                    raise RelabelError("event_aware_v1 relabel requires canonical events")
                canon = events_from_archive_row(
                    success=bool(events["success"]),
                    native_collision=bool(events["native_collision"]),
                    geometric_overlap=bool(events["geometric_overlap"]),
                    timeout=bool(events["timeout"]),
                    terminated=bool(events["terminated"]),
                    truncated=bool(events["truncated"]),
                    minimum_clearance=float(events["minimum_clearance"]),
                )
                if self._modular_call is not None:
                    total, _comps = self._modular_call(pre_obs, action, next_obs, canon)
                    value = np.float32(_scalar_reward(total))
                else:
                    raw = self._event_aware(pre_obs, action, next_obs, canon)
                    value = np.float32(_scalar_reward(raw))
            else:
                raw = self._evaluate(pre_obs, action, next_obs)
                value = np.float32(_scalar_reward(raw))
        except (RelabelError, RewardEvaluationError, ValueError, TypeError, KeyError) as exc:
            self.rejects += 1
            raise RelabelError(str(exc)) from exc
        if not np.isfinite(value):
            self.rejects += 1
            raise RelabelError("Non-finite relabeled reward")
        self._cache[key] = value
        return value

    def label_batch(self, bank, indices: np.ndarray) -> np.ndarray:
        out = np.empty(len(indices), dtype=np.float32)
        for i, idx in enumerate(indices):
            tid = bank.transition_id(int(idx))
            cached = self._cache.get((tid, self._digest))
            if cached is not None:
                self.hits += 1
                out[i] = cached
                continue
            events = None
            if self._event_aware is not None or self._modular_call is not None:
                events = bank.canonical_events(int(idx))
            out[i] = self.label(
                transition_id=tid,
                pre_obs=bank.pre_obs[idx],
                action=bank.actions[idx],
                next_obs=bank.next_obs[idx],
                events=events,
            )
        return out

    def parity_against_stored(
        self,
        *,
        transition_id: str,
        pre_obs: np.ndarray,
        action: np.ndarray,
        next_obs: np.ndarray,
        stored_sac_reward: float,
        events: Mapping[str, Any] | None = None,
    ) -> bool:
        """True iff float32(relabel) == float32(stored). Used for identical-reward checks."""
        value = self.label(
            transition_id=transition_id,
            pre_obs=pre_obs,
            action=action,
            next_obs=next_obs,
            events=events,
        )
        return bool(value == np.float32(stored_sac_reward))
