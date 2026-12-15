"""H4 modular composer: fixed_task_v0 + ordered weighted terms (event_aware_v1 ABI)."""
from __future__ import annotations

import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

from cardx.event_reward import (
    FIXED_TASK_VERSION,
    REWARD_ABI,
    SUCCESS_REWARD,
    UNSAFE_PENALTY,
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

_H4_DIR = Path(__file__).resolve().parent
_KERNEL_PATH = _H4_DIR / "components.py"
_COMPOSER_PATH = _H4_DIR / "composer.py"
_EVENT_REWARD_PATH = Path(__file__).resolve().parents[1] / "event_reward.py"

# Versioned mathematical identity (authorization state is NOT part of this digest).
IDENTITY_VERSION = "h4_modular_identity_v2"
# Prior offline receipts used identity_version omitted / v1 (no composer/fixed_task source bind).
LEGACY_IDENTITY_NOTE = "h4_modular_identity_v1_offline_receipts_preserved_separately"


@lru_cache(maxsize=1)
def kernel_source_text() -> str:
    return _KERNEL_PATH.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def composer_source_text() -> str:
    return _COMPOSER_PATH.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def fixed_task_executable_contract() -> dict[str, Any]:
    """Frozen fixed_task_v0 executable contract (hashed once per process, not per step)."""
    src = _EVENT_REWARD_PATH.read_text(encoding="utf-8")
    return {
        "fixed_task_version": FIXED_TASK_VERSION,
        "unsafe_penalty": float(UNSAFE_PENALTY),
        "success_reward": float(SUCCESS_REWARD),
        "event_reward_module_sha256": sha256(src.encode("utf-8")).hexdigest(),
        "precedence": "unsafe_overrides_success",
    }


@lru_cache(maxsize=1)
def fixed_task_contract_digest() -> str:
    return sha256(
        json.dumps(
            fixed_task_executable_contract(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("utf-8")
    ).hexdigest()


@lru_cache(maxsize=1)
def composer_source_digest() -> str:
    return sha256(composer_source_text().encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def frozen_registry_manifest() -> dict[str, Any]:
    return registry_manifest(kernel_source=kernel_source_text())


@lru_cache(maxsize=1)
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
    """Mathematical identity v2: spec + registry + kernels + composer + fixed_task contract.

    Authorization / live-launch state is intentionally excluded so seal changes do not
    mutate the reward's mathematical identity. Legacy A/B/C/E/IV digests are untouched.
    """
    rid = reward_id or f"h4_modular_v1__{spec.content_digest()[:16]}"
    payload = {
        "identity_version": IDENTITY_VERSION,
        "reward_abi": REWARD_ABI,
        "fixed_task_version": FIXED_TASK_VERSION,
        "representation": SCHEMA_VERSION,
        "registry_version": REGISTRY_VERSION,
        "reward_id": rid,
        "spec_sha256": spec.content_digest(),
        "registry_sha256": registry_digest(),
        "kernel_source_sha256": frozen_registry_manifest()["kernel_source_sha256"],
        "composer_source_sha256": composer_source_digest(),
        "fixed_task_contract_sha256": fixed_task_contract_digest(),
    }
    digest = sha256(repr(sorted(payload.items())).encode("utf-8")).hexdigest()
    out = {k: str(v) for k, v in payload.items()}
    out["composer_sha256"] = digest  # execution identity digest name retained
    return out


def launch_authorization_metadata(*, authorized: bool, authorization_sha256: str | None = None) -> dict[str, str]:
    """Separate from mathematical identity — launch gate only."""
    return {
        "live_launch_authorized": "true" if authorized else "false",
        "authorization_sha256": str(authorization_sha256 or ""),
        "identity_version": IDENTITY_VERSION,
    }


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
