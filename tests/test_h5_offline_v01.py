"""H5-v0.1 offline suite after integrity corrections (no sim/train)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h4.generation import admit_three_slot_generation
from cardx.h5.contracts import DecisionCode, H5Error
from cardx.h5.decision import decide_refinement
from cardx.h5.generation_adapter import (
    admit_with_optional_h5_child,
    build_next_generation_envelope,
)
from cardx.h5.lineage import publish_lineage_atomic, seal_lineage, verify_lineage_sealed
from cardx.h5.offline import bind_two_looks, make_look_episodes, reject_live_authority
from cardx.h5.patch import PatchOp, apply_typed_patch, make_selective_goal_add_patch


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
    a, b, parent = bind_two_looks(
        make_look_episodes(n_clean=8, n_unsafe=1, n_safe_timeout_neg=5, n_safe_timeout_pos=6),
        make_look_episodes(n_clean=10, n_unsafe=1, n_safe_timeout_neg=4, n_safe_timeout_pos=5),
        parent_spec=_parent_no_goal(),
    )
    r = decide_refinement(
        a, b, parent_spec=parent, parent_executable_sha256=modular_reward_identity(parent)["composer_sha256"]
    )
    assert r.code == DecisionCode.NO_EDIT_EMPIRICALLY_ELIGIBLE


def test_persistent_no_progress_allows_goal_add_descriptive():
    a, b, parent = bind_two_looks(
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
        parent_spec=_parent_no_goal(),
    )
    r = decide_refinement(
        a, b, parent_spec=parent, parent_executable_sha256=modular_reward_identity(parent)["composer_sha256"]
    )
    assert r.code == DecisionCode.ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION
    # Non-operational mock evidence cannot permit operational selective
    assert r.selective_add_permitted is False


def test_parent_immutable_and_selective_child():
    parent = _parent_no_goal()
    before = parent.content_digest()
    result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    assert parent.content_digest() == before
    assert dict(result.child_identity) == modular_reward_identity(result.child_spec)


def test_noop_rejected():
    parent = _parent_no_goal()
    with pytest.raises(H5Error, match="no-op"):
        apply_typed_patch(parent, PatchOp("CHANGE_WEIGHT", "stall@1", weight=0.05))


def test_lineage_and_three_slot(tmp_path: Path):
    parent = _parent_no_goal()
    result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    receipt = seal_lineage(review_id="r1", patch_result=result, evidence_digest="e" * 64)
    publish_lineage_atomic(receipt, tmp_path / "lin")
    verify_lineage_sealed(tmp_path / "lin", expected_digest=receipt.lineage_digest)
    marker = tmp_path / "lin" / "LINEAGE.json.complete"
    marker.unlink()
    publish_lineage_atomic(receipt, tmp_path / "lin")
    marker.write_text("changed", encoding="utf-8")
    with pytest.raises(H5Error, match="tampered lineage"):
        publish_lineage_atomic(receipt, tmp_path / "lin")
    maps = archived_modular_specs()
    env = build_next_generation_envelope(
        independent_mock_a=maps["A"],
        independent_mock_b=maps["B"],
        refined_child=result.child_spec,
        child_slot="slot_0",
    )
    out = admit_with_optional_h5_child(env)
    assert out["complete"] is True
    slot0 = next(s for s in out["receipt"]["slots"] if s["slot"] == "slot_0")
    assert slot0["identity"]["composer_sha256"] == result.child_identity["composer_sha256"]


def test_integrity_hold_priority():
    a, b, parent = bind_two_looks(
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
        make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
        parent_spec=_parent_no_goal(),
    )
    r = decide_refinement(
        a,
        b,
        parent_spec=parent,
        parent_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
        integrity_hold=True,
    )
    assert r.code == DecisionCode.HOLD_INTEGRITY
