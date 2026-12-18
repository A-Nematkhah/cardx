"""Immutable episode-level FeedbackEvidence with strict operational binding."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from cardx.h5.contracts import FEEDBACK_SCHEMA_VERSION, H5Error, LOOK_SIZE

_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
_ISO_Z = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)

EVIDENCE_OPERATIONAL = "operational_verified"
EVIDENCE_RETROSPECTIVE = "retrospective_descriptive"
EVIDENCE_MOCK = "mock_fixture"
EVIDENCE_ENGINEERING_FIXTURE = "engineering_forced_fixture"


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _req_bool(row: Mapping[str, Any], key: str) -> bool:
    v = row.get(key)
    if isinstance(v, bool):
        return v
    if v in ("True", "False"):
        return v == "True"
    raise H5Error(f"missing/invalid boolean field: {key}")


def _req_float(row: Mapping[str, Any], key: str) -> float:
    if key not in row:
        raise H5Error(f"missing field: {key}")
    if isinstance(row[key], bool):
        raise H5Error(f"invalid float field: {key}")
    try:
        v = float(row[key])
    except (TypeError, ValueError) as exc:
        raise H5Error(f"invalid float field: {key}") from exc
    if not math.isfinite(v):
        raise H5Error(f"non-finite float field: {key}")
    return v


def _req_nonneg_int_exact(row: Mapping[str, Any], key: str) -> int:
    """Reject floats (including 0.9→0 truncation) and bools; accept exact int or digit str."""
    if key not in row:
        raise H5Error(f"missing field: {key}")
    v = row[key]
    if isinstance(v, bool):
        raise H5Error(f"invalid integer field: {key}")
    if isinstance(v, int):
        if v < 0:
            raise H5Error(f"{key} must be >= 0")
        return v
    if isinstance(v, float):
        raise H5Error(f"{key} must be an integer, not float")
    if isinstance(v, str) and v.isdigit():
        return int(v)
    raise H5Error(f"invalid integer field: {key}")


def _require_sha256_hex(value: str, *, label: str) -> str:
    if not isinstance(value, str) or not _HEX64.match(value):
        raise H5Error(f"{label} must be a 64-char hex digest (verified receipt identity)")
    return value.lower()


def _parse_cutoff(value: str) -> datetime:
    if not isinstance(value, str) or not _ISO_Z.match(value):
        raise H5Error("chronological_cutoff must be ISO-8601 with timezone")
    text = value.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError as exc:
        raise H5Error("chronological_cutoff parse failed") from exc


def recompute_unsafe(*, collision: bool, geometric_overlap_steps: int) -> bool:
    return bool(collision) or int(geometric_overlap_steps) > 0


def recompute_clean_success(*, success: bool, unsafe: bool) -> bool:
    return bool(success) and not bool(unsafe)


@dataclass(frozen=True)
class LookSummary:
    n: int
    clean: int
    unsafe: int
    safe_timeout: int
    negative_safe_timeout: int
    median_progress: float
    mean_progress: float
    case_ids: frozenset[tuple[str, str, str, str | None]]
    evidence_digest: str


@dataclass(frozen=True)
class FeedbackEvidence:
    """Paid, verified evidence binding for one review boundary (immutable)."""

    schema_version: str
    evidence_class: str
    run_id: str
    candidate_id: str
    reward_spec_sha256: str
    executable_sha256: str
    checkpoint_digest: str
    train_age: int
    population: str
    evaluation_receipt_sha256: str
    paid_receipt_sha256: str
    chronological_cutoff: str
    look_index: int
    episodes: tuple[Mapping[str, Any], ...]
    missing_fields: tuple[str, ...]
    evidence_digest: str
    review_boundary_id: str
    allows_operational_refinement: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "evidence_class": self.evidence_class,
            "run_id": self.run_id,
            "candidate_id": self.candidate_id,
            "reward_spec_sha256": self.reward_spec_sha256,
            "executable_sha256": self.executable_sha256,
            "checkpoint_digest": self.checkpoint_digest,
            "train_age": self.train_age,
            "population": self.population,
            "evaluation_receipt_sha256": self.evaluation_receipt_sha256,
            "paid_receipt_sha256": self.paid_receipt_sha256,
            "chronological_cutoff": self.chronological_cutoff,
            "look_index": self.look_index,
            "episodes": [dict(e) for e in self.episodes],
            "missing_fields": list(self.missing_fields),
            "evidence_digest": self.evidence_digest,
            "review_boundary_id": self.review_boundary_id,
            "allows_operational_refinement": self.allows_operational_refinement,
        }


def episode_case_identity(ep: Mapping[str, Any]) -> tuple[str, str, str, str | None]:
    return (
        str(ep["scenario_case"]),
        str(ep["effective_seed"]),
        str(ep["initial_state_sha256"]),
        ep.get("initial_observation_sha256"),
    )


def validate_episode_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize one paid episode; recompute unsafe/clean from facts."""
    required = (
        "scenario_case",
        "effective_seed",
        "initial_state_sha256",
        "success",
        "collision",
        "timeout",
        "geometric_overlap_steps",
        "normalized_goal_progress",
        "unsafe_episode",
        "clean_success",
    )
    missing = [k for k in required if k not in row]
    if missing:
        raise H5Error(f"missing episode fields: {missing}")

    success = _req_bool(row, "success")
    collision = _req_bool(row, "collision")
    timeout = _req_bool(row, "timeout")
    geo = _req_nonneg_int_exact(row, "geometric_overlap_steps")
    progress = _req_float(row, "normalized_goal_progress")
    unsafe = recompute_unsafe(collision=collision, geometric_overlap_steps=geo)
    clean = recompute_clean_success(success=success, unsafe=unsafe)
    if unsafe != _req_bool(row, "unsafe_episode"):
        raise H5Error("inconsistent unsafe_episode vs canonical facts")
    if clean != _req_bool(row, "clean_success"):
        raise H5Error("inconsistent clean_success vs canonical facts")
    return {
        "scenario_case": str(row["scenario_case"]),
        "effective_seed": str(row["effective_seed"]),
        "initial_state_sha256": str(row["initial_state_sha256"]),
        **({"initial_observation_sha256": _require_sha256_hex(
            row["initial_observation_sha256"], label="initial_observation_sha256",
        )} if "initial_observation_sha256" in row else {}),
        "success": success,
        "collision": collision,
        "timeout": timeout,
        "geometric_overlap_steps": geo,
        "normalized_goal_progress": progress,
        "unsafe_episode": unsafe,
        "clean_success": clean,
    }


def _evidence_body(
    *,
    evidence_class: str,
    run_id: str,
    candidate_id: str,
    reward_spec_sha256: str,
    executable_sha256: str,
    checkpoint_digest: str,
    train_age: int,
    population: str,
    evaluation_receipt_sha256: str,
    paid_receipt_sha256: str,
    chronological_cutoff: str,
    look_index: int,
    episodes: list[dict[str, Any]],
    missing_fields: Sequence[str],
    review_boundary_id: str,
    allows_operational_refinement: bool,
) -> dict[str, Any]:
    return {
        "schema_version": FEEDBACK_SCHEMA_VERSION,
        "evidence_class": evidence_class,
        "run_id": run_id,
        "candidate_id": candidate_id,
        "reward_spec_sha256": reward_spec_sha256,
        "executable_sha256": executable_sha256,
        "checkpoint_digest": checkpoint_digest,
        "train_age": int(train_age),
        "population": population,
        "evaluation_receipt_sha256": evaluation_receipt_sha256,
        "paid_receipt_sha256": paid_receipt_sha256,
        "chronological_cutoff": chronological_cutoff,
        "look_index": int(look_index),
        "episodes": episodes,
        "missing_fields": list(missing_fields),
        "review_boundary_id": review_boundary_id,
        "allows_operational_refinement": bool(allows_operational_refinement),
    }


def build_feedback_evidence(
    *,
    run_id: str,
    candidate_id: str,
    reward_spec_sha256: str,
    executable_sha256: str,
    checkpoint_digest: str,
    train_age: int,
    population: str,
    evaluation_receipt_sha256: str,
    paid_receipt_sha256: str,
    chronological_cutoff: str,
    look_index: int,
    episodes: Sequence[Mapping[str, Any]],
    review_boundary_id: str,
    evidence_class: str = EVIDENCE_MOCK,
    expected_reward_spec_sha256: str | None = None,
    expected_checkpoint_digest: str | None = None,
    expected_executable_sha256: str | None = None,
    missing_fields: Sequence[str] = (),
    expected_evidence_digest: str | None = None,
    trusted_resolution: Any | None = None,
    engineering_authorization: Mapping[str, Any] | None = None,
) -> FeedbackEvidence:
    """Build evidence. Operational class requires trusted store resolution — not caller hashes alone."""
    if evidence_class not in (
        EVIDENCE_OPERATIONAL,
        EVIDENCE_RETROSPECTIVE,
        EVIDENCE_MOCK,
        EVIDENCE_ENGINEERING_FIXTURE,
    ):
        raise H5Error(f"unsupported evidence_class: {evidence_class}")
    operational = evidence_class == EVIDENCE_OPERATIONAL
    engineering = evidence_class == EVIDENCE_ENGINEERING_FIXTURE
    if operational:
        if trusted_resolution is None:
            raise H5Error(
                "operational evidence requires trusted evidence resolution; "
                "caller-provided matching hashes alone are insufficient"
            )
        if getattr(trusted_resolution, "engineering_only", False):
            raise H5Error("engineering-only resolution cannot mint operational evidence")
        if population != "development":
            raise H5Error("operational evidence requires population=development")
        if missing_fields:
            raise H5Error("operational evidence cannot carry missing fields")
        reward_spec_sha256 = _require_sha256_hex(reward_spec_sha256, label="reward_spec_sha256")
        executable_sha256 = _require_sha256_hex(executable_sha256, label="executable_sha256")
        checkpoint_digest = _require_sha256_hex(checkpoint_digest, label="checkpoint_digest")
        evaluation_receipt_sha256 = _require_sha256_hex(
            evaluation_receipt_sha256, label="evaluation_receipt_sha256"
        )
        paid_receipt_sha256 = _require_sha256_hex(paid_receipt_sha256, label="paid_receipt_sha256")
        if evaluation_receipt_sha256 == paid_receipt_sha256:
            raise H5Error("evaluation and paid receipts must be distinct digests")
        _parse_cutoff(chronological_cutoff)
        if expected_reward_spec_sha256 is None or expected_checkpoint_digest is None:
            raise H5Error("operational evidence requires external expected checkpoint and reward identities")
        if expected_executable_sha256 is None:
            raise H5Error("operational evidence requires external expected executable identity")
        if trusted_resolution.checkpoint_digest != checkpoint_digest:
            raise H5Error("trusted resolution checkpoint mismatch")
        if trusted_resolution.evaluation_receipt_sha256 != evaluation_receipt_sha256:
            raise H5Error("trusted resolution evaluation mismatch")
        if trusted_resolution.paid_receipt_sha256 != paid_receipt_sha256:
            raise H5Error("trusted resolution settlement mismatch")
        if trusted_resolution.reward_spec_sha256 != reward_spec_sha256:
            raise H5Error("trusted resolution reward mismatch")
        if trusted_resolution.executable_sha256 != executable_sha256:
            raise H5Error("trusted resolution executable mismatch")
    elif engineering:
        if trusted_resolution is None or engineering_authorization is None:
            raise H5Error("engineering fixture requires trusted resolution and engineering authorization")
        if not engineering_authorization.get("engineering_only"):
            raise H5Error("engineering fixture missing engineering_only mark")
        if engineering_authorization.get("authorizes_policy_release"):
            raise H5Error("engineering fixture must not authorize policy release")
        if engineering_authorization.get("creates_scientific_evidence"):
            raise H5Error("engineering fixture must not create scientific evidence")
        if population != "development":
            raise H5Error("engineering fixture requires population=development")
        reward_spec_sha256 = _require_sha256_hex(reward_spec_sha256, label="reward_spec_sha256")
        executable_sha256 = _require_sha256_hex(executable_sha256, label="executable_sha256")
        checkpoint_digest = _require_sha256_hex(checkpoint_digest, label="checkpoint_digest")
        evaluation_receipt_sha256 = _require_sha256_hex(
            evaluation_receipt_sha256, label="evaluation_receipt_sha256"
        )
        paid_receipt_sha256 = _require_sha256_hex(paid_receipt_sha256, label="paid_receipt_sha256")
        _parse_cutoff(chronological_cutoff)
    else:
        # Retrospective/mock: do not invent operational authority; allow legacy schemas loosely.
        if not evaluation_receipt_sha256 or not paid_receipt_sha256:
            raise H5Error("paid/evaluation receipt digests required")
        if population not in ("development", "training_diagnostic"):
            raise H5Error(f"unsupported population: {population}")

    if expected_reward_spec_sha256 and expected_reward_spec_sha256 != reward_spec_sha256:
        raise H5Error("reward_spec digest mismatch vs external expected")
    if expected_checkpoint_digest and expected_checkpoint_digest != checkpoint_digest:
        raise H5Error("checkpoint digest mismatch vs external expected")
    if expected_executable_sha256 and expected_executable_sha256 != executable_sha256:
        raise H5Error("executable digest mismatch vs external expected")
    if len(episodes) != LOOK_SIZE:
        raise H5Error(f"expected exactly {LOOK_SIZE} paid episodes")
    if not review_boundary_id:
        raise H5Error("review_boundary_id required")

    normalized = [validate_episode_row(e) for e in episodes]
    if operational and normalized != [
        validate_episode_row(e) for e in trusted_resolution.evaluation_receipt["episodes"]
    ]:
        raise H5Error("episode outcomes differ from the resolved evaluation receipt")
    cases = [episode_case_identity(e)[:2] for e in normalized]
    if len(set(cases)) != LOOK_SIZE:
        raise H5Error("duplicate scenario identity in look")

    allows = bool(operational)  # engineering fixtures never authorize operational refinement
    body = _evidence_body(
        evidence_class=evidence_class,
        run_id=run_id,
        candidate_id=candidate_id,
        reward_spec_sha256=reward_spec_sha256,
        executable_sha256=executable_sha256,
        checkpoint_digest=checkpoint_digest,
        train_age=int(train_age),
        population=population,
        evaluation_receipt_sha256=evaluation_receipt_sha256,
        paid_receipt_sha256=paid_receipt_sha256,
        chronological_cutoff=chronological_cutoff,
        look_index=int(look_index),
        episodes=normalized,
        missing_fields=missing_fields,
        review_boundary_id=review_boundary_id,
        allows_operational_refinement=allows,
    )
    digest = sha256(_canonical_json(body).encode("utf-8")).hexdigest()
    if expected_evidence_digest is not None and expected_evidence_digest != digest:
        raise H5Error("evidence_digest mismatch vs recomputed canonical digest")

    frozen_eps = tuple(MappingProxyType(dict(e)) for e in normalized)
    return FeedbackEvidence(
        schema_version=FEEDBACK_SCHEMA_VERSION,
        evidence_class=evidence_class,
        run_id=run_id,
        candidate_id=candidate_id,
        reward_spec_sha256=reward_spec_sha256,
        executable_sha256=executable_sha256,
        checkpoint_digest=checkpoint_digest,
        train_age=int(train_age),
        population=population,
        evaluation_receipt_sha256=evaluation_receipt_sha256,
        paid_receipt_sha256=paid_receipt_sha256,
        chronological_cutoff=chronological_cutoff,
        look_index=int(look_index),
        episodes=frozen_eps,
        missing_fields=tuple(str(x) for x in missing_fields),
        evidence_digest=digest,
        review_boundary_id=review_boundary_id,
        allows_operational_refinement=allows,
    )


def recompute_evidence_digest(evidence: FeedbackEvidence) -> str:
    body = _evidence_body(
        evidence_class=evidence.evidence_class,
        run_id=evidence.run_id,
        candidate_id=evidence.candidate_id,
        reward_spec_sha256=evidence.reward_spec_sha256,
        executable_sha256=evidence.executable_sha256,
        checkpoint_digest=evidence.checkpoint_digest,
        train_age=evidence.train_age,
        population=evidence.population,
        evaluation_receipt_sha256=evidence.evaluation_receipt_sha256,
        paid_receipt_sha256=evidence.paid_receipt_sha256,
        chronological_cutoff=evidence.chronological_cutoff,
        look_index=evidence.look_index,
        episodes=[dict(e) for e in evidence.episodes],
        missing_fields=evidence.missing_fields,
        review_boundary_id=evidence.review_boundary_id,
        allows_operational_refinement=evidence.allows_operational_refinement,
    )
    return sha256(_canonical_json(body).encode("utf-8")).hexdigest()


def build_look_summary(evidence: FeedbackEvidence) -> LookSummary:
    import statistics

    if recompute_evidence_digest(evidence) != evidence.evidence_digest:
        raise H5Error("tampered evidence_digest")
    eps = evidence.episodes
    progress = [float(e["normalized_goal_progress"]) for e in eps]
    safe_timeout = [
        e
        for e in eps
        if e["timeout"] and (not e["unsafe_episode"]) and (not e["clean_success"])
    ]
    negative_safe = sum(1 for e in safe_timeout if float(e["normalized_goal_progress"]) < 0.0)
    cases = frozenset(episode_case_identity(e) for e in eps)
    return LookSummary(
        n=len(eps),
        clean=sum(1 for e in eps if e["clean_success"]),
        unsafe=sum(1 for e in eps if e["unsafe_episode"]),
        safe_timeout=len(safe_timeout),
        negative_safe_timeout=negative_safe,
        median_progress=float(statistics.median(progress)),
        mean_progress=float(statistics.mean(progress)),
        case_ids=cases,
        evidence_digest=evidence.evidence_digest,
    )


def paired_looks_compatible(
    a: FeedbackEvidence,
    b: FeedbackEvidence,
    *,
    require_operational: bool = False,
) -> None:
    """Two matched predeclared looks with strict identity/chronology checks."""
    if require_operational:
        if a.evidence_class != EVIDENCE_OPERATIONAL or b.evidence_class != EVIDENCE_OPERATIONAL:
            raise H5Error("operational pairing requires operational_verified evidence")
        if not a.allows_operational_refinement or not b.allows_operational_refinement:
            raise H5Error("evidence does not allow operational refinement")
        if a.population != "development" or b.population != "development":
            raise H5Error("operational pairing requires development population")
    if a.run_id != b.run_id:
        raise H5Error("run_id mismatch across looks")
    if a.candidate_id != b.candidate_id:
        raise H5Error("candidate_id mismatch across looks")
    if a.review_boundary_id != b.review_boundary_id:
        raise H5Error("review_boundary_id mismatch across looks")
    if a.population != b.population:
        raise H5Error("population mismatch across looks")
    if a.reward_spec_sha256 != b.reward_spec_sha256:
        raise H5Error("reward identity mismatch across looks")
    if a.executable_sha256 != b.executable_sha256:
        raise H5Error("executable identity mismatch across looks")
    if a.train_age >= b.train_age:
        raise H5Error("looks must be chronological (a.age < b.age)")
    ta = _parse_cutoff(a.chronological_cutoff)
    tb = _parse_cutoff(b.chronological_cutoff)
    if ta >= tb:
        raise H5Error("chronological cutoff order violated")
    if b.look_index != a.look_index + 1:
        raise H5Error("look_index must be consecutive predeclared reviews")
    if a.evaluation_receipt_sha256 == b.evaluation_receipt_sha256:
        raise H5Error("evaluation receipts must be unique per look")
    if a.paid_receipt_sha256 == b.paid_receipt_sha256:
        raise H5Error("paid settlement receipts must be unique per look")
    if a.checkpoint_digest == b.checkpoint_digest:
        raise H5Error("distinct checkpoints required across looks")
    if recompute_evidence_digest(a) != a.evidence_digest or recompute_evidence_digest(b) != b.evidence_digest:
        raise H5Error("modified evidence_digest rejected")
    sa, sb = build_look_summary(a), build_look_summary(b)
    if sa.case_ids != sb.case_ids:
        raise H5Error("scenario identities must match across the two looks")
    if len(sa.case_ids) != LOOK_SIZE:
        raise H5Error("expected 20 distinct matched development scenarios")
