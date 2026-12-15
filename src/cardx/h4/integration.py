"""Minimal H1/H2 integration helpers for sealed modular rewards."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Mapping

from cardx.event_reward import REWARD_ABI, CanonicalEvents, fixed_task_reward
from cardx.experience.relabel import RewardSpec, h4_modular_reward_spec
from cardx.h4.composer import (
    IDENTITY_VERSION,
    composer_source_digest,
    fixed_task_contract_digest,
    frozen_registry_manifest,
    launch_authorization_metadata,
    make_modular_callable,
    modular_reward_identity,
    registry_digest,
)
from cardx.h4.contracts import ModularRewardSpec, ModularSpecError, parse_modular_spec, reject_live_launch

COMPLETE_SUFFIX = ".complete"
IDENTITY_SUFFIX = ".identity.json"


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _atomic_write_text(path: Path, text: str) -> None:
    _atomic_write_bytes(path, text.encode("utf-8"))


def seal_modular_artifact(
    spec: ModularRewardSpec | Mapping[str, Any] | str,
    path: Path | str,
    *,
    allow_archive_only: bool = False,
    reward_id: str | None = None,
    overwrite: bool = False,
) -> dict[str, str]:
    """Atomically publish modular JSON + identity receipt + completeness marker."""
    path = Path(path)
    receipt_path = path.with_suffix(path.suffix + IDENTITY_SUFFIX.replace(".json", "") + ".json")
    # Normalize: reward.json + reward.json.identity.json
    receipt_path = Path(str(path) + ".identity.json")
    complete_path = Path(str(path) + COMPLETE_SUFFIX)
    if path.exists() and not overwrite:
        raise ModularSpecError("sealed artifact already exists; overwrite forbidden")
    if isinstance(spec, ModularRewardSpec):
        mspec = spec
    else:
        mspec = parse_modular_spec(spec, allow_archive_only=allow_archive_only)
    identity = modular_reward_identity(mspec, reward_id=reward_id)
    receipt = {
        "identity_version": IDENTITY_VERSION,
        "identity": identity,
        "registry": frozen_registry_manifest(),
        "registry_sha256": registry_digest(),
        "composer_source_sha256": composer_source_digest(),
        "fixed_task_contract_sha256": fixed_task_contract_digest(),
        "spec_sha256": mspec.content_digest(),
        "artifact": str(path).replace("\\", "/"),
        "reward_id": identity["reward_id"],
    }
    # Publish incomplete → files → complete marker (fail-closed readers require marker)
    if complete_path.exists():
        complete_path.unlink()
    _atomic_write_bytes(path, mspec.canonical_bytes())
    _atomic_write_text(receipt_path, json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    _atomic_write_text(complete_path, json.dumps({"complete": True, "spec_sha256": mspec.content_digest()}, sort_keys=True))
    return identity


def verify_sealed_modular_artifact(
    path: Path | str,
    *,
    allow_archive_only: bool = False,
    expected_identity: Mapping[str, str] | None = None,
    expected_spec_sha256: str | None = None,
) -> tuple[ModularRewardSpec, dict[str, Any]]:
    """Strict verify: completeness + JSON + identity receipt + executable digests."""
    path = Path(path)
    receipt_path = Path(str(path) + ".identity.json")
    complete_path = Path(str(path) + COMPLETE_SUFFIX)
    if not complete_path.is_file():
        raise ModularSpecError("sealed artifact incomplete: missing completeness marker")
    if not path.is_file() or not receipt_path.is_file():
        raise ModularSpecError("sealed artifact missing JSON or identity receipt")
    text = path.read_text(encoding="utf-8")
    mspec = parse_modular_spec(text, allow_archive_only=allow_archive_only)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("spec_sha256") != mspec.content_digest():
        raise ModularSpecError("sealed artifact spec digest mismatch vs receipt")
    if expected_spec_sha256 is not None and mspec.content_digest() != expected_spec_sha256:
        raise ModularSpecError("sealed artifact spec digest mismatch vs expected")
    recomputed = modular_reward_identity(mspec, reward_id=receipt.get("reward_id"))
    stored_identity = receipt.get("identity") or {}
    for key in (
        "composer_sha256",
        "spec_sha256",
        "registry_sha256",
        "kernel_source_sha256",
        "composer_source_sha256",
        "fixed_task_contract_sha256",
        "identity_version",
    ):
        if str(stored_identity.get(key)) != str(recomputed.get(key)):
            raise ModularSpecError(f"sealed identity field mismatch: {key}")
    if receipt.get("registry_sha256") != registry_digest():
        raise ModularSpecError("sealed registry digest mismatch vs runtime")
    if receipt.get("composer_source_sha256") != composer_source_digest():
        raise ModularSpecError("sealed composer source digest mismatch vs runtime")
    if receipt.get("fixed_task_contract_sha256") != fixed_task_contract_digest():
        raise ModularSpecError("sealed fixed_task contract digest mismatch vs runtime")
    if expected_identity is not None:
        if str(expected_identity.get("composer_sha256")) != str(recomputed.get("composer_sha256")):
            raise ModularSpecError("sealed artifact does not match expected reward identity")
    return mspec, {"identity": recomputed, "receipt": receipt}


def load_modular_reward_spec_from_artifact(
    path: Path | str,
    *,
    allow_archive_only: bool = False,
    reward_id: str | None = None,
    expected_identity: Mapping[str, str] | None = None,
    expected_spec_sha256: str | None = None,
) -> RewardSpec:
    """Reconstruct RewardSpec only after sealed verification (no silent recompute-accept)."""
    mspec, meta = verify_sealed_modular_artifact(
        path,
        allow_archive_only=allow_archive_only,
        expected_identity=expected_identity,
        expected_spec_sha256=expected_spec_sha256,
    )
    rid = reward_id or meta["identity"]["reward_id"]
    return h4_modular_reward_spec(
        mspec.canonical_bytes().decode("utf-8"),
        reward_id=rid,
        artifact=str(path),
        allow_archive_only=allow_archive_only,
    )


class ModularEventAwareReward:
    """event_aware_v1 ABI surface backed by sealed ModularRewardSpec."""

    def __init__(self, spec: ModularRewardSpec, *, reward_id: str | None = None):
        if not getattr(spec, "_validated", False):
            raise ModularSpecError("ModularRewardSpec must be validated")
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
    path: Path | str,
    *,
    allow_archive_only: bool = False,
    reward_id: str | None = None,
    expected_identity: Mapping[str, str] | None = None,
) -> ModularEventAwareReward:
    mspec, meta = verify_sealed_modular_artifact(
        path, allow_archive_only=allow_archive_only, expected_identity=expected_identity
    )
    rid = reward_id or meta["identity"]["reward_id"]
    return ModularEventAwareReward(mspec, reward_id=rid)


def assert_reward_digest_unchanged(expected_sha256: str, reward_spec: RewardSpec) -> None:
    if reward_spec.source_sha256 != expected_sha256:
        raise ModularSpecError(
            f"changed-reward continuation rejected: {reward_spec.source_sha256} != {expected_sha256}"
        )


def h4_modular_authorization_admissible(authorization: Mapping[str, Any]) -> bool:
    """Coherent contract: H2 live/smoke owner scope + nested H4 qualification.

    Standalone ``H4_LIVE_ENGINEERING_QUALIFICATION`` is intentionally NOT sufficient for
    the H2 ``LiveExecutionAdapter`` owner (reproduced mismatch). Modular live requires:

    - ``scope == H2_LIVE_OR_SMOKE``
    - ``h4_qualification == H4_LIVE_ENGINEERING_QUALIFICATION``
    - ``modular_live_enabled is True``
    """
    if authorization.get("modular_live_enabled") is not True:
        return False
    if authorization.get("scope") != "H2_LIVE_OR_SMOKE":
        return False
    if authorization.get("h4_qualification") != "H4_LIVE_ENGINEERING_QUALIFICATION":
        return False
    return True


def admit_authorized_modular_live(
    *,
    authorization: Mapping[str, Any],
    modular_artifact: Path | str,
    candidate_id: str | None = None,
) -> RewardSpec:
    """Admit modular live only when sealed coherent authorization matches artifact identity.

    Multi-candidate smoke may declare per-candidate identities under
    ``modular_by_candidate[candidate_id]``; otherwise top-level fields apply.
    """
    if not h4_modular_authorization_admissible(authorization):
        # Preserve fail-closed message for unauthorized / mismatched scopes.
        if authorization.get("scope") == "H4_LIVE_ENGINEERING_QUALIFICATION":
            raise ModularSpecError(
                "H4_LIVE_LAUNCH_FORBIDDEN: standalone H4 scope is not admissible via H2 owner; "
                "require scope=H2_LIVE_OR_SMOKE with h4_qualification=H4_LIVE_ENGINEERING_QUALIFICATION"
            )
        if authorization.get("scope") == "H2_LIVE_OR_SMOKE" and authorization.get("h4_qualification") != "H4_LIVE_ENGINEERING_QUALIFICATION":
            raise ModularSpecError(
                "H4_LIVE_LAUNCH_FORBIDDEN: H2 scope missing h4_qualification="
                "H4_LIVE_ENGINEERING_QUALIFICATION"
            )
        reject_live_launch()
    expected = authorization.get("modular_reward_identity")
    expected_spec = authorization.get("modular_spec_sha256")
    expected_path = authorization.get("modular_artifact")
    by_cand = authorization.get("modular_by_candidate") or {}
    if candidate_id and candidate_id in by_cand:
        entry = by_cand[candidate_id]
        if not isinstance(entry, Mapping):
            raise ModularSpecError(f"modular_by_candidate[{candidate_id}] malformed")
        expected = entry.get("identity") or entry.get("modular_reward_identity")
        expected_spec = entry.get("spec_sha256") or entry.get("modular_spec_sha256")
        expected_path = entry.get("artifact") or entry.get("modular_artifact")
    if not isinstance(expected, Mapping) or not expected.get("composer_sha256"):
        raise ModularSpecError("authorization missing modular_reward_identity")
    if expected_path and Path(expected_path).resolve() != Path(modular_artifact).resolve():
        raise ModularSpecError("modular_artifact path does not match sealed authorization")
    return load_modular_reward_spec_from_artifact(
        modular_artifact,
        allow_archive_only=False,
        reward_id=str(expected.get("reward_id")) if expected.get("reward_id") else None,
        expected_identity=expected,
        expected_spec_sha256=str(expected_spec) if expected_spec else None,
    )


def h2_reward_spec_for_live(
    reward_id: str,
    *,
    modular_artifact: str | None = None,
    authorization: Mapping[str, Any] | None = None,
    candidate_id: str | None = None,
) -> RewardSpec:
    """H2 live path: legacy IDs, or narrow sealed modular admission when authorized."""
    if modular_artifact is not None or reward_id.startswith("h4_modular_v1"):
        if authorization is None:
            reject_live_launch()
        return admit_authorized_modular_live(
            authorization=authorization,
            modular_artifact=modular_artifact or "",
            candidate_id=candidate_id,
        )
    from cardx.h2.live_train import reward_spec_for

    return reward_spec_for(reward_id)


def protected_event_contract_probe(events: CanonicalEvents) -> dict[str, Any]:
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
        "identity_version": IDENTITY_VERSION,
        "live_launch": "sealed_authorization_only",
        "paths": {
            "EventAware_surface": "cardx.h4.integration.ModularEventAwareReward",
            "RewardSpec": "cardx.experience.relabel.h4_modular_reward_spec",
            "RelabelCache": "cardx.experience.relabel.RelabelCache (modular_json binding)",
            "H2_registry_live": "cardx.h4.integration.h2_reward_spec_for_live + admit_authorized_modular_live",
            "checkpoint_sidecar": "reward_sha256 / reward_abi mismatch rejects restore",
            "fresh_process": "verify_sealed_modular_artifact then load",
        },
        "preserves": [
            "unsafe_-20_precedence",
            "success_+10_when_not_unsafe",
            "timeout_truncation_bootstrap_masks_unchanged",
            "legacy_reward_hashes_unchanged",
        ],
        "launch_metadata_separate": launch_authorization_metadata(authorized=False),
        "no_second_engine": True,
    }
