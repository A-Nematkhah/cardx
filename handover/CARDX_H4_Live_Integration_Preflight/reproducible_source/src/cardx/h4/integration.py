"""Minimal H1/H2 integration helpers for sealed modular rewards (live fail-closed)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from cardx.event_reward import REWARD_ABI, CanonicalEvents, fixed_task_reward
from cardx.experience.relabel import RewardSpec, h4_modular_reward_spec
from cardx.h4.composer import (
    compose_modular_reward,
    frozen_registry_manifest,
    make_modular_callable,
    modular_reward_identity,
    registry_digest,
)
from cardx.h4.contracts import ModularRewardSpec, ModularSpecError, parse_modular_spec, reject_live_launch


def seal_modular_artifact(
    spec: ModularRewardSpec | Mapping[str, Any] | str,
    path: Path | str,
    *,
    allow_archive_only: bool = False,
) -> dict[str, str]:
    """Write immutable modular artifact + identity receipt beside it."""
    path = Path(path)
    if isinstance(spec, ModularRewardSpec):
        mspec = spec
    else:
        mspec = parse_modular_spec(spec, allow_archive_only=allow_archive_only)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(mspec.canonical_bytes())
    identity = modular_reward_identity(mspec)
    receipt = {
        **identity,
        "registry": frozen_registry_manifest(),
        "registry_sha256": registry_digest(),
        "artifact": str(path).replace("\\", "/"),
    }
    receipt_path = path.with_suffix(path.suffix + ".identity.json")
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return identity


def load_modular_reward_spec_from_artifact(
    path: Path | str,
    *,
    allow_archive_only: bool = False,
    reward_id: str | None = None,
) -> RewardSpec:
    """Reconstruct RewardSpec from sealed JSON artifact (no process-local registry)."""
    text = Path(path).read_text(encoding="utf-8")
    return h4_modular_reward_spec(
        text,
        reward_id=reward_id,
        artifact=str(path),
        allow_archive_only=allow_archive_only,
    )


class ModularEventAwareReward:
    """event_aware_v1 ABI surface backed by sealed ModularRewardSpec."""

    def __init__(self, spec: ModularRewardSpec, *, reward_id: str | None = None):
        self.spec = spec
        self.abi = REWARD_ABI
        self.reward_id = reward_id or f"h4_modular_v1__{spec.content_digest()[:16]}"
        self.identity = modular_reward_identity(spec, reward_id=self.reward_id)
        self._call = make_modular_callable(spec)

    def __call__(self, pre_obs, action, next_obs, events: CanonicalEvents):
        return self._call(pre_obs, action, next_obs, events)

    def evaluate_scalar(self, pre_obs, action, next_obs, events: CanonicalEvents) -> float:
        from cardx.reward import _scalar_reward

        return _scalar_reward(self(pre_obs, action, next_obs, events))


def make_modular_event_aware_from_artifact(
    path: Path | str, *, allow_archive_only: bool = False, reward_id: str | None = None
) -> ModularEventAwareReward:
    text = Path(path).read_text(encoding="utf-8")
    spec = parse_modular_spec(text, allow_archive_only=allow_archive_only)
    return ModularEventAwareReward(spec, reward_id=reward_id)


def assert_reward_digest_unchanged(expected_sha256: str, reward_spec: RewardSpec) -> None:
    if reward_spec.source_sha256 != expected_sha256:
        raise ModularSpecError(
            f"changed-reward continuation rejected: {reward_spec.source_sha256} != {expected_sha256}"
        )


def h2_reward_spec_for_live(reward_id: str, *, modular_artifact: str | None = None) -> RewardSpec:
    """H2 live path: legacy IDs only. Modular requires separate authorization (fail-closed)."""
    if modular_artifact is not None or reward_id.startswith("h4_modular_v1"):
        reject_live_launch()
    from cardx.h2.live_train import reward_spec_for

    return reward_spec_for(reward_id)


def protected_event_contract_probe(events: CanonicalEvents) -> dict[str, Any]:
    """Document fixed_task precedence used by modular composer."""
    fixed, tag = fixed_task_reward(events)
    return {
        "fixed_task": fixed,
        "tag": tag,
        "unsafe_precedes_success": bool(events.unsafe_event),
        "shaping_suppressed": bool(events.unsafe_event or events.success),
    }


def integration_contract_receipt() -> dict[str, Any]:
    return {
        "abi": REWARD_ABI,
        "representation": "h4_modular_v1",
        "live_launch": "forbidden_until_authorization",
        "paths": {
            "EventAware_surface": "cardx.h4.integration.ModularEventAwareReward",
            "RewardSpec": "cardx.experience.relabel.h4_modular_reward_spec",
            "RelabelCache": "cardx.experience.relabel.RelabelCache (modular_json binding)",
            "H2_registry_live": "cardx.h4.integration.h2_reward_spec_for_live -> reject_live_launch",
            "checkpoint_sidecar": "reward_sha256 / reward_abi mismatch rejects restore",
            "fresh_process": "load_modular_reward_spec_from_artifact(sealed JSON)",
        },
        "preserves": [
            "unsafe_-20_precedence",
            "success_+10_when_not_unsafe",
            "timeout_truncation_bootstrap_masks_unchanged",
            "legacy_reward_hashes_unchanged",
        ],
        "no_second_engine": True,
    }
