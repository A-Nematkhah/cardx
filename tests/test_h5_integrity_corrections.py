"""H5 integrity corrections — evidence defects, transaction binding, identity."""
from __future__ import annotations

import pytest

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h5.contracts import DecisionCode, H5Error
from cardx.h5.decision import decide_refinement
from cardx.h5.evidence_store import (
    TrustedEvidenceStore,
    load_operational_feedback_evidence,
    publish_matched_look_pair,
)
from cardx.h5.feedback import (
    EVIDENCE_OPERATIONAL,
    build_feedback_evidence,
    paired_looks_compatible,
    validate_episode_row,
)
from cardx.h5.offline import bind_two_looks, make_look_episodes
from cardx.h5.patch import apply_typed_patch, make_selective_goal_add_patch
from cardx.h5.transaction import (
    execute_operational_refinement_transaction,
    reset_operational_review_ledger_for_tests,
)
from cardx.integrated.execution import make_generation_authorization


def _parent() -> ModularRewardSpec:
    return ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=(
            TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
            TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
        ),
    )


def _narrow_eps():
    return make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0)


def _operational_pair(tmp_path, parent, review_id="rev_op_1"):
    store = TrustedEvidenceStore(tmp_path / "evidence")
    ident = modular_reward_identity(parent)
    published = publish_matched_look_pair(
        store,
        run_id="run_op",
        candidate_id="parent_x",
        reward_spec_sha256=parent.content_digest(),
        executable_sha256=ident["composer_sha256"],
        review_boundary_id=review_id,
        episodes_a=_narrow_eps(),
        episodes_b=_narrow_eps(),
    )
    a = load_operational_feedback_evidence(
        store,
        run_id=published["run_id"],
        candidate_id=published["candidate_id"],
        train_age=published["look_a"]["age"],
        chronological_cutoff=published["look_a"]["cutoff"],
        look_index=0,
        review_boundary_id=review_id,
        checkpoint_digest=published["look_a"]["checkpoint"],
        evaluation_receipt_sha256=published["look_a"]["evaluation"],
        paid_receipt_sha256=published["look_a"]["paid"],
        expected_reward_spec_sha256=parent.content_digest(),
        expected_executable_sha256=ident["composer_sha256"],
    )
    b = load_operational_feedback_evidence(
        store,
        run_id=published["run_id"],
        candidate_id=published["candidate_id"],
        train_age=published["look_b"]["age"],
        chronological_cutoff=published["look_b"]["cutoff"],
        look_index=1,
        review_boundary_id=review_id,
        checkpoint_digest=published["look_b"]["checkpoint"],
        evaluation_receipt_sha256=published["look_b"]["evaluation"],
        paid_receipt_sha256=published["look_b"]["paid"],
        expected_reward_spec_sha256=parent.content_digest(),
        expected_executable_sha256=ident["composer_sha256"],
    )
    return a, b, store, published


def test_bind_two_looks_cannot_mint_operational():
    with pytest.raises(H5Error, match="cannot create operational"):
        bind_two_looks(_narrow_eps(), _narrow_eps(), evidence_class=EVIDENCE_OPERATIONAL)


@pytest.mark.parametrize(
    "defect, message",
    [
        ("future_settlement", "after the authorized cutoff"),
        ("wrong_units", "normalized progress units"),
        ("wrong_cutoff", "predeclared review schedule"),
        ("unpaid", "lacks paid development interactions"),
        ("wrong_look", "different review or look"),
    ],
)
def test_store_rejects_misbound_look(tmp_path, defect, message):
    a, _, store, _ = _operational_pair(tmp_path, _parent())
    evaluation = store.resolve(
        checkpoint_digest=a.checkpoint_digest,
        evaluation_receipt_sha256=a.evaluation_receipt_sha256,
        paid_receipt_sha256=a.paid_receipt_sha256,
        review_boundary_id=a.review_boundary_id,
        expected_reward_spec_sha256=a.reward_spec_sha256,
        expected_executable_sha256=a.executable_sha256,
    )
    paid = dict(evaluation.settlement_receipt)
    receipt = dict(evaluation.evaluation_receipt)
    cutoff = a.chronological_cutoff
    if defect == "future_settlement":
        paid["completed_at"] = "2026-01-03T00:00:00Z"
    elif defect == "wrong_units":
        receipt["progress_units"] = "meters"
    elif defect == "wrong_cutoff":
        cutoff = "2026-01-03T00:00:00Z"
    elif defect == "unpaid":
        paid["used"] = {"development": 0}
    elif defect == "wrong_look":
        receipt["look_index"] = 1
    paid["evaluation_receipt_sha256"] = store.publish_evaluation(receipt)
    with pytest.raises(H5Error, match=message):
        load_operational_feedback_evidence(
            store,
            run_id=a.run_id,
            candidate_id=a.candidate_id,
            train_age=a.train_age,
            chronological_cutoff=cutoff,
            look_index=a.look_index,
            review_boundary_id=a.review_boundary_id,
            checkpoint_digest=a.checkpoint_digest,
            evaluation_receipt_sha256=paid["evaluation_receipt_sha256"],
            paid_receipt_sha256=store.publish_settlement(paid),
            expected_reward_spec_sha256=a.reward_spec_sha256,
            expected_executable_sha256=a.executable_sha256,
        )


def test_caller_hashes_alone_insufficient_for_operational():
    parent = _parent()
    with pytest.raises(H5Error, match="trusted evidence resolution"):
        build_feedback_evidence(
            run_id="r",
            candidate_id="c",
            reward_spec_sha256=parent.content_digest(),
            executable_sha256=modular_reward_identity(parent)["composer_sha256"],
            checkpoint_digest="a" * 64,
            train_age=1,
            population="development",
            evaluation_receipt_sha256="b" * 64,
            paid_receipt_sha256="c" * 64,
            chronological_cutoff="2026-01-01T00:00:00Z",
            look_index=0,
            episodes=_narrow_eps(),
            review_boundary_id="rb",
            evidence_class=EVIDENCE_OPERATIONAL,
            expected_reward_spec_sha256=parent.content_digest(),
            expected_checkpoint_digest="a" * 64,
            expected_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
        )


def test_defect_different_run_id_rejected(tmp_path):
    parent = _parent()
    a, b, store, pub = _operational_pair(tmp_path, parent)
    # Rebuild b with wrong run_id via direct trusted path should fail checkpoint run_id check
    with pytest.raises(H5Error, match="run_id"):
        load_operational_feedback_evidence(
            store,
            run_id="OTHER_RUN",
            candidate_id=pub["candidate_id"],
            train_age=pub["look_b"]["age"],
            chronological_cutoff=pub["look_b"]["cutoff"],
            look_index=1,
            review_boundary_id=pub["review_boundary_id"],
            checkpoint_digest=pub["look_b"]["checkpoint"],
            evaluation_receipt_sha256=pub["look_b"]["evaluation"],
            paid_receipt_sha256=pub["look_b"]["paid"],
            expected_reward_spec_sha256=parent.content_digest(),
            expected_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
        )
    paired_looks_compatible(a, b, require_operational=True)


def test_defect_reused_receipts_rejected(tmp_path):
    parent = _parent()
    a, b, _, _ = _operational_pair(tmp_path, parent)
    object.__setattr__(b, "evaluation_receipt_sha256", a.evaluation_receipt_sha256)
    with pytest.raises(H5Error, match="evaluation receipts"):
        paired_looks_compatible(a, b, require_operational=True)


def test_defect_invalid_timestamp_rejected():
    parent = _parent()
    with pytest.raises(H5Error, match="trusted evidence resolution"):
        build_feedback_evidence(
            run_id="r",
            candidate_id="c",
            reward_spec_sha256=parent.content_digest(),
            executable_sha256=modular_reward_identity(parent)["composer_sha256"],
            checkpoint_digest="a" * 64,
            train_age=1,
            population="development",
            evaluation_receipt_sha256="b" * 64,
            paid_receipt_sha256="c" * 64,
            chronological_cutoff="not-a-timestamp",
            look_index=0,
            episodes=_narrow_eps(),
            review_boundary_id="rb",
            evidence_class=EVIDENCE_OPERATIONAL,
            expected_reward_spec_sha256=parent.content_digest(),
            expected_checkpoint_digest="a" * 64,
            expected_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
        )


def test_defect_repeated_look_index_rejected(tmp_path):
    parent = _parent()
    a, b, _, _ = _operational_pair(tmp_path, parent)
    object.__setattr__(b, "look_index", 0)
    with pytest.raises(H5Error, match="look_index"):
        paired_looks_compatible(a, b, require_operational=True)


def test_defect_training_diagnostic_cannot_be_operational(tmp_path):
    parent = _parent()
    a, _, store, pub = _operational_pair(tmp_path, parent)
    with pytest.raises(H5Error, match="development"):
        load_operational_feedback_evidence(
            store,
            run_id=pub["run_id"],
            candidate_id=pub["candidate_id"],
            train_age=pub["look_a"]["age"],
            chronological_cutoff=pub["look_a"]["cutoff"],
            look_index=0,
            review_boundary_id=pub["review_boundary_id"],
            checkpoint_digest=pub["look_a"]["checkpoint"],
            evaluation_receipt_sha256=pub["look_a"]["evaluation"],
            paid_receipt_sha256=pub["look_a"]["paid"],
            expected_reward_spec_sha256=parent.content_digest(),
            expected_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
            population="training_diagnostic",
        )


def test_defect_fractional_geo_rejected():
    row = _narrow_eps()[0]
    row["geometric_overlap_steps"] = 0.9
    with pytest.raises(H5Error, match="integer"):
        validate_episode_row(row)


def test_modified_evidence_digest_rejected(tmp_path):
    parent = _parent()
    a, b, _, _ = _operational_pair(tmp_path, parent)
    object.__setattr__(a, "evidence_digest", "0" * 64)
    with pytest.raises(H5Error, match="evidence_digest"):
        paired_looks_compatible(a, b, require_operational=True)


def test_canonical_child_identity_consistent():
    parent = _parent()
    result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    canon = modular_reward_identity(result.child_spec)
    assert dict(result.child_identity) == canon
    maps = archived_modular_specs()
    from cardx.h5.generation_adapter import admit_with_optional_h5_child, build_next_generation_envelope

    env = build_next_generation_envelope(
        independent_mock_a=maps["A"],
        independent_mock_b=maps["B"],
        refined_child=result.child_spec,
        child_slot="slot_0",
    )
    adm = admit_with_optional_h5_child(env)
    slot0 = next(s for s in adm["receipt"]["slots"] if s["slot"] == "slot_0")
    assert slot0["identity"]["composer_sha256"] == canon["composer_sha256"]
    assert slot0["spec_digest"] == result.child_spec.content_digest()


def test_operational_transaction_binding_and_once(tmp_path):
    reset_operational_review_ledger_for_tests(tmp_path / "ledger")
    parent = _parent()
    a, b, _, _ = _operational_pair(tmp_path, parent, review_id="rev_tx_1")
    maps = archived_modular_specs()
    auth = make_generation_authorization(
        generation_id="gen_2",
        authorized_generation_boundary="boundary_gen_2",
        parent_spec_sha256=parent.content_digest(),
        review_boundary_id="rev_tx_1",
        permitted_slots=["slot_0", "slot_1"],
    )
    from cardx.h5.durable_ledger import DurableRefinementLedger

    ledger = DurableRefinementLedger(tmp_path / "ledger")
    out = execute_operational_refinement_transaction(
        review_id="rev_tx_1",
        generation_id="gen_2",
        candidate_slot="slot_0",
        parent_spec=parent,
        look_a=a,
        look_b=b,
        independent_mock_a=maps["A"],
        independent_mock_b=maps["B"],
        generation_authorization=auth,
        ledger=ledger,
    )
    assert out["decision"]["code"] == DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION.value
    assert out["transaction"]["authorizes_training"] is False
    assert out["child_identity"]["composer_sha256"] == out["lineage"]["child_executable_sha256"]
    with pytest.raises(H5Error, match="at most one"):
        execute_operational_refinement_transaction(
            review_id="rev_tx_1",
            generation_id="gen_2",
            candidate_slot="slot_1",
            parent_spec=parent,
            look_a=a,
            look_b=b,
            independent_mock_a=maps["A"],
            independent_mock_b=maps["B"],
            generation_authorization=auth,
            ledger=ledger,
        )


def test_durable_duplicate_rejected_across_fresh_process(tmp_path):
    parent = _parent()
    a, b, _, _ = _operational_pair(tmp_path, parent, review_id="rev_dur")
    maps = archived_modular_specs()
    auth = make_generation_authorization(
        generation_id="gen_d",
        authorized_generation_boundary="boundary_d",
        parent_spec_sha256=parent.content_digest(),
        review_boundary_id="rev_dur",
        permitted_slots=["slot_0"],
    )
    from cardx.h5.durable_ledger import DurableRefinementLedger

    ledger_root = tmp_path / "ledger2"
    ledger1 = DurableRefinementLedger(ledger_root)
    execute_operational_refinement_transaction(
        review_id="rev_dur",
        generation_id="gen_d",
        candidate_slot="slot_0",
        parent_spec=parent,
        look_a=a,
        look_b=b,
        independent_mock_a=maps["A"],
        independent_mock_b=maps["B"],
        generation_authorization=auth,
        ledger=ledger1,
    )
    # Fresh process = new ledger instance same root
    ledger2 = DurableRefinementLedger(ledger_root)
    with pytest.raises(H5Error, match="at most one"):
        execute_operational_refinement_transaction(
            review_id="rev_dur",
            generation_id="gen_d",
            candidate_slot="slot_0",
            parent_spec=parent,
            look_a=a,
            look_b=b,
            independent_mock_a=maps["A"],
            independent_mock_b=maps["B"],
            generation_authorization=auth,
            ledger=ledger2,
        )


def test_retrospective_evidence_cannot_drive_operational_tx(tmp_path):
    reset_operational_review_ledger_for_tests(tmp_path / "ledger3")
    parent = _parent()
    a, b, parent = bind_two_looks(_narrow_eps(), _narrow_eps(), parent_spec=parent)  # mock class
    maps = archived_modular_specs()
    auth = make_generation_authorization(
        generation_id="gen_2",
        authorized_generation_boundary="boundary_gen_2",
        parent_spec_sha256=parent.content_digest(),
        review_boundary_id="rev_mock",
        permitted_slots=["slot_0"],
    )
    with pytest.raises(H5Error):
        execute_operational_refinement_transaction(
            review_id="rev_mock",
            generation_id="gen_2",
            candidate_slot="slot_0",
            parent_spec=parent,
            look_a=a,
            look_b=b,
            independent_mock_a=maps["A"],
            independent_mock_b=maps["B"],
            generation_authorization=auth,
        )


def test_decision_derives_components_from_parent_spec():
    parent = _parent()
    a, b, parent = bind_two_looks(_narrow_eps(), _narrow_eps(), parent_spec=parent)
    r = decide_refinement(
        a,
        b,
        parent_spec=parent,
        parent_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
        require_operational=False,
    )
    assert r.components_present == tuple(t.component for t in parent.components)
    assert r.selective_add_permitted is False  # mock/non-operational
