"""Trusted operational evidence resolution — independent of caller-supplied digests."""
from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping, Sequence

from cardx.h5.contracts import H5Error, LOOK_SIZE
from cardx.h5.feedback import (
    EVIDENCE_ENGINEERING_FIXTURE,
    EVIDENCE_OPERATIONAL,
    FeedbackEvidence,
    _parse_cutoff,
    _require_sha256_hex,
    build_feedback_evidence,
    episode_case_identity,
    validate_episode_row,
)
from cardx.transitions import read_json, write_json


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _digest_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def _digest_obj(obj: Any) -> str:
    return _digest_bytes(_canonical_json(obj).encode("utf-8"))


@dataclass(frozen=True)
class TrustedEvidenceResolution:
    """Authoritative artifacts resolved from the execution owner's durable store."""

    checkpoint_digest: str
    evaluation_receipt_sha256: str
    paid_receipt_sha256: str
    evaluation_receipt: Mapping[str, Any]
    settlement_receipt: Mapping[str, Any]
    checkpoint_receipt: Mapping[str, Any]
    scenario_registry_sha256: str
    review_boundary: Mapping[str, Any]
    reward_spec_sha256: str
    executable_sha256: str
    engineering_only: bool = False


class TrustedEvidenceStore:
    """Filesystem-backed evidence authority under the existing execution owner root."""

    def __init__(self, root: Path | str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "checkpoints").mkdir(exist_ok=True)
        (self.root / "evaluations").mkdir(exist_ok=True)
        (self.root / "settlements").mkdir(exist_ok=True)
        (self.root / "review_boundaries").mkdir(exist_ok=True)

    def _path(self, kind: str, digest: str) -> Path:
        _require_sha256_hex(digest, label=f"{kind} digest")
        return self.root / kind / f"{digest}.json"

    def _boundary_path(self, review_id: str) -> Path:
        if not review_id or any(not (c.isascii() and (c.isalnum() or c in "-_")) for c in review_id):
            raise H5Error("invalid review boundary id")
        return self.root / "review_boundaries" / f"{review_id}.json"

    def publish_checkpoint(self, receipt: Mapping[str, Any]) -> str:
        body = dict(receipt)
        digest = _digest_obj(body)
        path = self._path("checkpoints", digest)
        if path.exists():
            if read_json(path) != body:
                raise H5Error("checkpoint receipt collision with different body")
            return digest
        write_json(path, body)
        return digest

    def publish_evaluation(self, receipt: Mapping[str, Any]) -> str:
        body = dict(receipt)
        if "episodes" not in body:
            raise H5Error("evaluation receipt requires episodes")
        digest = _digest_obj(body)
        path = self._path("evaluations", digest)
        if path.exists():
            if read_json(path) != body:
                raise H5Error("evaluation receipt collision with different body")
            return digest
        write_json(path, body)
        return digest

    def publish_settlement(self, receipt: Mapping[str, Any]) -> str:
        body = dict(receipt)
        required = ("attempt_id", "used", "updates_completed", "status")
        missing = [k for k in required if k not in body]
        if missing:
            raise H5Error(f"settlement receipt missing fields: {missing}")
        if body.get("status") != "complete":
            raise H5Error("operational settlement requires status=complete")
        digest = _digest_obj(body)
        path = self._path("settlements", digest)
        if path.exists():
            if read_json(path) != body:
                raise H5Error("settlement receipt collision with different body")
            return digest
        write_json(path, body)
        return digest

    def publish_review_boundary(self, boundary: Mapping[str, Any]) -> str:
        body = dict(boundary)
        if not body.get("review_boundary_id"):
            raise H5Error("review_boundary_id required")
        if "look_index" not in body:
            raise H5Error("review boundary requires look_index")
        if not body.get("authorized"):
            raise H5Error("review boundary must be marked authorized")
        bid = str(body["review_boundary_id"])
        path = self._boundary_path(bid)
        if path.exists():
            existing = read_json(path)
            if existing != body:
                raise H5Error("review boundary identity collision")
            return bid
        write_json(path, body)
        return bid

    def publish_scenario_registry(self, cases: Sequence[Mapping[str, Any]]) -> str:
        if len(cases) != LOOK_SIZE:
            raise H5Error(f"scenario registry requires exactly {LOOK_SIZE} cases")
        normalized = []
        seen = set()
        for row in cases:
            case, seed, state, observation = episode_case_identity(row)
            if (case, seed) in seen:
                raise H5Error("duplicate scenario in registry")
            seen.add((case, seed))
            normalized.append(
                {
                    "scenario_case": case,
                    "effective_seed": seed,
                    "initial_state_sha256": state,
                    **({"initial_observation_sha256": observation} if observation is not None else {}),
                }
            )
        body = {"cases": normalized, "n": LOOK_SIZE}
        digest = _digest_obj(body)
        path = self.root / f"scenario_registry.{digest}.json"
        if path.exists():
            if read_json(path) != body:
                raise H5Error("scenario registry content disagrees with its digest")
        else:
            write_json(path, body)
        return digest

    def resolve(
        self,
        *,
        checkpoint_digest: str,
        evaluation_receipt_sha256: str,
        paid_receipt_sha256: str,
        review_boundary_id: str,
        expected_reward_spec_sha256: str,
        expected_executable_sha256: str,
        engineering_only: bool = False,
    ) -> TrustedEvidenceResolution:
        """Independently load and re-hash authoritative artifacts."""
        ckpt_path = self._path("checkpoints", checkpoint_digest)
        eval_path = self._path("evaluations", evaluation_receipt_sha256)
        paid_path = self._path("settlements", paid_receipt_sha256)
        boundary_path = self._boundary_path(review_boundary_id)
        for label, path in (
            ("checkpoint", ckpt_path),
            ("evaluation", eval_path),
            ("settlement", paid_path),
            ("review_boundary", boundary_path),
        ):
            if not path.is_file():
                raise H5Error(f"missing authoritative {label} artifact: {path.name}")

        ckpt = read_json(ckpt_path)
        evaluation = read_json(eval_path)
        settlement = read_json(paid_path)
        boundary = read_json(boundary_path)
        registry_sha = _require_sha256_hex(evaluation.get("scenario_registry_sha256"), label="scenario registry digest")
        registry_path = self.root / f"scenario_registry.{registry_sha}.json"
        if not registry_path.is_file():
            raise H5Error("missing authoritative scenario registry")
        registry = read_json(registry_path)

        if _digest_obj(ckpt) != checkpoint_digest:
            raise H5Error("checkpoint digest does not match authoritative body")
        if _digest_obj(evaluation) != evaluation_receipt_sha256:
            raise H5Error("evaluation receipt digest does not match authoritative body")
        if _digest_obj(settlement) != paid_receipt_sha256:
            raise H5Error("settlement digest does not match authoritative body")
        if evaluation_receipt_sha256 == paid_receipt_sha256:
            raise H5Error("evaluation and settlement digests must differ")
        if str(boundary.get("review_boundary_id")) != review_boundary_id:
            raise H5Error("review boundary id mismatch")
        if not boundary.get("authorized"):
            raise H5Error("review boundary not authorized")

        reward = str(ckpt.get("reward_spec_sha256") or "")
        executable = str(ckpt.get("executable_sha256") or "")
        if reward != expected_reward_spec_sha256:
            raise H5Error("checkpoint reward identity mismatch vs expected")
        if executable != expected_executable_sha256:
            raise H5Error("checkpoint executable identity mismatch vs expected")
        if str(evaluation.get("reward_spec_sha256") or "") != expected_reward_spec_sha256:
            raise H5Error("evaluation reward identity mismatch")
        if str(evaluation.get("checkpoint_digest") or "") != checkpoint_digest:
            raise H5Error("evaluation does not bind claimed checkpoint")
        if str(settlement.get("evaluation_receipt_sha256") or "") != evaluation_receipt_sha256:
            raise H5Error("settlement does not bind evaluation receipt")
        if str(settlement.get("checkpoint_digest") or "") != checkpoint_digest:
            raise H5Error("settlement does not bind checkpoint")
        if settlement.get("status") != "complete":
            raise H5Error("evaluation settlement is not complete")

        if _digest_obj(registry) != registry_sha:
            raise H5Error("evaluation does not bind the scenario registry")
        eval_cases = [episode_case_identity(e) for e in evaluation["episodes"]]
        reg_cases = [episode_case_identity(e) for e in registry["cases"]]
        if eval_cases != reg_cases:
            raise H5Error("episode provenance disagrees with scenario registry")

        return TrustedEvidenceResolution(
            checkpoint_digest=checkpoint_digest,
            evaluation_receipt_sha256=evaluation_receipt_sha256,
            paid_receipt_sha256=paid_receipt_sha256,
            evaluation_receipt=evaluation,
            settlement_receipt=settlement,
            checkpoint_receipt=ckpt,
            scenario_registry_sha256=registry_sha,
            review_boundary=boundary,
            reward_spec_sha256=expected_reward_spec_sha256,
            executable_sha256=expected_executable_sha256,
            engineering_only=bool(engineering_only),
        )


def load_operational_feedback_evidence(
    store: TrustedEvidenceStore,
    *,
    run_id: str,
    candidate_id: str,
    train_age: int,
    chronological_cutoff: str,
    look_index: int,
    review_boundary_id: str,
    checkpoint_digest: str,
    evaluation_receipt_sha256: str,
    paid_receipt_sha256: str,
    expected_reward_spec_sha256: str,
    expected_executable_sha256: str,
    population: str = "development",
) -> FeedbackEvidence:
    """Build operational evidence only after independent artifact resolution."""
    resolution = store.resolve(
        checkpoint_digest=checkpoint_digest,
        evaluation_receipt_sha256=evaluation_receipt_sha256,
        paid_receipt_sha256=paid_receipt_sha256,
        review_boundary_id=review_boundary_id,
        expected_reward_spec_sha256=expected_reward_spec_sha256,
        expected_executable_sha256=expected_executable_sha256,
        engineering_only=False,
    )
    boundary = resolution.review_boundary
    evaluation = resolution.evaluation_receipt
    settlement = resolution.settlement_receipt
    scheduled = boundary.get("looks", {}).get(str(look_index))
    if scheduled != {"train_age": train_age, "cutoff": chronological_cutoff}:
        raise H5Error("look age or cutoff disagrees with the predeclared review schedule")
    for key, value in (("run_id", run_id), ("candidate_id", candidate_id)):
        if any(record.get(key) != value for record in (boundary, evaluation, resolution.checkpoint_receipt)):
            raise H5Error(f"{key} disagrees with review, checkpoint or evaluation identity")
    if evaluation.get("train_age") != train_age or resolution.checkpoint_receipt.get("train_age") != train_age:
        raise H5Error("train_age disagrees with checkpoint or evaluation receipt")
    if evaluation.get("review_boundary_id") != review_boundary_id or evaluation.get("look_index") != look_index:
        raise H5Error("evaluation belongs to a different review or look")
    if population != "development" or evaluation.get("population") != population:
        raise H5Error("operational evaluation must belong to the development population")
    if evaluation.get("executable_sha256") != expected_executable_sha256:
        raise H5Error("evaluation executable disagrees with requested look")
    if boundary.get("scenario_registry_sha256") != resolution.scenario_registry_sha256:
        raise H5Error("review does not bind the scenario registry")
    if evaluation.get("progress_units") != "unitless_normalized_goal_progress":
        raise H5Error("evaluation must declare normalized progress units")
    if _parse_cutoff(str(settlement.get("completed_at", ""))) > _parse_cutoff(chronological_cutoff):
        raise H5Error("evaluation settlement falls after the authorized cutoff")
    paid_steps = settlement.get("used", {}).get("development")
    if type(paid_steps) is not int or paid_steps < LOOK_SIZE:
        raise H5Error("evaluation settlement lacks paid development interactions")

    episodes = evaluation["episodes"]
    return build_feedback_evidence(
        run_id=run_id,
        candidate_id=candidate_id,
        reward_spec_sha256=expected_reward_spec_sha256,
        executable_sha256=expected_executable_sha256,
        checkpoint_digest=checkpoint_digest,
        train_age=train_age,
        population=population,
        evaluation_receipt_sha256=evaluation_receipt_sha256,
        paid_receipt_sha256=paid_receipt_sha256,
        chronological_cutoff=chronological_cutoff,
        look_index=look_index,
        episodes=episodes,
        review_boundary_id=review_boundary_id,
        evidence_class=EVIDENCE_OPERATIONAL,
        expected_reward_spec_sha256=expected_reward_spec_sha256,
        expected_checkpoint_digest=checkpoint_digest,
        expected_executable_sha256=expected_executable_sha256,
        trusted_resolution=resolution,
    )


def load_engineering_fixture_evidence(
    store: TrustedEvidenceStore,
    *,
    run_id: str,
    candidate_id: str,
    train_age: int,
    chronological_cutoff: str,
    look_index: int,
    review_boundary_id: str,
    checkpoint_digest: str,
    evaluation_receipt_sha256: str,
    paid_receipt_sha256: str,
    expected_reward_spec_sha256: str,
    expected_executable_sha256: str,
    engineering_authorization: Mapping[str, Any],
) -> FeedbackEvidence:
    """Forced engineering fixture — never operational scientific evidence."""
    if not engineering_authorization.get("engineering_only"):
        raise H5Error("engineering fixture requires explicit engineering_only authorization")
    if engineering_authorization.get("authorizes_policy_release"):
        raise H5Error("engineering fixture must not authorize policy release")
    if engineering_authorization.get("creates_scientific_evidence"):
        raise H5Error("engineering fixture must not create scientific evidence")
    resolution = store.resolve(
        checkpoint_digest=checkpoint_digest,
        evaluation_receipt_sha256=evaluation_receipt_sha256,
        paid_receipt_sha256=paid_receipt_sha256,
        review_boundary_id=review_boundary_id,
        expected_reward_spec_sha256=expected_reward_spec_sha256,
        expected_executable_sha256=expected_executable_sha256,
        engineering_only=True,
    )
    episodes = [validate_episode_row(e) for e in resolution.evaluation_receipt["episodes"]]
    return build_feedback_evidence(
        run_id=run_id,
        candidate_id=candidate_id,
        reward_spec_sha256=expected_reward_spec_sha256,
        executable_sha256=expected_executable_sha256,
        checkpoint_digest=checkpoint_digest,
        train_age=train_age,
        population="development",
        evaluation_receipt_sha256=evaluation_receipt_sha256,
        paid_receipt_sha256=paid_receipt_sha256,
        chronological_cutoff=chronological_cutoff,
        look_index=look_index,
        episodes=episodes,
        review_boundary_id=review_boundary_id,
        evidence_class=EVIDENCE_ENGINEERING_FIXTURE,
        expected_reward_spec_sha256=expected_reward_spec_sha256,
        expected_checkpoint_digest=checkpoint_digest,
        expected_executable_sha256=expected_executable_sha256,
        trusted_resolution=resolution,
        engineering_authorization=engineering_authorization,
    )


def publish_matched_look_pair(
    store: TrustedEvidenceStore,
    *,
    run_id: str,
    candidate_id: str,
    reward_spec_sha256: str,
    executable_sha256: str,
    review_boundary_id: str,
    episodes_a: Sequence[Mapping[str, Any]],
    episodes_b: Sequence[Mapping[str, Any]],
    age_a: int = 50_000,
    age_b: int = 100_000,
    cutoff_a: str = "2026-01-01T00:00:00Z",
    cutoff_b: str = "2026-01-02T00:00:00Z",
) -> dict[str, Any]:
    """Test/helper: publish authentic paired look artifacts into a trusted store."""
    eps_a = [validate_episode_row(e) for e in episodes_a]
    matched_b = [validate_episode_row(e) for e in episodes_b]
    registry_sha = store.publish_scenario_registry(eps_a)

    def _pub(look_index: int, age: int, cutoff: str, episodes: list, label: str) -> dict[str, str]:
        ckpt_body = {
            "run_id": run_id,
            "candidate_id": candidate_id,
            "train_age": age,
            "reward_spec_sha256": reward_spec_sha256,
            "executable_sha256": executable_sha256,
            "label": label,
        }
        ckpt = store.publish_checkpoint(ckpt_body)
        eval_body = {
            "run_id": run_id,
            "candidate_id": candidate_id,
            "train_age": age,
            "reward_spec_sha256": reward_spec_sha256,
            "executable_sha256": executable_sha256,
            "checkpoint_digest": ckpt,
            "population": "development",
            "progress_units": "unitless_normalized_goal_progress",
            "look_index": look_index,
            "review_boundary_id": review_boundary_id,
            "episodes": episodes,
            "scenario_registry_sha256": registry_sha,
        }
        ev = store.publish_evaluation(eval_body)
        paid_body = {
            "attempt_id": f"eval-{label}",
            "used": {"train_probe": 0, "development": LOOK_SIZE, "reconstruction": 0},
            "updates_completed": 0,
            "status": "complete",
            "completed_at": cutoff,
            "evaluation_receipt_sha256": ev,
            "checkpoint_digest": ckpt,
        }
        paid = store.publish_settlement(paid_body)
        return {"checkpoint": ckpt, "evaluation": ev, "paid": paid}

    store.publish_review_boundary(
        {
            "review_boundary_id": review_boundary_id,
            "look_index": 0,
            "authorized": True,
            "run_id": run_id,
            "candidate_id": candidate_id,
            "scenario_registry_sha256": registry_sha,
            "looks": {
                "0": {"train_age": age_a, "cutoff": cutoff_a},
                "1": {"train_age": age_b, "cutoff": cutoff_b},
            },
        }
    )
    a_ids = _pub(0, age_a, cutoff_a, eps_a, "look_a")
    b_ids = _pub(1, age_b, cutoff_b, matched_b, "look_b")
    return {
        "registry_sha256": registry_sha,
        "look_a": {**a_ids, "age": age_a, "cutoff": cutoff_a, "look_index": 0},
        "look_b": {**b_ids, "age": age_b, "cutoff": cutoff_b, "look_index": 1},
        "review_boundary_id": review_boundary_id,
        "run_id": run_id,
        "candidate_id": candidate_id,
    }
