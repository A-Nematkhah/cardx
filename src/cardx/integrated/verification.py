"""Finalist verification state machine — provisional ≠ verified."""
from __future__ import annotations

from enum import Enum
from typing import Any, Mapping, Optional

from cardx.h2.contracts import VERIFY_EPISODES, VERIFY_MAX_UNSAFE, VERIFY_MIN_CLEAN
from cardx.h5.contracts import H5Error


class FinalistStatus(str, Enum):
    NONE = "NONE"
    PROVISIONAL_FINALIST = "PROVISIONAL_FINALIST"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    VERIFIED = "VERIFIED"
    ABSTAINED = "ABSTAINED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"


def bind_provisional_finalist(
    *,
    candidate_id: str,
    checkpoint_digest: str,
    executable_sha256: str,
    reward_spec_sha256: str,
    train_age: int,
) -> dict[str, Any]:
    if not candidate_id or not checkpoint_digest or not executable_sha256 or not reward_spec_sha256:
        raise H5Error("provisional finalist requires candidate, checkpoint, and reward identities")
    return {
        "status": FinalistStatus.PROVISIONAL_FINALIST.value,
        "candidate_id": candidate_id,
        "checkpoint_digest": checkpoint_digest,
        "executable_sha256": executable_sha256,
        "reward_spec_sha256": reward_spec_sha256,
        "train_age": int(train_age),
        "selected_policy": False,
        "authorizes_release": False,
    }


def begin_verification(provisional: Mapping[str, Any]) -> dict[str, Any]:
    if provisional.get("status") != FinalistStatus.PROVISIONAL_FINALIST.value:
        raise H5Error("verification requires PROVISIONAL_FINALIST")
    out = dict(provisional)
    out["status"] = FinalistStatus.VERIFICATION_PENDING.value
    return out


def apply_verification_evidence(
    pending: Mapping[str, Any],
    *,
    candidate_id: str,
    checkpoint_digest: str,
    executable_sha256: str,
    reward_spec_sha256: str,
    clean: int,
    unsafe: int,
    episodes: int,
    settlement_status: str,
    scenario_count: int,
) -> dict[str, Any]:
    """Bind independent verification; failure never releases a runner-up."""
    if pending.get("status") != FinalistStatus.VERIFICATION_PENDING.value:
        raise H5Error("apply_verification requires VERIFICATION_PENDING")
    if candidate_id != pending.get("candidate_id"):
        raise H5Error("verification candidate mismatch")
    if checkpoint_digest != pending.get("checkpoint_digest"):
        raise H5Error("verification checkpoint mismatch")
    if executable_sha256 != pending.get("executable_sha256"):
        raise H5Error("verification executable identity mismatch")
    if reward_spec_sha256 != pending.get("reward_spec_sha256"):
        raise H5Error("verification reward identity mismatch")
    if settlement_status != "complete":
        raise H5Error("verification settlement incomplete")
    if type(episodes) is not int or episodes != VERIFY_EPISODES or type(scenario_count) is not int:
        raise H5Error("verification requires the frozen independent panel size")
    if not isinstance(clean, int) or not isinstance(unsafe, int) or isinstance(clean, bool) or isinstance(unsafe, bool):
        raise H5Error("verification counts must be exact integers")
    if clean < 0 or unsafe < 0 or clean + unsafe > episodes:
        raise H5Error("impossible verification counts")
    if scenario_count != episodes:
        raise H5Error("verification scenario count mismatch")
    passed = clean >= VERIFY_MIN_CLEAN and unsafe <= VERIFY_MAX_UNSAFE
    out = dict(pending)
    out["verification_clean"] = clean
    out["verification_unsafe"] = unsafe
    out["verification_episodes"] = episodes
    out["runner_up_release"] = False
    out["authorizes_release"] = False
    out["selected_policy"] = False
    if passed:
        out["status"] = FinalistStatus.VERIFIED.value
        out["verification_passed"] = True
        # Smoke still must not publish policy even after VERIFIED.
        out["publish_policy"] = False
    else:
        out["status"] = FinalistStatus.VERIFICATION_FAILED.value
        out["verification_passed"] = False
    return out


def abstain(*, reason: str) -> dict[str, Any]:
    return {
        "status": FinalistStatus.ABSTAINED.value,
        "reason": reason,
        "selected_policy": False,
        "authorizes_release": False,
        "runner_up_release": False,
        "publish_policy": False,
        "candidate_id": None,
    }


def is_verified_selected(result: Mapping[str, Any]) -> bool:
    return result.get("status") == FinalistStatus.VERIFIED.value
