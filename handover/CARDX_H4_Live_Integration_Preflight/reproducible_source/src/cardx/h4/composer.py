"""H4 modular composer: fixed_task_v0 + ordered weighted terms (event_aware_v1 ABI)."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from cardx.event_reward import (
    FIXED_TASK_VERSION,
    REWARD_ABI,
    CanonicalEvents,
    fixed_task_reward,
)
from cardx.h4.components import eval_component
from cardx.h4.contracts import (
    ARCHIVE_ONLY,
    REGISTRY_VERSION,
    SCHEMA_VERSION,
    ModularRewardSpec,
    ModularSpecError,
    parse_modular_spec,
    registry_manifest,
)
from cardx.reward import _scalar_reward

_KERNEL_PATH = Path(__file__).resolve().parent / "components.py"


def kernel_source_text() -> str:
    return _KERNEL_PATH.read_text(encoding="utf-8")


def frozen_registry_manifest() -> dict[str, Any]:
    return registry_manifest(kernel_source=kernel_source_text())


def registry_digest() -> str:
    man = frozen_registry_manifest()
    return sha256(
        json.dumps(man, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


def compose_modular_reward(
    pre_obs,
    action,
    next_obs,
    events: CanonicalEvents,
    *,
    spec: ModularRewardSpec,
    telemetry: bool = False,
) -> tuple[float, dict[str, float]] | tuple[float, dict[str, float], dict[str, Any]]:
    """R = fixed_task + sum_i weight_i * raw_i; shaping suppressed on unsafe/success.

    Arithmetic: float64 left-to-right, then _scalar_reward / float32 replay cast at call site.
    """
    _ = action
    fixed, tag = fixed_task_reward(events)
    protected = bool(events.unsafe_event or events.success)
    components: dict[str, float] = {
        "fixed_task": float(fixed),
        "tag_unsafe": 1.0 if tag == "unsafe" else 0.0,
        "tag_step_safe_success": 1.0 if tag == "step_safe_success" else 0.0,
    }
    telem: dict[str, Any] = {
        "protected": protected,
        "suppressed_terms": 0,
        "terms": {},
    }
    total = float(fixed)
    for term in spec.components:
        raw = 0.0
        weighted = 0.0
        if protected:
            telem["suppressed_terms"] += 1
            components[f"raw::{term.component}"] = 0.0
            components[f"w::{term.component}"] = 0.0
        else:
            raw = float(
                eval_component(
                    term.component,
                    pre_obs=pre_obs,
                    next_obs=next_obs,
                    events=events,
                    params=term.params,
                )
            )
            weighted = float(term.weight) * raw
            total = float(total + weighted)
            components[f"raw::{term.component}"] = raw
            components[f"w::{term.component}"] = weighted
        if telemetry:
            telem["terms"][term.component] = {
                "raw": raw,
                "weight": float(term.weight),
                "weighted": weighted,
                "suppressed": protected,
            }
    total_s = float(_scalar_reward(total))
    if telemetry:
        return total_s, components, telem
    return total_s, components


def modular_reward_identity(
    spec: ModularRewardSpec,
    *,
    reward_id: str | None = None,
) -> dict[str, str]:
    """Content-addressed identity; does not mutate legacy reward hashes."""
    rid = reward_id or f"h4_modular_v1__{spec.content_digest()[:16]}"
    payload = {
        "reward_abi": REWARD_ABI,
        "fixed_task_version": FIXED_TASK_VERSION,
        "representation": SCHEMA_VERSION,
        "registry_version": REGISTRY_VERSION,
        "reward_id": rid,
        "spec_sha256": spec.content_digest(),
        "registry_sha256": registry_digest(),
        "kernel_source_sha256": frozen_registry_manifest()["kernel_source_sha256"],
        "live_launch": "forbidden_offline_only",
    }
    digest = sha256(repr(sorted(payload.items())).encode("utf-8")).hexdigest()
    out = {k: str(v) for k, v in payload.items()}
    out["composer_sha256"] = digest
    return out


def make_modular_callable(spec: ModularRewardSpec):
    """event_aware_v1-compatible callable (total, components). Fail-closed for live."""

    def _call(pre_obs, action, next_obs, events: CanonicalEvents):
        total, components = compose_modular_reward(
            pre_obs, action, next_obs, events, spec=spec, telemetry=False
        )
        return total, components

    _call.reward_abi = REWARD_ABI  # type: ignore[attr-defined]
    _call.modular_spec_digest = spec.content_digest()  # type: ignore[attr-defined]
    _call.identity = modular_reward_identity(spec)  # type: ignore[attr-defined]
    return _call


def resolve_modular_spec_artifact(path: Path | str, *, allow_archive_only: bool = False) -> ModularRewardSpec:
    text = Path(path).read_text(encoding="utf-8")
    return parse_modular_spec(text, allow_archive_only=allow_archive_only)


SLOT_TO_LEGACY_ID = {
    "A": "fixed_task_v0__progress_clip025_v0",
    "B": "fixed_task_v0__progress_clip025_clearance025_v0",
    "C": "fixed_task_v0__progress_clip025_quadclear03_stall005_v0",
    "E": "fixed_task_v0__progress_clip025_clear05_velalign01_v0",
    "IV_A": "event_aware_v1__iv_a_ctrl_dense_progress_v0",
    "IV_B": "event_aware_v1__iv_b_ctrl_goal_oriented_v0",
    "IV_C": "event_aware_v1__iv_c_ctrl_safety_oriented_v0",
    "IV_D": "event_aware_v1__iv_d_hist_llm_r94a8d024_v0",
}


def archived_modular_specs() -> dict[str, ModularRewardSpec]:
    from cardx.h4.contracts import load_archived_mapping

    return load_archived_mapping()


def assert_no_archive_in_proposals(spec: ModularRewardSpec) -> None:
    for t in spec.components:
        if t.component in ARCHIVE_ONLY:
            raise ModularSpecError("archive-only component in proposal")
