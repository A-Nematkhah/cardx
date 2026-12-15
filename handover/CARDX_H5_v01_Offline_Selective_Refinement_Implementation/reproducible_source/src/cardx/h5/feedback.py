"""Immutable episode-level FeedbackEvidence with identity binding (offline)."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from cardx.h5.contracts import FEEDBACK_SCHEMA_VERSION, H5Error, LOOK_SIZE


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _req_bool(row: Mapping[str, Any], key: str) -> bool:
    v = row.get(key)
    if isinstance(v, bool):
        return v
    if v in ("True", "true", "1", 1):
        return True
    if v in ("False", "false", "0", 0):
        return False
    raise H5Error(f"missing/invalid boolean field: {key}")


def _req_float(row: Mapping[str, Any], key: str) -> float:
    if key not in row:
        raise H5Error(f"missing field: {key}")
    try:
        v = float(row[key])
    except (TypeError, ValueError) as exc:
        raise H5Error(f"invalid float field: {key}") from exc
    if not math.isfinite(v):
        raise H5Error(f"non-finite float field: {key}")
    return v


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
    case_ids: frozenset[tuple[str, str, str]]
    evidence_digest: str


@dataclass(frozen=True)
class FeedbackEvidence:
    """Paid, verified evidence binding for one review boundary (immutable)."""

    schema_version: str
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

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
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
        }


def _episode_case_id(ep: Mapping[str, Any]) -> tuple[str, str, str]:
    return (
        str(ep["scenario_case"]),
        str(ep["effective_seed"]),
        str(ep["initial_state_sha256"]),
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
    try:
        geo = int(row["geometric_overlap_steps"])
    except (TypeError, ValueError) as exc:
        raise H5Error("invalid geometric_overlap_steps") from exc
    if geo < 0:
        raise H5Error("geometric_overlap_steps must be >= 0")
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
        "success": success,
        "collision": collision,
        "timeout": timeout,
        "geometric_overlap_steps": geo,
        "normalized_goal_progress": progress,
        "unsafe_episode": unsafe,
        "clean_success": clean,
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
    expected_reward_spec_sha256: str | None = None,
    expected_checkpoint_digest: str | None = None,
    missing_fields: Sequence[str] = (),
) -> FeedbackEvidence:
    if population not in ("development", "training_diagnostic"):
        raise H5Error(f"unsupported population: {population}")
    if not paid_receipt_sha256 or not evaluation_receipt_sha256:
        raise H5Error("paid/evaluation receipt digests required")
    if expected_reward_spec_sha256 and expected_reward_spec_sha256 != reward_spec_sha256:
        raise H5Error("reward_spec digest mismatch")
    if expected_checkpoint_digest and expected_checkpoint_digest != checkpoint_digest:
        raise H5Error("checkpoint digest mismatch")
    if len(episodes) != LOOK_SIZE:
        raise H5Error(f"expected exactly {LOOK_SIZE} paid episodes")

    normalized = [validate_episode_row(e) for e in episodes]
    cases = [_episode_case_id(e) for e in normalized]
    if len(set(cases)) != LOOK_SIZE:
        raise H5Error("duplicate scenario identity in look")

    body = {
        "schema_version": FEEDBACK_SCHEMA_VERSION,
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
        "episodes": normalized,
        "missing_fields": list(missing_fields),
    }
    digest = sha256(_canonical_json(body).encode("utf-8")).hexdigest()
    frozen_eps = tuple(MappingProxyType(dict(e)) for e in normalized)
    return FeedbackEvidence(
        schema_version=FEEDBACK_SCHEMA_VERSION,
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
    )


def build_look_summary(evidence: FeedbackEvidence) -> LookSummary:
    import statistics

    eps = evidence.episodes
    progress = [float(e["normalized_goal_progress"]) for e in eps]
    safe_timeout = [
        e
        for e in eps
        if e["timeout"] and (not e["unsafe_episode"]) and (not e["clean_success"])
    ]
    negative_safe = sum(1 for e in safe_timeout if float(e["normalized_goal_progress"]) < 0.0)
    cases = frozenset(_episode_case_id(e) for e in eps)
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


def paired_looks_compatible(a: FeedbackEvidence, b: FeedbackEvidence) -> None:
    """Two matched predeclared looks: same scenarios, distinct ages, same reward/exec identity."""
    if a.candidate_id != b.candidate_id:
        raise H5Error("candidate_id mismatch across looks")
    if a.population != b.population:
        raise H5Error("population mismatch across looks")
    if a.reward_spec_sha256 != b.reward_spec_sha256:
        raise H5Error("reward identity mismatch across looks")
    if a.executable_sha256 != b.executable_sha256:
        raise H5Error("executable identity mismatch across looks")
    if a.train_age >= b.train_age:
        raise H5Error("looks must be chronological (a.age < b.age)")
    if a.chronological_cutoff > b.chronological_cutoff:
        raise H5Error("chronological cutoff order violated")
    sa, sb = build_look_summary(a), build_look_summary(b)
    if sa.case_ids != sb.case_ids:
        raise H5Error("scenario identities must match across the two looks")
    # Distinct checkpoints expected for distinct ages.
    if a.checkpoint_digest == b.checkpoint_digest and a.train_age != b.train_age:
        raise H5Error("changed train age requires distinct checkpoint digest")
