from copy import deepcopy
from hashlib import sha256

import pytest

from cardx.h4.integration import seal_modular_artifact
from cardx.h5.contracts import H5Error
from cardx.h5.offline import make_look_episodes
from cardx.integrated import h5_evaluation
from cardx.integrated.campaign_ledger import read_settled_worker_receipt
from cardx.integrated.live_smoke import no_goal_parent
from cardx.transitions import read_json, write_json


@pytest.fixture
def scheduled_worker_records(tmp_path, monkeypatch):
    parent = no_goal_parent()
    artifact = tmp_path / "parent.reward.json"
    identity = seal_modular_artifact(parent, artifact)
    auth = {
        "h5_ingest_development": True, "issued_epoch_seconds": 1000, "expires_epoch_seconds": 2000,
        "candidate_configs": {"parent": {"horizon": 1000}},
        "modular_by_candidate": {"parent": {"artifact": str(artifact), "identity": identity,
                                            "spec_sha256": parent.content_digest()}},
        "h5_development_reviews": {"parent": {"review_boundary_id": "review", "looks": [
            {"train_age": 500, "cutoff_epoch_seconds": 1400}, {"train_age": 1000, "cutoff_epoch_seconds": 1800},
        ]}},
    }
    episodes = make_look_episodes(n_unsafe=18)
    for row in episodes:
        row["initial_observation_sha256"] = sha256(row["scenario_case"].encode()).hexdigest()

    def record(age, digest, completion):
        return {
            "run_id": "1" * 64, "candidate_id": "parent", "train_age": age, "attempt_id": f"eval-{age}",
            "reward_spec_sha256": parent.content_digest(), "executable_sha256": identity["composer_sha256"],
            "checkpoint_digest": digest * 64, "evaluation_receipt_sha256": digest.upper() * 64,
            "journal_settlement": {"attempt_id": f"eval-{age}", "used": {"development": 4000},
                                   "completed_epoch_seconds": completion, "status": "complete",
                                   "updates_completed": 0},
            "training_receipt_sha256": "2" * 64, "episodes": deepcopy(episodes),
            "progress_units": h5_evaluation.PROGRESS_UNITS, "evaluated_epoch_seconds": completion - 1,
            "worker_authorization_sha256": "1" * 64,
        }

    records = {"eval-500": record(500, "a", 1300), "eval-1000": record(1000, "b", 1700)}
    monkeypatch.setattr(h5_evaluation, "read_development_evaluation",
                        lambda root, auth, attempt_id: records[attempt_id])
    return auth, records


def test_scheduled_looks_publish_once_and_run_h5_gate(tmp_path, scheduled_worker_records):
    auth, _ = scheduled_worker_records
    for attempt in ("eval-500", "eval-1000", "eval-500", "eval-1000"):
        h5_evaluation.ingest_development_evaluation(tmp_path, auth, attempt)
    directory = tmp_path / "evidence" / "validated_reviews" / "review"
    decision = read_json(directory / "decision.json")
    assert decision["code"] == "HOLD_SEVERE_UNSAFE"
    assert decision["operational"] and not decision["selective_add_permitted"]
    assert not decision["is_authorization"]
    assert read_json(directory / "look_1.json")["train_age"] == 1000


@pytest.mark.parametrize("defect", ("missing_first", "late", "observation", "wrong_grant", "no_units"))
def test_scheduled_look_rejects_misbound_evidence(tmp_path, scheduled_worker_records, defect):
    auth, records = scheduled_worker_records
    if defect != "missing_first":
        h5_evaluation.ingest_development_evaluation(tmp_path, auth, "eval-500")
    second = records["eval-1000"]
    if defect == "late":
        second["journal_settlement"]["completed_epoch_seconds"] = 1801
    elif defect == "observation":
        second["episodes"][0]["initial_observation_sha256"] = "f" * 64
    elif defect == "wrong_grant":
        second["worker_authorization_sha256"] = "9" * 64
    elif defect == "no_units":
        second["progress_units"] = None
    with pytest.raises(H5Error):
        h5_evaluation.ingest_development_evaluation(tmp_path, auth, "eval-1000")
    assert not (tmp_path / "evidence" / "validated_reviews" / "review" / "decision.json").exists()


def test_worker_receipt_must_be_paid_and_match_hashed_bytes(tmp_path):
    path = tmp_path / "eval.json"
    receipt = {"attempt_id": "eval", "kind": "development", "charged_evaluation_interactions": 4000,
               "physical_evaluation_steps": 1800}
    write_json(path, receipt)
    settlement = {"receipt_sha256": sha256(path.read_bytes()).hexdigest(), "status": "complete",
                  "used": {"development": 4000}, "physical": {"development": 1800},
                  "wall_seconds": 1.0, "cpu_seconds": 1.0, "updates_started": 0, "updates_completed": 0}
    snapshot = {"settlements": {"eval": settlement}}
    assert read_settled_worker_receipt(path, "eval", {"kind": "development"}, snapshot)["settlement_status"] == "complete"
    write_json(path, {**receipt, "physical_evaluation_steps": 1})
    with pytest.raises(H5Error, match="unbound receipt"):
        read_settled_worker_receipt(path, "eval", {"kind": "development"}, snapshot)
    with pytest.raises(H5Error, match="incomplete journal settlement"):
        read_settled_worker_receipt(path, "eval", {"kind": "development"}, {"settlements": {}})
