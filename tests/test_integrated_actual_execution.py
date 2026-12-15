"""Actual integrated execution engine tests — not illustrative mocks."""
from __future__ import annotations

from pathlib import Path

import pytest

from cardx.h2.contracts import (
    REFERENCE_SHARED_THIN_3,
    REFERENCE_SHARED_THIN_3_SMOKE,
    THIN3_MAX_NOMINAL_TRAIN,
    THIN3_SMOKE_MAX_NOMINAL_TRAIN,
)
from cardx.h4.composer import archived_modular_specs
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h4.generation import admit_three_slot_generation
from cardx.h5.contracts import H5Error
from cardx.h5.offline import make_look_episodes
from cardx.integrated.execution import (
    IntegratedExecutionOwner,
    WorkerReceipt,
    smoke_receipts_for_ranking,
    thin3_arms,
)
from cardx.resources import BudgetExceeded


def _no_goal_parent() -> ModularRewardSpec:
    return ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=(
            TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
            TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
        ),
    )


def test_thin3_planned_costs():
    assert REFERENCE_SHARED_THIN_3["total_committed_train"] == THIN3_MAX_NOMINAL_TRAIN == 450_000
    assert REFERENCE_SHARED_THIN_3_SMOKE["total_committed_train"] == THIN3_SMOKE_MAX_NOMINAL_TRAIN == 3_500


def test_ordinary_selection_changes_with_observations(tmp_path):
    owner = IntegratedExecutionOwner(tmp_path / "run_a", policy="SHARED_THIN_3_SMOKE_V1")
    arms = thin3_arms()
    r1 = owner.run_thin_search(
        search_id="sel-1",
        arms=arms,
        receipts=smoke_receipts_for_ranking(ranking=("r0", "r1", "r2")),
        verification_receipt=WorkerReceipt("r0", 2000, 14, 0, verification_clean=60, verification_unsafe=2),
    )
    assert r1["selected"] == "r0"
    assert r1["committed_train"] == 3_500
    assert r1["verification_passed"] is True

    owner2 = IntegratedExecutionOwner(tmp_path / "run_a2", policy="SHARED_THIN_3_SMOKE_V1")
    r2 = owner2.run_thin_search(
        search_id="sel-2",
        arms=thin3_arms(),
        receipts=smoke_receipts_for_ranking(ranking=("r2", "r1", "r0")),
        verification_receipt=WorkerReceipt("r2", 2000, 14, 0, verification_clean=60, verification_unsafe=1),
    )
    assert r2["selected"] == "r2"
    assert r1["selected"] != r2["selected"]


def test_no_eligible_finalist_abstains(tmp_path):
    owner = IntegratedExecutionOwner(tmp_path / "run_e", policy="SHARED_THIN_3_SMOKE_V1")
    result = owner.run_thin_search(
        search_id="abs-1",
        arms=thin3_arms(),
        receipts=smoke_receipts_for_ranking(ranking=("r0", "r1", "r2"), eligible_finalist=False),
    )
    assert result["selected"] is None
    assert result["abstained"] is True
    assert result["committed_train"] == 2_500  # 3*500 + 2*500, no full


def test_verification_failure_no_runner_up(tmp_path):
    owner = IntegratedExecutionOwner(tmp_path / "run_f", policy="SHARED_THIN_3_SMOKE_V1")
    result = owner.run_thin_search(
        search_id="ver-fail",
        arms=thin3_arms(),
        receipts=smoke_receipts_for_ranking(ranking=("r0", "r1", "r2")),
        verification_receipt=WorkerReceipt("r0", 2000, 14, 0, verification_clean=10, verification_unsafe=20),
    )
    assert result["selected"] is None
    assert result["abstained"] is True
    assert result["runner_up_release"] is False
    assert result["stop_reason"] == "VERIFICATION_FAILED_NO_RUNNER_UP"


def test_invalid_duplicate_proposal():
    maps = archived_modular_specs()
    env = {"slot_0": maps["A"].to_dict(), "slot_1": maps["A"].to_dict(), "slot_2": maps["B"].to_dict()}
    receipt = admit_three_slot_generation(env)
    assert receipt.status == "incomplete"
    assert any(s.status == "rejected" for s in receipt.slots)


def test_budget_exhaustion_via_journal(tmp_path):
    owner = IntegratedExecutionOwner(tmp_path / "run_h", policy="SHARED_THIN_3_SMOKE_V1")
    owner.charge_attempt("ok-1", train=100, development=20)
    with pytest.raises(BudgetExceeded):
        # Exhaust remaining train_probe (limit 20000, already used 100)
        owner.charge_attempt("too-big", train=20_000, development=0)


def test_scientific_thin3_schedule(tmp_path):
    owner = IntegratedExecutionOwner(tmp_path / "run_sci", policy="SHARED_THIN_3_V1")
    result = owner.run_thin_search(
        search_id="sci-1",
        arms=thin3_arms(),
        receipts=smoke_receipts_for_ranking(
            ranking=("r0", "r1", "r2"),
            screen=50_000,
            promote=100_000,
            full=300_000,
        ),
        verification_receipt=WorkerReceipt("r0", 300_000, 14, 0, verification_clean=70, verification_unsafe=1),
    )
    assert result["selected"] == "r0"
    assert result["committed_train"] == 450_000


def test_h5_child_and_insufficient_evidence(tmp_path):
    from cardx.h4.composer import modular_reward_identity
    from cardx.h5.evidence_store import publish_matched_look_pair
    from cardx.integrated.execution import make_generation_authorization

    maps = archived_modular_specs()
    parent = _no_goal_parent()
    owner = IntegratedExecutionOwner(tmp_path / "run_h5")
    sealed = owner.admit_and_seal_generation(
        {"slot_0": maps["A"], "slot_1": maps["B"], "slot_2": maps["C"]},
        generation_id="gen1",
    )
    assert sealed["admission"]["status"] == "complete"

    # Test-only publisher creates store artifacts; operational path only resolves them.
    ident = modular_reward_identity(parent)
    pub = publish_matched_look_pair(
        owner._evidence,
        run_id="run_h5_ok",
        candidate_id="reviewed_parent",
        reward_spec_sha256=parent.content_digest(),
        executable_sha256=ident["composer_sha256"],
        review_boundary_id="review_h5_ok",
        episodes_a=make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12),
        episodes_b=make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12),
    )
    auth = make_generation_authorization(
        generation_id="gen2",
        authorized_generation_boundary="boundary-gen2",
        parent_spec_sha256=parent.content_digest(),
        review_boundary_id="review_h5_ok",
        permitted_slots=["slot_1"],
    )
    child = owner.maybe_h5_child(
        parent_spec=parent,
        review_boundary_id="review_h5_ok",
        generation_id="gen2",
        candidate_slot="slot_1",
        independent_a=maps["A"],
        independent_b=maps["B"],
        generation_authorization=auth,
        look_a_refs={
            "train_age": pub["look_a"]["age"],
            "chronological_cutoff": pub["look_a"]["cutoff"],
            "look_index": 0,
            "checkpoint_digest": pub["look_a"]["checkpoint"],
            "evaluation_receipt_sha256": pub["look_a"]["evaluation"],
            "paid_receipt_sha256": pub["look_a"]["paid"],
        },
        look_b_refs={
            "train_age": pub["look_b"]["age"],
            "chronological_cutoff": pub["look_b"]["cutoff"],
            "look_index": 1,
            "checkpoint_digest": pub["look_b"]["checkpoint"],
            "evaluation_receipt_sha256": pub["look_b"]["evaluation"],
            "paid_receipt_sha256": pub["look_b"]["paid"],
        },
        run_id=pub["run_id"],
        candidate_id=pub["candidate_id"],
    )
    assert child["h5_edit"] is True
    assert child["authorizes_training"] is False
    assert child["authorizes_release"] is False

    eng = owner.engineering_h5_fixture_child(
        parent_spec=parent,
        independent_a=maps["A"],
        independent_b=maps["B"],
        candidate_slot="slot_0",
    )
    assert eng["evidence_class"] == "engineering_forced_fixture"
    assert eng["operational_authorized"] is False
    assert eng["authorizes_policy_release"] is False


def test_stale_reward_rejected_on_h5(tmp_path):
    maps = archived_modular_specs()
    parent = _no_goal_parent()
    owner = IntegratedExecutionOwner(tmp_path / "run_stale")
    # Publish evidence for parent, then try decision with different parent via tx internals
    from cardx.h5.evidence_store import publish_matched_look_pair, load_operational_feedback_evidence
    from cardx.h4.composer import modular_reward_identity
    from cardx.integrated.execution import make_generation_authorization
    from cardx.h5.transaction import execute_operational_refinement_transaction

    ident = modular_reward_identity(parent)
    pub = publish_matched_look_pair(
        owner._evidence,
        run_id="run_stale",
        candidate_id="c",
        reward_spec_sha256=parent.content_digest(),
        executable_sha256=ident["composer_sha256"],
        review_boundary_id="rev_stale",
        episodes_a=make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12),
        episodes_b=make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12),
    )
    a = load_operational_feedback_evidence(
        owner._evidence,
        run_id=pub["run_id"],
        candidate_id=pub["candidate_id"],
        train_age=pub["look_a"]["age"],
        chronological_cutoff=pub["look_a"]["cutoff"],
        look_index=0,
        review_boundary_id="rev_stale",
        checkpoint_digest=pub["look_a"]["checkpoint"],
        evaluation_receipt_sha256=pub["look_a"]["evaluation"],
        paid_receipt_sha256=pub["look_a"]["paid"],
        expected_reward_spec_sha256=parent.content_digest(),
        expected_executable_sha256=ident["composer_sha256"],
    )
    b = load_operational_feedback_evidence(
        owner._evidence,
        run_id=pub["run_id"],
        candidate_id=pub["candidate_id"],
        train_age=pub["look_b"]["age"],
        chronological_cutoff=pub["look_b"]["cutoff"],
        look_index=1,
        review_boundary_id="rev_stale",
        checkpoint_digest=pub["look_b"]["checkpoint"],
        evaluation_receipt_sha256=pub["look_b"]["evaluation"],
        paid_receipt_sha256=pub["look_b"]["paid"],
        expected_reward_spec_sha256=parent.content_digest(),
        expected_executable_sha256=ident["composer_sha256"],
    )
    auth = make_generation_authorization(
        generation_id="g",
        authorized_generation_boundary="b",
        parent_spec_sha256=maps["A"].content_digest(),  # wrong parent in auth
        review_boundary_id="rev_stale",
        permitted_slots=["slot_0"],
    )
    with pytest.raises(H5Error):
        execute_operational_refinement_transaction(
            review_id="rev_stale",
            generation_id="g",
            candidate_slot="slot_0",
            parent_spec=maps["A"],
            look_a=a,
            look_b=b,
            independent_mock_a=maps["B"],
            independent_mock_b=maps["C"],
            generation_authorization=auth,
            ledger=owner._ledger,
        )


def test_interrupted_in_flight_resume(tmp_path):
    from cardx.h5.durable_ledger import DurableRefinementLedger

    ledger = DurableRefinementLedger(tmp_path / "led")
    claim = ledger.begin(
        review_id="rev_resume",
        review_boundary_id="rev_resume",
        evidence_digest_a="a" * 64,
        evidence_digest_b="b" * 64,
        generation_id="g1",
        candidate_slot="slot_0",
        parent_spec_sha256="c" * 64,
    )
    assert claim["status"] == "in_flight"
    # Fresh process same root — idempotent resume of identical claim
    ledger2 = DurableRefinementLedger(tmp_path / "led")
    resumed = ledger2.begin(
        review_id="rev_resume",
        review_boundary_id="rev_resume",
        evidence_digest_a="a" * 64,
        evidence_digest_b="b" * 64,
        generation_id="g1",
        candidate_slot="slot_0",
        parent_spec_sha256="c" * 64,
    )
    assert resumed["status"] == "in_flight"
    ledger2.complete(review_id="rev_resume", transaction_digest="d" * 64, payload={"ok": True})
    with pytest.raises(H5Error, match="at most one"):
        ledger2.begin(
            review_id="rev_resume",
            review_boundary_id="rev_resume",
            evidence_digest_a="a" * 64,
            evidence_digest_b="b" * 64,
            generation_id="g1",
            candidate_slot="slot_0",
            parent_spec_sha256="c" * 64,
        )
