"""H5-v0.1 offline selective refinement — focused regression suite (no sim/train)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h4.generation import admit_three_slot_generation
from cardx.h5.contracts import DecisionCode, H5Error
from cardx.h5.decision import decide_refinement
from cardx.h5.feedback import build_feedback_evidence, build_look_summary
from cardx.h5.generation_adapter import (
    admit_with_optional_h5_child,
    build_next_generation_envelope,
    build_ordinary_three_slot,
)
from cardx.h5.lineage import publish_lineage_atomic, seal_lineage, verify_lineage_sealed
from cardx.h5.offline import bind_two_looks, make_look_episodes, reject_live_authority
from cardx.h5.patch import (
    PatchOp,
    apply_typed_patch,
    make_selective_goal_add_patch,
    selective_goal_add_allowed,
)

ROOT = Path(__file__).resolve().parents[1]


def _parent_no_goal() -> ModularRewardSpec:
    return ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=(
            TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
            TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
        ),
    )


def test_reject_live_authority():
    with pytest.raises(H5Error, match="H5_OFFLINE_ONLY"):
        reject_live_authority()


def test_good_eligibility_no_edit():
    a, b = bind_two_looks(
        make_look_episodes(n_clean=8, n_unsafe=1, n_safe_timeout_neg=5, n_safe_timeout_pos=6),
        make_look_episodes(n_clean=10, n_unsafe=1, n_safe_timeout_neg=4, n_safe_timeout_pos=5),
    )
    r = decide_refinement(a, b, parent_components={"clearance_normalized@1"})
    assert r.code == DecisionCode.NO_EDIT_EMPIRICALLY_ELIGIBLE
    assert r.is_authorization is False


def test_improving_zero_success_continue_or_defer():
    # clean stays 0 but median progress improves by >= 0.1
    eps_a = make_look_episodes(n_clean=0, n_unsafe=1, n_safe_timeout_neg=10, n_safe_timeout_pos=0, progress_for_other=-4.0)
    # force all progress low
    for e in eps_a:
        if not e["unsafe_episode"]:
            e["normalized_goal_progress"] = -4.0
    eps_b = make_look_episodes(n_clean=0, n_unsafe=1, n_safe_timeout_neg=10, n_safe_timeout_pos=0, progress_for_other=-2.5)
    for e in eps_b:
        if not e["unsafe_episode"]:
            e["normalized_goal_progress"] = -2.5
    a, b = bind_two_looks(eps_a, eps_b)
    r = decide_refinement(a, b, parent_components=set())
    assert r.code == DecisionCode.CONTINUE_OR_DEFER_IMPROVING


def test_severe_unsafe_hold():
    a, b = bind_two_looks(
        make_look_episodes(n_clean=0, n_unsafe=5, n_safe_timeout_neg=10, n_safe_timeout_pos=5),
        make_look_episodes(n_clean=0, n_unsafe=16, n_safe_timeout_neg=4, n_safe_timeout_pos=0),
    )
    r = decide_refinement(a, b, parent_components=set())
    assert r.code == DecisionCode.HOLD_SEVERE_UNSAFE


def test_missing_data_hold():
    a, b = bind_two_looks(
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=10, n_safe_timeout_pos=8),
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=10, n_safe_timeout_pos=8),
    )
    # inject missing_fields flag
    object.__setattr__(a, "missing_fields", ("normalized_goal_progress",))
    r = decide_refinement(a, b, parent_components=set())
    assert r.code == DecisionCode.HOLD_MISSING_OR_STALE


def test_changed_checkpoint_required_across_ages():
    eps = make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=10, n_safe_timeout_pos=8)
    a = build_feedback_evidence(
        run_id="r",
        candidate_id="c",
        reward_spec_sha256="r" * 64,
        executable_sha256="e" * 64,
        checkpoint_digest="same_digest",
        train_age=50_000,
        population="development",
        evaluation_receipt_sha256="eval" * 16,
        paid_receipt_sha256="paid" * 16,
        chronological_cutoff="t0",
        look_index=0,
        episodes=eps,
    )
    b = build_feedback_evidence(
        run_id="r",
        candidate_id="c",
        reward_spec_sha256="r" * 64,
        executable_sha256="e" * 64,
        checkpoint_digest="same_digest",
        train_age=100_000,
        population="development",
        evaluation_receipt_sha256="eval" * 16,
        paid_receipt_sha256="paid" * 16,
        chronological_cutoff="t1",
        look_index=1,
        episodes=eps,
    )
    r = decide_refinement(a, b, parent_components=set())
    assert r.code == DecisionCode.HOLD_INCOMPARABLE_EVIDENCE


def test_duplicate_scenario_rejected():
    eps = make_look_episodes(n_clean=2, n_unsafe=0, n_safe_timeout_neg=10, n_safe_timeout_pos=8)
    eps[1]["scenario_case"] = eps[0]["scenario_case"]
    eps[1]["effective_seed"] = eps[0]["effective_seed"]
    eps[1]["initial_state_sha256"] = eps[0]["initial_state_sha256"]
    with pytest.raises(H5Error, match="duplicate scenario"):
        build_feedback_evidence(
            run_id="r",
            candidate_id="c",
            reward_spec_sha256="r" * 64,
            executable_sha256="e" * 64,
            checkpoint_digest="c0",
            train_age=1,
            population="development",
            evaluation_receipt_sha256="eval" * 16,
            paid_receipt_sha256="paid" * 16,
            chronological_cutoff="t0",
            look_index=0,
            episodes=eps,
        )


def test_mismatched_population_hold():
    eps = make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=10, n_safe_timeout_pos=8)
    a, b = bind_two_looks(eps, eps)
    object.__setattr__(b, "population", "training_diagnostic")
    r = decide_refinement(a, b, parent_components=set())
    assert r.code == DecisionCode.HOLD_INCOMPARABLE_EVIDENCE


def test_false_progress_units_nonfinite_rejected():
    eps = make_look_episodes(n_clean=1, n_unsafe=0, n_safe_timeout_neg=10, n_safe_timeout_pos=9)
    eps[0]["normalized_goal_progress"] = float("nan")
    with pytest.raises(H5Error):
        build_feedback_evidence(
            run_id="r",
            candidate_id="c",
            reward_spec_sha256="r" * 64,
            executable_sha256="e" * 64,
            checkpoint_digest="c0",
            train_age=1,
            population="development",
            evaluation_receipt_sha256="eval" * 16,
            paid_receipt_sha256="paid" * 16,
            chronological_cutoff="t0",
            look_index=0,
            episodes=eps,
        )


def test_no_goal_but_improving_defers_to_continue():
    eps_a = make_look_episodes(n_clean=0, n_unsafe=0, n_safe_timeout_neg=12, n_safe_timeout_pos=0)
    eps_b = make_look_episodes(n_clean=3, n_unsafe=0, n_safe_timeout_neg=10, n_safe_timeout_pos=0)
    a, b = bind_two_looks(eps_a, eps_b)
    r = decide_refinement(a, b, parent_components={"clearance_normalized@1"})
    assert r.code == DecisionCode.CONTINUE_OR_DEFER_IMPROVING


def test_persistent_no_progress_allows_goal_add():
    eps_a = make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0)
    eps_b = make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0)
    # keep median progress flat (no +0.1)
    a, b = bind_two_looks(eps_a, eps_b)
    r = decide_refinement(a, b, parent_components={"clearance_normalized@1", "stall@1"})
    assert r.code == DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION
    assert r.selective_add_permitted is True


def test_two_identical_paid_prefixes_same_decision_before_future():
    eps_a = make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0)
    eps_b1 = make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0)
    eps_b2 = make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0)
    a1, b1 = bind_two_looks(eps_a, eps_b1, age_a=50_000, age_b=100_000)
    a2, b2 = bind_two_looks(eps_a, eps_b2, age_a=50_000, age_b=100_000)
    r1 = decide_refinement(a1, b1, parent_components={"stall@1"})
    r2 = decide_refinement(a2, b2, parent_components={"stall@1"})
    assert r1.code == r2.code


def test_noop_and_invalid_child_rejected():
    parent = _parent_no_goal()
    with pytest.raises(H5Error, match="no-op"):
        apply_typed_patch(
            parent,
            PatchOp("CHANGE_WEIGHT", "stall@1", weight=0.05),
        )
    with pytest.raises(H5Error):
        apply_typed_patch(
            parent,
            PatchOp("ADD", "legacy_absolute_alignment@1", params={}, weight=0.1),
            allow_selective_only=True,
        )


def test_parent_immutable_and_selective_child():
    parent = _parent_no_goal()
    before = parent.content_digest()
    assert selective_goal_add_allowed(True, parent)
    result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    assert parent.content_digest() == before
    assert result.child_spec.content_digest() != before
    assert "progress_clip@1" in {t.component for t in result.child_spec.components}
    # order: unchanged terms first, then ADD
    assert result.child_spec.components[0].component == "clearance_normalized@1"
    assert result.child_spec.components[1].component == "stall@1"
    assert result.child_spec.components[2].component == "progress_clip@1"


def test_lineage_seal_tamper_and_idempotent(tmp_path: Path):
    parent = _parent_no_goal()
    result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    receipt = seal_lineage(
        review_id="review_1",
        patch_result=result,
        evidence_digest="ev" * 32,
    )
    publish_lineage_atomic(receipt, tmp_path / "lin")
    publish_lineage_atomic(receipt, tmp_path / "lin")  # idempotent
    verify_lineage_sealed(tmp_path / "lin", expected_digest=receipt.lineage_digest)
    # tamper
    path = tmp_path / "lin" / "LINEAGE.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["status"] = "TAMPERED"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(H5Error, match="tampered"):
        verify_lineage_sealed(tmp_path / "lin")


def test_three_slot_with_child_and_slot_cap():
    maps = archived_modular_specs()
    parent = _parent_no_goal()
    child = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True).child_spec
    env = build_next_generation_envelope(
        independent_mock_a=maps["A"],
        independent_mock_b=maps["B"],
        refined_child=child,
        child_slot="slot_1",
    )
    out = admit_with_optional_h5_child(env)
    assert out["complete"] is True
    assert out["provider_calls"] == 0
    assert out["h5_authorizes_training"] is False
    with pytest.raises(H5Error, match="already admitted"):
        admit_with_optional_h5_child(env, already_admitted_generation=True)
    # fourth slot
    bad = dict(env)
    bad["slot_3"] = maps["C"].to_dict()
    with pytest.raises(Exception):
        admit_three_slot_generation(bad)


def test_stale_evidence_rejects_patch():
    parent = _parent_no_goal()
    with pytest.raises(H5Error, match="stale"):
        apply_typed_patch(
            parent,
            make_selective_goal_add_patch(),
            expected_evidence_digest="expected",
            bound_evidence_digest="other",
            allow_selective_only=True,
        )


def test_fresh_process_identity_deterministic():
    parent = _parent_no_goal()
    r1 = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    r2 = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    assert r1.child_spec.content_digest() == r2.child_spec.content_digest()
    assert r1.child_identity["composer_sha256"] == r2.child_identity["composer_sha256"]
    rid = r1.child_identity["reward_id"]
    assert modular_reward_identity(r1.child_spec, reward_id=rid)["composer_sha256"] == r1.child_identity["composer_sha256"]


def test_integrity_hold_priority():
    a, b = bind_two_looks(
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
    )
    r = decide_refinement(a, b, parent_components=set(), integrity_hold=True)
    assert r.code == DecisionCode.HOLD_INTEGRITY
