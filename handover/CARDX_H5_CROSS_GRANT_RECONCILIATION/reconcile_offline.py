"""Offline cross-grant reconciliation. No training, evaluation, or reconstruction."""
from __future__ import annotations

import gzip
import json
import pickle
from hashlib import sha256
from pathlib import Path

import numpy as np
from stable_baselines3 import SAC

from cardx.auth_seal import verify_authorization_digest
from cardx.experience.checkpoint_ext import verify_shared_checkpoint
from cardx.h4.contracts import parse_modular_spec
from cardx.h5.contracts import GOAL_COMPONENTS
from cardx.h5.cross_grant import reconcile_cross_grant_looks, seal_cross_grant_lineage
from cardx.h5.decision import decide_refinement
from cardx.h5.evidence_store import TrustedEvidenceStore, load_operational_feedback_evidence
from cardx.h5.feedback import build_look_summary
from cardx.transitions import read_json, write_json

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PHASE_A = REPO / "handover" / "CARDX_H5_SCIENTIFIC_PILOT_PHASE_A"
PARENT_RUN = REPO / "runs" / "h5_scientific_phase_a"
REC2_RUN = REPO / "runs" / "h5_scientific_phase_a_recovery_02"
PARENT_GRANT = PHASE_A / "PHASE_A_GRANT.json"
REC1_GRANT = PHASE_A / "RECOVERY_GRANT.json"
REC2_GRANT = PHASE_A / "RECOVERY_02_GRANT.json"
CID = "gen1_slot_1"
CKPT50 = PARENT_RUN / "candidates" / CID / "checkpoints" / "step_000000050000_2bc9e31198ea_97d7bb45"
REC_CKPT50 = REC2_RUN / "candidates" / CID / "checkpoints" / "step_000000050000_2bc9e31198ea_97d7bb45"
CKPT100 = REC2_RUN / "candidates" / CID / "checkpoints" / "step_000000100000_cfddd29eff30_f7fff26b"


def _sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _load_replay(path: Path):
    with gzip.open(path, "rb") as stream:
        return pickle.load(stream)


def _replay_prefix_equal(left, right, n: int) -> bool:
    for field in ("observations", "next_observations", "actions", "rewards", "dones", "timeouts"):
        a = np.asarray(getattr(left, field)[:n])
        b = np.asarray(getattr(right, field)[:n])
        if a.shape != b.shape or not np.array_equal(a, b):
            return False
    return True


def _optimizer(path: Path) -> dict:
    model = SAC.load(str(path), device="cpu")
    actor_steps = [int(state["step"]) for state in model.actor.optimizer.state.values() if "step" in state]
    critic_steps = [int(state["step"]) for state in model.critic.optimizer.state.values() if "step" in state]
    return {
        "num_timesteps": int(model.num_timesteps),
        "n_updates": int(model._n_updates),
        "actor_opt_steps": sorted(set(actor_steps)),
        "critic_opt_steps": sorted(set(critic_steps)),
    }


def _narrow(summary) -> bool:
    if summary.clean > 2 or summary.unsafe > 2:
        return False
    if summary.safe_timeout < 10:
        return False
    return (2 * summary.negative_safe_timeout) >= summary.safe_timeout


def _components(path: Path) -> list[str]:
    spec = parse_modular_spec(path.read_text(encoding="utf-8"))
    return [term.component for term in spec.components]


def main() -> dict:
    parent = read_json(PARENT_GRANT)
    rec1 = read_json(REC1_GRANT)
    rec2 = read_json(REC2_GRANT)
    parent_sha = verify_authorization_digest(parent)
    rec1_sha = verify_authorization_digest(rec1)
    rec2_sha = verify_authorization_digest(rec2)
    if parent_sha != "630af351f734d32a40afabdad1ddfc5c2bc64bd41d37d0ffb9280d75e473f58c":
        raise RuntimeError("parent grant digest changed")
    if rec2_sha != "08972a6e64c7fbe1beb20fa50056116b4e09fdc2b47176fd2206915b5c28c8fb":
        raise RuntimeError("recovery_02 grant digest changed")

    parent_store = TrustedEvidenceStore(PARENT_RUN / "evidence")
    closeout_store = TrustedEvidenceStore(PHASE_A / "closeout_evidence")
    look0_refs = read_json(PARENT_RUN / "evidence" / "validated_reviews" / "phase_a_gen1_slot_1" / "look_0.json")
    look1_refs = read_json(PHASE_A / "closeout_evidence" / "validated_reviews" / "phase_a_gen1_slot_1" / "look_1.json")
    look_a = load_operational_feedback_evidence(parent_store, **look0_refs)
    look_b = load_operational_feedback_evidence(closeout_store, **look1_refs)
    if look_a.run_id != parent_sha or look_b.run_id != rec2_sha:
        raise RuntimeError("look run_id no longer binds the original grants")

    slot0_spec = parse_modular_spec((PHASE_A / "parents" / "slot_0.reward.json").read_text(encoding="utf-8"))
    slot1_spec = parse_modular_spec((PHASE_A / "parents" / "slot_1.reward.json").read_text(encoding="utf-8"))
    slot0_components = [term.component for term in slot0_spec.components]
    slot1_components = [term.component for term in slot1_spec.components]

    ckpt50 = verify_shared_checkpoint(CKPT50)
    rec50 = verify_shared_checkpoint(REC_CKPT50)
    ckpt100 = verify_shared_checkpoint(CKPT100)
    base50 = read_json(CKPT50 / "checkpoint.json")
    base100 = read_json(CKPT100 / "checkpoint.json")
    parent_manifest = read_json(PARENT_RUN / "candidates" / CID / "transitions" / "manifest.json")
    rec_manifest = read_json(REC2_RUN / "candidates" / CID / "transitions" / "manifest.json")
    parent_shards = parent_manifest["shards"]
    rec_shards = rec_manifest["shards"]
    prefix_ok = all(
        parent_shards[i]["sha256"] == rec_shards[i]["sha256"]
        and parent_shards[i]["head"] == rec_shards[i]["head"]
        and rec_shards[i]["active"] is True
        for i in range(100)
    )
    inactive = [shard for shard in rec_shards if shard.get("active") is False]
    active_after = [shard for shard in rec_shards if shard.get("active") is True and shard["first"] > 50000]
    waste_excluded = (
        len(inactive) == 29
        and inactive[0]["first"] == 50001
        and inactive[-1]["last"] == 64382
        and all(inactive[i]["sha256"] == parent_shards[100 + i]["sha256"] for i in range(29))
    )
    chain_ok = bool(active_after) and active_after[0]["parent"] == parent_shards[99]["head"]
    previous = parent_shards[99]["head"]
    for shard in active_after:
        if shard["parent"] != previous:
            chain_ok = False
            break
        previous = shard["head"]
    chain_ok = chain_ok and previous == "cfddd29eff302564a3cff11b2ff6fc98423115d08257a5991ab3e2cff6226e63"

    replay50 = _load_replay(CKPT50 / "replay.pkl.gz")
    replay100 = _load_replay(CKPT100 / "replay.pkl.gz")
    replay_ok = int(replay50.pos) == 50000 and int(replay100.pos) == 100000 and _replay_prefix_equal(replay50, replay100, 50000)
    opt50 = _optimizer(CKPT50 / "model.zip")
    opt100 = _optimizer(CKPT100 / "model.zip")
    optimizer_ok = (
        opt50["num_timesteps"] == 50000
        and opt50["n_updates"] == 49900
        and opt50["actor_opt_steps"] == [49900]
        and opt100["num_timesteps"] == 100000
        and opt100["n_updates"] == 99900
        and opt100["actor_opt_steps"] == [99900]
    )
    state50 = pickle.loads((CKPT50 / "state.pkl").read_bytes())
    state100 = pickle.loads((CKPT100 / "state.pkl").read_bytes())
    parent_run = read_json(PARENT_RUN / "candidates" / CID / "run.json")
    rec_run = read_json(REC2_RUN / "candidates" / CID / "run.json")
    parent_h2 = read_json(PARENT_RUN / "candidates" / CID / "h2_binding.json")
    rec_h2 = read_json(REC2_RUN / "candidates" / CID / "h2_binding.json")
    train100 = read_json(REC2_RUN / "receipts" / "phase-a-recovery02-train-gen1_slot_1-100000.json")
    eval50 = read_json(PARENT_RUN / "receipts" / "phase-a-eval-gen1_slot_1-50000.json")
    eval100 = read_json(REC2_RUN / "receipts" / "phase-a-recovery02-eval-gen1_slot_1-100000.json")
    panel_ok = all(
        left["scenario_case"] == right["scenario_case"]
        and left["effective_seed"] == right["effective_seed"]
        and left["initial_state_sha256"] == right["initial_state_sha256"]
        and left["initial_observation_sha256"] == right["initial_observation_sha256"]
        for left, right in zip(eval50["rows"], eval100["rows"])
    )
    settle50 = None
    settle100 = None
    for line in (PARENT_RUN / "budget" / "attempts.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("attempt_id") == "phase-a-eval-gen1_slot_1-50000" and row.get("kind") == "settle":
            settle50 = row
    for line in (REC2_RUN / "budget" / "attempts.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("attempt_id") == "phase-a-recovery02-eval-gen1_slot_1-100000" and row.get("kind") == "settle":
            settle100 = row
    train_settle = None
    for line in (REC2_RUN / "budget" / "attempts.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("attempt_id") == "phase-a-recovery02-train-gen1_slot_1-100000" and row.get("kind") == "settle":
            train_settle = row
    chrono_ok = (
        settle50 is not None
        and train_settle is not None
        and settle100 is not None
        and float(settle50["completed_epoch_seconds"])
        < float(train_settle["completed_epoch_seconds"])
        < float(settle100["completed_epoch_seconds"])
        and look_a.look_index == 0
        and look_b.look_index == 1
        and look_a.train_age == 50000
        and look_b.train_age == 100000
    )

    checks = {
        "reward_spec_identity": look_a.reward_spec_sha256 == look_b.reward_spec_sha256 == slot1_spec.content_digest(),
        "executable_identity": look_a.executable_sha256 == look_b.executable_sha256 == parent["modular_by_candidate"][CID]["identity"]["composer_sha256"],
        "learner_configuration": parent_run["configuration"] == rec_run["configuration"]
        and read_json(PARENT_RUN / "candidates" / CID / "sac_resolved.json")
        == read_json(REC2_RUN / "candidates" / CID / "sac_resolved.json")
        and base50["identity"]["configuration_sha256"] == base100["identity"]["configuration_sha256"],
        "training_and_init_seeds": read_json(PARENT_RUN / "candidates" / CID / "init_fingerprint.json")
        == read_json(REC2_RUN / "candidates" / CID / "init_fingerprint.json")
        and parent_run["scenario_contract"] == rec_run["scenario_contract"],
        "environment_contract": ckpt50["env_contract"] == ckpt100["env_contract"] == "crowdnav-h10-obs116-act2"
        and state50["this_seed"] == state100["this_seed"] == 5200001,
        "donor_identity": parent_h2["donor_digest"] == rec_h2["donor_digest"] == parent["donor"]["expected_digest"]
        and ckpt50["bank_content_digest"] == ckpt100["bank_content_digest"],
        "checkpoint_ancestry": ckpt50["files"]["checkpoint.json"] == rec50["files"]["checkpoint.json"]
        and train100["resume"] is True
        and train100["checkpoint_digest"] == ckpt100["files"]["checkpoint.json"]
        and chain_ok,
        "replay_prefix_continuity": replay_ok and _sha(CKPT50 / "replay.pkl.gz") == _sha(REC_CKPT50 / "replay.pkl.gz"),
        "optimizer_continuity": optimizer_ok,
        "committed_training_age": parent_h2["absolute_committed_fidelity"] == 50000
        and rec_h2["absolute_committed_fidelity"] == 100000
        and base100["training_steps"] == 100000,
        "authorization_lineage": rec_run["authorization_sha256"] == rec2_sha
        and rec_run.get("recovery_parent_authorization_sha256") == parent_sha
        and rec2.get("parent_authorization_sha256") == parent_sha
        and rec2.get("prior_recovery_authorization_sha256") == rec1_sha,
        "receipt_integrity": eval50["checkpoint_digest"] == ckpt50["files"]["checkpoint.json"]
        and eval100["checkpoint_digest"] == ckpt100["files"]["checkpoint.json"]
        and look_a.evaluation_receipt_sha256 == look0_refs["evaluation_receipt_sha256"]
        and look_b.evaluation_receipt_sha256 == look1_refs["evaluation_receipt_sha256"],
        "development_scenario_equivalence": panel_ok and look_a.review_boundary_id == look_b.review_boundary_id,
        "chronological_evidence_ordering": chrono_ok,
        "resume_source_checkpoint_preserved": _sha(CKPT50 / "checkpoint.json") == _sha(REC_CKPT50 / "checkpoint.json")
        and _sha(PARENT_RUN / "candidates" / CID / "state_fingerprint_000000050000.json")
        == _sha(REC2_RUN / "candidates" / CID / "state_fingerprint_000000050000.json"),
        "failed_attempt_shards_excluded_from_committed_prefix": waste_excluded and prefix_ok,
    }

    lineage = seal_cross_grant_lineage(
        scientific_experiment_id="h5-scientific-phase-a",
        candidate_id=CID,
        look_a_run_id=look_a.run_id,
        look_b_run_id=look_b.run_id,
        look_a_checkpoint_digest=look_a.checkpoint_digest,
        look_b_checkpoint_digest=look_b.checkpoint_digest,
        look_a_source_checkpoint_sha256=ckpt50["files"]["checkpoint.json"],
        look_b_source_checkpoint_sha256=ckpt100["files"]["checkpoint.json"],
        resume_source_checkpoint_sha256=rec50["files"]["checkpoint.json"],
        reward_spec_sha256=look_a.reward_spec_sha256,
        executable_sha256=look_a.executable_sha256,
        configuration_sha256=base50["identity"]["configuration_sha256"],
        scenario_manifest_sha256=base50["identity"]["scenario_manifest_sha256"],
        init_fingerprint_sha256=_sha(PARENT_RUN / "candidates" / CID / "init_fingerprint.json"),
        donor_digest=parent["donor"]["expected_digest"],
        authorization_lineage=[parent_sha, rec1_sha, rec2_sha],
        look_a_evaluation_receipt_sha256=look_a.evaluation_receipt_sha256,
        look_b_evaluation_receipt_sha256=look_b.evaluation_receipt_sha256,
        look_a_paid_receipt_sha256=look_a.paid_receipt_sha256,
        look_b_paid_receipt_sha256=look_b.paid_receipt_sha256,
        committed_age_a=look_a.train_age,
        committed_age_b=look_b.train_age,
        continuity_checks=checks,
    )
    reconciliation = reconcile_cross_grant_looks(
        look_a,
        look_b,
        lineage=lineage,
        parent_spec=slot1_spec,
        parent_executable_sha256=look_a.executable_sha256,
        require_operational=True,
    )
    original = decide_refinement(
        look_a,
        look_b,
        parent_spec=slot1_spec,
        parent_executable_sha256=look_a.executable_sha256,
        require_operational=True,
    )

    slot0_looks = [
        load_operational_feedback_evidence(
            parent_store,
            **read_json(PARENT_RUN / "evidence" / "validated_reviews" / "phase_a_gen1_slot_0" / f"look_{index}.json"),
        )
        for index in (0, 1)
    ]
    slot0_summaries = [build_look_summary(item) for item in slot0_looks]
    slot1_summaries = [build_look_summary(look_a), build_look_summary(look_b)]
    slot0_decision = read_json(PARENT_RUN / "evidence" / "validated_reviews" / "phase_a_gen1_slot_0" / "decision.json")

    def eligibility(components: list[str], summaries) -> dict:
        present = {name: name in components for name in sorted(GOAL_COMPONENTS)}
        structural = not any(present.values())
        empirical = all(_narrow(summary) for summary in summaries)
        return {
            "components": components,
            "goal_components_present": present,
            "structural_trigger_eligible": structural,
            "empirical_narrow_trigger_both_looks": empirical,
            "look_summaries": [
                {
                    "clean": summary.clean,
                    "unsafe": summary.unsafe,
                    "safe_timeout": summary.safe_timeout,
                    "negative_safe_timeout": summary.negative_safe_timeout,
                    "median_progress": summary.median_progress,
                    "narrow_trigger": _narrow(summary),
                }
                for summary in summaries
            ],
        }

    slot0_elig = eligibility(slot0_components, slot0_summaries)
    slot1_elig = eligibility(slot1_components, slot1_summaries)
    selective_exercised = (
        slot0_decision["code"] == "ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION"
        or reconciliation["reconciled_code"] == "ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION"
    )

    report = {
        "boundary": "WAIT_AT_H5_SCIENTIFIC_DESIGN_REVIEW",
        "lineage_verdict": "CONTINUITY_DEMONSTRATED" if all(checks.values()) and reconciliation["lineage_verified"] else "HOLD_INCOMPARABLE_EVIDENCE",
        "continuity_checks": checks,
        "identity_layers": {
            "scientific_experiment_id": "h5-scientific-phase-a",
            "logical_candidate_training_lineage": CID,
            "physical_execution_attempts": [
                "phase-a-train-gen1_slot_1-50000",
                "phase-a-eval-gen1_slot_1-50000",
                "phase-a-train-gen1_slot_1-100000",
                "phase-a-recovery-train-gen1_slot_1-100000",
                "phase-a-recovery02-train-gen1_slot_1-100000",
                "phase-a-recovery02-eval-gen1_slot_1-100000",
            ],
            "authorization_grants": {
                "parent": parent_sha,
                "recovery_01": rec1_sha,
                "recovery_02": rec2_sha,
            },
        },
        "original_slot1_operational_decision": original.to_dict(),
        "reconciled_slot1_decision": reconciliation,
        "slot0_original_operational_decision": slot0_decision,
        "structural_eligibility": {
            "gen1_slot_0": slot0_elig,
            "gen1_slot_1": slot1_elig,
        },
        "positive_selective_refinement_exercised": selective_exercised,
        "new_interactions": {"train_probe": 0, "development": 0, "reconstruction": 0},
        "llm_requests": 0,
        "api_cost_usd": 0,
        "phase_b_started": False,
        "held_out_accessed": False,
    }
    write_json(HERE / "LINEAGE_INTEGRITY.json", {
        "verdict": report["lineage_verdict"],
        "checks": checks,
        "optimizer_50k": opt50,
        "optimizer_100k": opt100,
        "replay_50k_pos": int(replay50.pos),
        "replay_100k_pos": int(replay100.pos),
        "state_50k": {"this_seed": state50["this_seed"], "start_case": state50["start_case"], "case_counter": state50["case_counter"], "prefix_len": len(state50["prefix"])},
        "state_100k": {"this_seed": state100["this_seed"], "start_case": state100["start_case"], "case_counter": state100["case_counter"], "prefix_len": len(state100["prefix"])},
        "parent_waste_shards": {"first": 50001, "last": 64382, "count": 29, "committed": False},
        "recovery_inactive_copied_waste_shards": len(inactive),
        "active_continuation_shards": len(active_after),
        "identity_layers": report["identity_layers"],
    })
    write_json(HERE / "CROSS_GRANT_LINEAGE.json", lineage.to_dict())
    write_json(HERE / "SLOT1_RECONCILIATION.json", reconciliation)
    write_json(HERE / "ORIGINAL_SLOT1_OPERATIONAL_DECISION.json", original.to_dict())
    write_json(HERE / "STRUCTURAL_ELIGIBILITY.json", report["structural_eligibility"])
    write_json(HERE / "REVIEW_RESULT.json", report)
    return report


if __name__ == "__main__":
    result = main()
    print(json.dumps({
        "lineage_verdict": result["lineage_verdict"],
        "checks": result["continuity_checks"],
        "original": result["original_slot1_operational_decision"]["code"],
        "reconciled": result["reconciled_slot1_decision"]["reconciled_code"],
        "lineage_verified": result["reconciled_slot1_decision"]["lineage_verified"],
        "notes": result["reconciled_slot1_decision"]["reconciled_notes"],
        "selective_exercised": result["positive_selective_refinement_exercised"],
        "slot0": result["structural_eligibility"]["gen1_slot_0"],
        "slot1": result["structural_eligibility"]["gen1_slot_1"],
    }, indent=2))
