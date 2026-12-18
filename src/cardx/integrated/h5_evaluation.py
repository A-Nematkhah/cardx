"""Import paid development looks from the integrated workers into H5."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
import re
from typing import Any, Mapping

from cardx.experience.checkpoint_ext import verify_shared_checkpoint
from cardx.files import file_sha256
from cardx.h4.integration import verify_sealed_modular_artifact
from cardx.h5.contracts import H5Error, LOOK_SIZE, THRESHOLD_UNITS
from cardx.h5.decision import decide_refinement
from cardx.h5.evidence_store import TrustedEvidenceStore, load_operational_feedback_evidence
from cardx.h5.feedback import EVIDENCE_RETROSPECTIVE, build_feedback_evidence, validate_episode_row
from cardx.integrated.campaign_ledger import read_settled_worker_receipt
from cardx.integrated.external_llm_interface import load_json_strict
from cardx.integrated.live_driver import EPISODE_MAX_STEPS, gen1_launch_ledger, verify_external_authorization
from cardx.resources import AuthorizationLedger, BudgetJournal
from cardx.scenarios import CASE_SIZES, OFFSETS, canonical_digest
from cardx.transitions import write_json

PROGRESS_UNITS = THRESHOLD_UNITS["median_normalized_goal_progress"]


def _utc(epoch: object) -> datetime:
    if type(epoch) not in (int, float) or not isfinite(epoch):
        raise H5Error("missing or invalid evidence timestamp")
    try:
        return datetime.fromtimestamp(epoch, timezone.utc)
    except (OverflowError, OSError, ValueError) as exc:
        raise H5Error("evidence timestamp out of range") from exc


def validate_review_schedule(auth: Mapping[str, Any]) -> None:
    if "h5_ingest_development" in auth and type(auth["h5_ingest_development"]) is not bool:
        raise H5Error("H5 development ingestion flag must be boolean")
    reviews = auth.get("h5_development_reviews", {})
    if not isinstance(reviews, dict) or (reviews and auth.get("h5_ingest_development") is not True):
        raise H5Error("H5 reviews require enabled development ingestion and a sealed review map")
    if not reviews:
        return
    issued, expires = (_utc(auth.get(k)) for k in ("issued_epoch_seconds", "expires_epoch_seconds"))
    review_ids: set[str] = set()
    for candidate, plan in reviews.items():
        if candidate not in auth["candidate_configs"] or not isinstance(plan, dict):
            raise H5Error("H5 review candidate is outside the grant")
        review_id, looks = plan.get("review_boundary_id"), plan.get("looks")
        if not isinstance(review_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", review_id) or review_id in review_ids:
            raise H5Error("H5 review boundary must have a unique safe identifier")
        review_ids.add(review_id)
        if not isinstance(looks, list) or len(looks) != 2 or any(not isinstance(look, dict) for look in looks):
            raise H5Error("H5 review requires two predeclared looks")
        first, second = looks
        ages = [look.get("train_age") for look in looks]
        if (any(type(age) is not int for age in ages)
                or not 0 < ages[0] < ages[1] <= auth["candidate_configs"][candidate]["horizon"]):
            raise H5Error("invalid predeclared H5 training ages")
        if not issued < _utc(first.get("cutoff_epoch_seconds")) < _utc(second.get("cutoff_epoch_seconds")) <= expires:
            raise H5Error("H5 cutoffs must be ordered within the grant")


def _publish_once(path: Path, payload: Mapping[str, Any]) -> None:
    if path.exists():
        if load_json_strict(path) != payload:
            raise H5Error(f"conflicting evidence publication: {path.name}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, dict(payload))


def read_development_evaluation(root: Path, auth: Mapping[str, Any], attempt_id: str) -> dict[str, Any]:
    """Verify a real evaluation and its paid training frontier without opening a grant."""
    root = root.resolve()
    grant = verify_external_authorization(auth)
    issued, expires = (_utc(auth.get(k)) for k in ("issued_epoch_seconds", "expires_epoch_seconds"))
    limits = auth["interaction_limits"]
    seals = gen1_launch_ledger(root).find(authorization_sha256=grant)
    if (auth.get("researcher_approved") is not True or Path(auth["run_root"]).resolve() != root
            or issued >= expires or len(seals) != 1 or seals[0]["attempt_key"] != str(root)
            or seals[0]["interactions"] != limits):
        raise H5Error("development evidence lacks its approved campaign launch seal")
    directory = root / ".dispatch"
    claims = AuthorizationLedger(directory / "claims.jsonl").entries()
    starts = {entry["attempt_key"] for entry in AuthorizationLedger(directory / "started.jsonl").entries()}
    snapshot = BudgetJournal(root / "budget", limits, create=False, sealed_authorization=auth).snapshot()
    claim = next((entry for entry in claims if entry["attempt_key"] == attempt_id), None)
    if not claim or not re.fullmatch(r"[a-zA-Z0-9_-]+", attempt_id):
        raise H5Error("missing development dispatcher claim")
    expected = claim["metadata"]
    candidate, age = expected.get("candidate_id"), expected.get("train_age")
    cfg = auth.get("candidate_configs", {}).get(candidate)
    if (not cfg or not re.fullmatch(r"[a-zA-Z0-9_-]+", candidate)
            or cfg["scenario"].get("evaluation_authorized") is not True
            or expected.get("kind") != "development" or expected.get("episodes") != LOOK_SIZE
            or type(age) is not int or not 0 < age <= cfg["horizon"] or attempt_id not in starts
            or claim["interactions"] != snapshot["reservations"].get(attempt_id)):
        raise H5Error("evaluation falls outside its authorized development call")
    prior = claims[:claims.index(claim)]
    train = next((entry for entry in reversed(prior)
                  if entry["metadata"].get("candidate_id") == candidate and "step" in entry["metadata"]), None)
    if (not train or train["metadata"]["step"] != age or train["attempt_key"] not in starts
            or train["interactions"] != snapshot["reservations"].get(train["attempt_key"])):
        raise H5Error("evaluation is stale or lacks a matching preceding training frontier")
    train_id = train["attempt_key"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", train_id):
        raise H5Error("invalid training attempt identifier")
    receipt = read_settled_worker_receipt(root / "receipts" / f"{attempt_id}.json", attempt_id, expected, snapshot)
    training = read_settled_worker_receipt(root / "receipts" / f"{train_id}.json", train_id, train["metadata"], snapshot)
    settlement = receipt["journal_settlement"]
    if list(snapshot["settlements"]).index(train_id) >= list(snapshot["settlements"]).index(attempt_id):
        raise H5Error("evaluation settled before its training frontier")
    identity = auth["modular_by_candidate"][candidate]
    parent, reward = verify_sealed_modular_artifact(
        identity["artifact"], allow_archive_only=True, expected_identity=identity["identity"],
        expected_spec_sha256=identity["spec_sha256"],
    )
    executable = reward["identity"]["composer_sha256"]
    if (receipt.get("receipt_schema") != "cardx-integrated-evaluation-v1"
            or receipt.get("reward_spec_sha256") != parent.content_digest()
            or receipt.get("reward_id") != cfg["reward_id"]
            or receipt.get("executable_sha256") != executable or cfg["reward_sha256"] != executable):
        raise H5Error("evaluation reward identity disagrees with the grant")
    checkpoint_dir = Path(receipt["checkpoint_directory"]).resolve()
    if (checkpoint_dir.parent != (root / "candidates" / candidate / "checkpoints").resolve()
            or checkpoint_dir != Path(training["checkpoint_directory"]).resolve()
            or receipt["checkpoint_digest"] != training["checkpoint_digest"]):
        raise H5Error("evaluation checkpoint disagrees with settled training")
    checkpoint = load_json_strict(checkpoint_dir / "checkpoint.json")
    bundle = verify_shared_checkpoint(checkpoint_dir)
    if (bundle["files"]["checkpoint.json"] != receipt["checkpoint_digest"]
            or file_sha256(checkpoint_dir / "shared_checkpoint_complete.json") != training["shared_manifest_sha256"]
            or bundle["files"]["model.zip"] != receipt["model_sha256"] or checkpoint["training_steps"] != age
            or bundle["reward_sha256"] != executable):
        raise H5Error("verified checkpoint does not match the evaluation")

    scenario = cfg["scenario"]
    registry = auth.get("development_scenario_registry") or {}
    seed = scenario.get("validation_seed") or registry.get("seed")
    first = scenario.get("development_start_case") or registry.get("start_case") or 0
    panel = scenario.get("development_panel_id") or registry.get("panel_id")
    scenario_ids = scenario.get("development_scenario_ids") or registry.get("scenario_ids")
    metadata = snapshot["metadata"][attempt_id]
    expected_metadata = {
        "purpose": "integrated_live_development", "candidate": candidate, "kind": "development",
        "checkpoint_digest": receipt["checkpoint_digest"], "model_sha256": receipt["model_sha256"],
        "panel_id": panel, "eval_seed": seed, "start_case": first,
    }
    if (metadata != expected_metadata or (receipt["scenario_panel_id"], receipt["eval_seed"], receipt["start_case"])
            != (panel, seed, first) or not panel or type(seed) is not int or seed <= 0
            or type(first) is not int or not 0 <= first <= CASE_SIZES["val"] - LOOK_SIZE):
        raise H5Error("evaluation scenario registry disagrees with its reservation")
    if scenario_ids is not None and len(scenario_ids) != LOOK_SIZE:
        raise H5Error("authorized scenario ID count differs from the development panel")
    rows = receipt.get("rows", ())
    if len(rows) != LOOK_SIZE or receipt.get("scenario_count") != LOOK_SIZE:
        raise H5Error("evaluation lacks the complete development panel")
    for index, row in enumerate(rows):
        case = first + index
        if (row.get("scenario_case") != case or row.get("effective_seed") != seed + OFFSETS["val"] + case
                or row.get("registry_index") != index
                or row.get("registry_scenario_id") != (scenario_ids[index] if scenario_ids is not None else None)
                or not all(isinstance(row.get(key), str) and re.fullmatch(r"[0-9a-f]{64}", row[key])
                           for key in ("initial_state_sha256", "initial_observation_sha256"))
                or type(row.get("steps")) is not int or not 1 <= row["steps"] <= EPISODE_MAX_STEPS):
            raise H5Error("invalid, duplicate or unreserved development scenario")
    episodes = [validate_episode_row(row) for row in rows]
    if any(episode["normalized_goal_progress"] > 1 or episode["geometric_overlap_steps"] > row["steps"]
           for episode, row in zip(episodes, rows)):
        raise H5Error("development outcome exceeds its physical bounds")
    steps = sum(row["steps"] for row in rows)
    if (receipt["clean"] != sum(row["clean_success"] for row in episodes)
            or receipt["unsafe"] != sum(row["unsafe_episode"] for row in episodes)
            or receipt["physical_evaluation_steps"] != steps or settlement["committed"]["development"] != steps
            or receipt["charged_evaluation_interactions"] != LOOK_SIZE * EPISODE_MAX_STEPS):
        raise H5Error("episode results disagree with evaluation or settlement totals")
    return {
        "run_id": grant, "candidate_id": candidate, "train_age": age, "attempt_id": attempt_id,
        "reward_spec_sha256": parent.content_digest(), "executable_sha256": executable,
        "checkpoint_digest": receipt["checkpoint_digest"],
        "evaluation_receipt_sha256": settlement["receipt_sha256"],
        "journal_settlement": settlement, "journal_order": list(snapshot["settlements"]).index(attempt_id),
        "training_receipt_sha256": training["journal_settlement"]["receipt_sha256"],
        "progress_units": receipt.get("progress_units"),
        "worker_authorization_sha256": receipt.get("authorization_sha256"),
        "evaluated_epoch_seconds": receipt.get("evaluated_epoch_seconds"),
        "episodes": episodes,
    }


def historical_feedback(record: Mapping[str, Any], *, review_id: str, look_index: int):
    """Replay legacy evidence in journal order, without retroactive review authority."""
    return build_feedback_evidence(
        run_id=record["run_id"], candidate_id=record["candidate_id"],
        reward_spec_sha256=record["reward_spec_sha256"], executable_sha256=record["executable_sha256"],
        checkpoint_digest=record["checkpoint_digest"], train_age=record["train_age"], population="development",
        evaluation_receipt_sha256=record["evaluation_receipt_sha256"],
        paid_receipt_sha256=canonical_digest(record["journal_settlement"]),
        chronological_cutoff=_utc(record["journal_order"]).isoformat(), look_index=look_index,
        episodes=record["episodes"], review_boundary_id=review_id, evidence_class=EVIDENCE_RETROSPECTIVE,
    )


def ingest_development_evaluation(root: Path, auth: Mapping[str, Any], attempt_id: str) -> None:
    """Publish a verified look and run the canonical gate when its sealed pair is ready."""
    if auth.get("h5_ingest_development") is not True:
        raise H5Error("automatic H5 development ingestion is outside the grant")
    validate_review_schedule(auth)
    record = read_development_evaluation(root, auth, attempt_id)
    if record["progress_units"] != PROGRESS_UNITS:
        raise H5Error("missing or inconsistent worker declaration of normalized progress units")
    if record["worker_authorization_sha256"] != record["run_id"]:
        raise H5Error("worker evaluation does not bind the sealed grant")
    settlement = record["journal_settlement"]
    completed = _utc(settlement.get("completed_epoch_seconds"))
    evaluated = _utc(record["evaluated_epoch_seconds"])
    if not _utc(auth["issued_epoch_seconds"]) <= evaluated <= completed <= _utc(auth["expires_epoch_seconds"]):
        raise H5Error("evaluation settled outside the grant")
    evidence_root = root / "evidence"
    plan = auth.get("h5_development_reviews", {}).get(record["candidate_id"])
    if plan:
        matching = [i for i, look in enumerate(plan["looks"]) if look["train_age"] == record["train_age"]]
        if matching:
            _ingest_scheduled_look(evidence_root, auth, plan, matching[0], record, completed)
    _publish_once(evidence_root / "development" / f"{attempt_id}.json", record)


def _ingest_scheduled_look(evidence_root, auth, plan, index, record, completed):
    store = TrustedEvidenceStore(evidence_root)
    review_id, candidate = plan["review_boundary_id"], record["candidate_id"]
    run_id, reward, executable = (record[k] for k in ("run_id", "reward_spec_sha256", "executable_sha256"))
    looks = {str(i): {"train_age": look["train_age"], "cutoff": _utc(look["cutoff_epoch_seconds"]).isoformat()}
             for i, look in enumerate(plan["looks"])}
    if completed > _utc(plan["looks"][index]["cutoff_epoch_seconds"]):
        raise H5Error("development evidence settled after the predeclared H5 cutoff")
    registry = store.publish_scenario_registry(record["episodes"])
    store.publish_review_boundary({
        "review_boundary_id": review_id, "authorized": True, "look_index": 0, "looks": looks,
        "run_id": run_id, "candidate_id": candidate, "scenario_registry_sha256": registry,
    })
    identity = {"run_id": run_id, "candidate_id": candidate, "train_age": record["train_age"],
                "reward_spec_sha256": reward, "executable_sha256": executable}
    checkpoint = store.publish_checkpoint({
        **identity, "source_checkpoint_sha256": record["checkpoint_digest"],
        "training_receipt_sha256": record["training_receipt_sha256"],
    })
    evaluation = store.publish_evaluation({
        **identity, "checkpoint_digest": checkpoint, "population": "development", "progress_units": PROGRESS_UNITS,
        "review_boundary_id": review_id, "look_index": index, "scenario_registry_sha256": registry,
        "worker_receipt_sha256": record["evaluation_receipt_sha256"], "episodes": record["episodes"],
    })
    paid = store.publish_settlement({
        **record["journal_settlement"], "checkpoint_digest": checkpoint, "evaluation_receipt_sha256": evaluation,
        "completed_at": completed.isoformat(),
    })
    refs = {
        "run_id": run_id, "candidate_id": candidate, "train_age": record["train_age"],
        "chronological_cutoff": looks[str(index)]["cutoff"], "look_index": index, "review_boundary_id": review_id,
        "checkpoint_digest": checkpoint, "evaluation_receipt_sha256": evaluation, "paid_receipt_sha256": paid,
        "expected_reward_spec_sha256": reward, "expected_executable_sha256": executable,
    }
    current = load_operational_feedback_evidence(store, **refs)
    review_root = evidence_root / "validated_reviews" / review_id
    if index == 1:
        first_path = review_root / "look_0.json"
        if not first_path.is_file():
            raise H5Error("second H5 look arrived without the first settled, predeclared look")
        first_refs = load_json_strict(first_path)
        first = load_operational_feedback_evidence(store, **first_refs)
        first_paid = store.resolve(**{
            key: first_refs[key] for key in ("checkpoint_digest", "evaluation_receipt_sha256",
                                             "paid_receipt_sha256", "review_boundary_id",
                                             "expected_reward_spec_sha256", "expected_executable_sha256")
        }).settlement_receipt
        if _utc(first_paid["completed_epoch_seconds"]) >= completed:
            raise H5Error("second H5 look must settle after the first")
        binding = auth["modular_by_candidate"][candidate]
        parent, _ = verify_sealed_modular_artifact(
            binding["artifact"], allow_archive_only=True, expected_spec_sha256=reward,
            expected_identity=binding["identity"],
        )
        decision = decide_refinement(first, current, parent_spec=parent,
                                     parent_executable_sha256=executable, require_operational=True)
        _publish_once(review_root / "look_1.json", refs)
        _publish_once(review_root / "decision.json", decision.to_dict())
    else:
        _publish_once(review_root / "look_0.json", refs)
