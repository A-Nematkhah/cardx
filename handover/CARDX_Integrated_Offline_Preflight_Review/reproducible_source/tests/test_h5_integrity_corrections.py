"""H5 integrity corrections — evidence defects, transaction binding, identity."""
from __future__ import annotations

import pytest

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h5.contracts import DecisionCode, H5Error
from cardx.h5.decision import decide_refinement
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


def test_defect_different_run_id_rejected():
    parent = _parent()
    a, b, _ = bind_two_looks(_narrow_eps(), _narrow_eps(), parent_spec=parent, evidence_class=EVIDENCE_OPERATIONAL)
    bad = build_feedback_evidence(
        run_id="OTHER_RUN",
        candidate_id=a.candidate_id,
        reward_spec_sha256=a.reward_spec_sha256,
        executable_sha256=a.executable_sha256,
        checkpoint_digest=b.checkpoint_digest,
        train_age=b.train_age,
        population="development",
        evaluation_receipt_sha256=b.evaluation_receipt_sha256,
        paid_receipt_sha256=b.paid_receipt_sha256,
        chronological_cutoff=b.chronological_cutoff,
        look_index=1,
        episodes=list(b.episodes),
        review_boundary_id=a.review_boundary_id,
        evidence_class=EVIDENCE_OPERATIONAL,
        expected_reward_spec_sha256=a.reward_spec_sha256,
        expected_checkpoint_digest=b.checkpoint_digest,
        expected_executable_sha256=a.executable_sha256,
    )
    with pytest.raises(H5Error, match="run_id"):
        paired_looks_compatible(a, bad, require_operational=True)


def test_defect_reused_receipts_rejected():
    parent = _parent()
    a, b, _ = bind_two_looks(_narrow_eps(), _narrow_eps(), parent_spec=parent, evidence_class=EVIDENCE_OPERATIONAL)
    # Force same eval receipt
    object.__setattr__(b, "evaluation_receipt_sha256", a.evaluation_receipt_sha256)
    with pytest.raises(H5Error, match="evaluation receipts"):
        paired_looks_compatible(a, b, require_operational=True)


def test_defect_invalid_timestamp_rejected():
    parent = _parent()
    eps = _narrow_eps()
    with pytest.raises(H5Error, match="ISO-8601"):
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
            episodes=eps,
            review_boundary_id="rb",
            evidence_class=EVIDENCE_OPERATIONAL,
            expected_reward_spec_sha256=parent.content_digest(),
            expected_checkpoint_digest="a" * 64,
            expected_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
        )


def test_defect_repeated_look_index_rejected():
    parent = _parent()
    a, b, _ = bind_two_looks(_narrow_eps(), _narrow_eps(), parent_spec=parent, evidence_class=EVIDENCE_OPERATIONAL)
    object.__setattr__(b, "look_index", 0)
    with pytest.raises(H5Error, match="look_index"):
        paired_looks_compatible(a, b, require_operational=True)


def test_defect_training_diagnostic_cannot_be_operational():
    parent = _parent()
    with pytest.raises(H5Error, match="development"):
        bind_two_looks(
            _narrow_eps(),
            _narrow_eps(),
            parent_spec=parent,
            population="training_diagnostic",
            evidence_class=EVIDENCE_OPERATIONAL,
        )


def test_defect_fractional_geo_rejected():
    row = _narrow_eps()[0]
    row["geometric_overlap_steps"] = 0.9
    with pytest.raises(H5Error, match="integer"):
        validate_episode_row(row)


def test_modified_evidence_digest_rejected():
    parent = _parent()
    a, b, _ = bind_two_looks(_narrow_eps(), _narrow_eps(), parent_spec=parent, evidence_class=EVIDENCE_OPERATIONAL)
    object.__setattr__(a, "evidence_digest", "0" * 64)
    with pytest.raises(H5Error, match="evidence_digest"):
        paired_looks_compatible(a, b, require_operational=True)


def test_non_hex_receipt_rejected_operational():
    parent = _parent()
    with pytest.raises(H5Error, match="64-char hex"):
        build_feedback_evidence(
            run_id="r",
            candidate_id="c",
            reward_spec_sha256=parent.content_digest(),
            executable_sha256=modular_reward_identity(parent)["composer_sha256"],
            checkpoint_digest="a" * 64,
            train_age=1,
            population="development",
            evaluation_receipt_sha256="not_hex",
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


def test_operational_transaction_binding_and_once():
    reset_operational_review_ledger_for_tests()
    parent = _parent()
    a, b, parent = bind_two_looks(
        _narrow_eps(),
        _narrow_eps(),
        parent_spec=parent,
        evidence_class=EVIDENCE_OPERATIONAL,
        review_boundary_id="rev_tx_1",
    )
    maps = archived_modular_specs()
    out = execute_operational_refinement_transaction(
        review_id="rev_tx_1",
        generation_id="gen_2",
        candidate_slot="slot_0",
        authorized_generation_boundary="boundary_gen_2",
        parent_spec=parent,
        look_a=a,
        look_b=b,
        independent_mock_a=maps["A"],
        independent_mock_b=maps["B"],
    )
    assert out["decision"]["code"] == DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION.value
    assert out["transaction"]["authorizes_training"] is False
    assert out["child_identity"]["composer_sha256"] == out["lineage"]["child_executable_sha256"]
    with pytest.raises(H5Error, match="at most one"):
        execute_operational_refinement_transaction(
            review_id="rev_tx_1",
            generation_id="gen_2",
            candidate_slot="slot_1",
            authorized_generation_boundary="boundary_gen_2",
            parent_spec=parent,
            look_a=a,
            look_b=b,
            independent_mock_a=maps["A"],
            independent_mock_b=maps["B"],
        )


def test_retrospective_evidence_cannot_drive_operational_tx():
    reset_operational_review_ledger_for_tests()
    parent = _parent()
    a, b, parent = bind_two_looks(_narrow_eps(), _narrow_eps(), parent_spec=parent)  # mock class
    maps = archived_modular_specs()
    with pytest.raises(H5Error):
        execute_operational_refinement_transaction(
            review_id="rev_mock",
            generation_id="gen_2",
            candidate_slot="slot_0",
            authorized_generation_boundary="boundary_gen_2",
            parent_spec=parent,
            look_a=a,
            look_b=b,
            independent_mock_a=maps["A"],
            independent_mock_b=maps["B"],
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
