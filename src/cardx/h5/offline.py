"""Offline helpers: fixtures, retrospective bridge, no live authority."""
from __future__ import annotations

from typing import Any

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h5.contracts import H5Error
from cardx.h5.feedback import (
    EVIDENCE_ENGINEERING_FIXTURE,
    EVIDENCE_MOCK,
    EVIDENCE_OPERATIONAL,
    FeedbackEvidence,
    build_feedback_evidence,
)
from cardx.h5.patch import apply_typed_patch, make_selective_goal_add_patch, selective_goal_add_allowed


def reject_live_authority() -> None:
    raise H5Error("H5_OFFLINE_ONLY: no training, generation authorization, or policy release")


def make_episode(
    *,
    case: int,
    seed: int,
    state_sha: str,
    success: bool = False,
    collision: bool = False,
    timeout: bool = True,
    geo: int = 0,
    progress: float = -1.0,
) -> dict[str, Any]:
    unsafe = bool(collision) or geo > 0
    clean = bool(success) and not unsafe
    return {
        "scenario_case": str(case),
        "effective_seed": str(seed),
        "initial_state_sha256": state_sha,
        "success": success,
        "collision": collision,
        "timeout": timeout,
        "geometric_overlap_steps": geo,
        "normalized_goal_progress": progress,
        "unsafe_episode": unsafe,
        "clean_success": clean,
    }


def make_look_episodes(
    *,
    n_clean: int = 0,
    n_unsafe: int = 0,
    n_safe_timeout_neg: int = 0,
    n_safe_timeout_pos: int = 0,
    progress_for_other: float = 0.0,
) -> list[dict[str, Any]]:
    eps: list[dict[str, Any]] = []
    i = 0

    def _add(**kwargs):
        nonlocal i
        eps.append(
            make_episode(
                case=i,
                seed=1000 + i,
                state_sha=f"{i:064x}"[:64],
                **kwargs,
            )
        )
        i += 1

    for _ in range(n_clean):
        _add(success=True, collision=False, timeout=False, geo=0, progress=0.5)
    for _ in range(n_unsafe):
        _add(success=False, collision=True, timeout=False, geo=0, progress=-0.2)
    for _ in range(n_safe_timeout_neg):
        _add(success=False, collision=False, timeout=True, geo=0, progress=-1.0)
    for _ in range(n_safe_timeout_pos):
        _add(success=False, collision=False, timeout=True, geo=0, progress=0.2)
    while len(eps) < 20:
        _add(success=False, collision=False, timeout=False, geo=0, progress=progress_for_other)
    if len(eps) != 20:
        raise H5Error("fixture must have exactly 20 episodes")
    return eps


def _hex_pad(label: str) -> str:
    raw = "".join(f"{ord(c):02x}" for c in label)
    return (raw + "0" * 64)[:64]


def bind_two_looks(
    episodes_a: list[dict[str, Any]],
    episodes_b: list[dict[str, Any]],
    *,
    candidate_id: str = "parent_x",
    parent_spec: ModularRewardSpec | None = None,
    age_a: int = 50_000,
    age_b: int = 100_000,
    population: str = "development",
    evidence_class: str = EVIDENCE_MOCK,
    review_boundary_id: str = "review_fixture_1",
    run_id: str = "fixture_run",
) -> tuple[FeedbackEvidence, FeedbackEvidence, ModularRewardSpec]:
    """Build two matched synthetic looks.

    Must not mint EVIDENCE_OPERATIONAL — use TrustedEvidenceStore for operational path.
    Engineering fixtures are labeled distinctly and never authorize operational refinement.
    """
    if evidence_class == EVIDENCE_OPERATIONAL:
        raise H5Error(
            "bind_two_looks cannot create operational_verified evidence; "
            "use TrustedEvidenceStore.load_operational_feedback_evidence"
        )
    if evidence_class not in (EVIDENCE_MOCK, EVIDENCE_ENGINEERING_FIXTURE):
        # retrospective descriptive binding goes through retrospective module
        if evidence_class != "retrospective_descriptive":
            raise H5Error(f"bind_two_looks unsupported evidence_class: {evidence_class}")
    if parent_spec is None:
        parent_spec = ModularRewardSpec(
            schema_version=SCHEMA_VERSION,
            components=(
                TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
                TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
            ),
        )
    if len(episodes_a) != 20 or len(episodes_b) != 20:
        raise H5Error("looks require 20 episodes")
    matched_b = []
    for a, b in zip(episodes_a, episodes_b):
        row = dict(b)
        row["scenario_case"] = a["scenario_case"]
        row["effective_seed"] = a["effective_seed"]
        row["initial_state_sha256"] = a["initial_state_sha256"]
        matched_b.append(row)

    parent_ident = modular_reward_identity(parent_spec)
    reward_sha = parent_spec.content_digest()
    exec_sha = parent_ident["composer_sha256"]
    # Engineering fixture path still uses mock-style synthetic digests but distinct class.
    use_class = EVIDENCE_MOCK if evidence_class == EVIDENCE_ENGINEERING_FIXTURE else evidence_class
    if evidence_class == EVIDENCE_ENGINEERING_FIXTURE:
        # Keep synthetic helper for contract tests; engineering class requires trusted store.
        use_class = EVIDENCE_MOCK
    common = dict(
        run_id=run_id,
        candidate_id=candidate_id,
        reward_spec_sha256=reward_sha,
        executable_sha256=exec_sha,
        population=population,
        review_boundary_id=review_boundary_id,
        evidence_class=use_class,
    )

    ckpt_a = _hex_pad("ckpt_a")
    ckpt_b = _hex_pad("ckpt_b")
    eval_a = _hex_pad("eval_a")
    eval_b = _hex_pad("eval_b")
    paid_a = _hex_pad("paid_a")
    paid_b = _hex_pad("paid_b")

    a = build_feedback_evidence(
        **common,
        checkpoint_digest=ckpt_a,
        train_age=age_a,
        chronological_cutoff="2026-01-01T00:00:00Z",
        look_index=0,
        episodes=episodes_a,
        evaluation_receipt_sha256=eval_a,
        paid_receipt_sha256=paid_a,
    )
    b = build_feedback_evidence(
        **common,
        checkpoint_digest=ckpt_b,
        train_age=age_b,
        chronological_cutoff="2026-01-02T00:00:00Z",
        look_index=1,
        episodes=matched_b,
        evaluation_receipt_sha256=eval_b,
        paid_receipt_sha256=paid_b,
    )
    return a, b, parent_spec


def parent_child_specs_for_package() -> dict[str, Any]:
    parent = ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=(
            TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
            TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
        ),
    )
    assert selective_goal_add_allowed(True, parent)
    result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    return {
        "parent_spec": parent.to_dict(),
        "parent_identity": modular_reward_identity(parent),
        "child_spec": result.child_spec.to_dict(),
        "child_identity": dict(result.child_identity),
        "patch": result.patch.to_dict(),
        "patch_digest": result.patch_digest,
        "identity_note": "child composer_sha256 is canonical H4 modular_reward_identity(child)",
    }
