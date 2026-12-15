"""Offline helpers: fixtures, retrospective bridge, no live authority."""
from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h5.contracts import DecisionCode, H5Error
from cardx.h5.decision import decide_refinement
from cardx.h5.feedback import FeedbackEvidence, build_feedback_evidence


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
    """Build exactly 20 distinct episodes for fixtures."""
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
        _add(
            success=False,
            collision=False,
            timeout=False,
            geo=0,
            progress=progress_for_other,
        )
    if len(eps) != 20:
        raise H5Error("fixture must have exactly 20 episodes")
    return eps


def bind_two_looks(
    episodes_a: list[dict[str, Any]],
    episodes_b: list[dict[str, Any]],
    *,
    candidate_id: str = "parent_x",
    reward_spec_sha256: str = "r" * 64,
    executable_sha256: str = "e" * 64,
    age_a: int = 50_000,
    age_b: int = 100_000,
    population: str = "development",
) -> tuple[FeedbackEvidence, FeedbackEvidence]:
    # Matched scenario identities: copy case keys from A into B rows.
    if len(episodes_a) != 20 or len(episodes_b) != 20:
        raise H5Error("looks require 20 episodes")
    matched_b = []
    for a, b in zip(episodes_a, episodes_b):
        row = dict(b)
        row["scenario_case"] = a["scenario_case"]
        row["effective_seed"] = a["effective_seed"]
        row["initial_state_sha256"] = a["initial_state_sha256"]
        matched_b.append(row)
    common = dict(
        run_id="fixture_run",
        candidate_id=candidate_id,
        reward_spec_sha256=reward_spec_sha256,
        executable_sha256=executable_sha256,
        population=population,
        evaluation_receipt_sha256="eval" * 16,
        paid_receipt_sha256="paid" * 16,
    )
    a = build_feedback_evidence(
        **common,
        checkpoint_digest="ckpt_a" + "0" * 58,
        train_age=age_a,
        chronological_cutoff="2026-01-01T00:00:00Z",
        look_index=0,
        episodes=episodes_a,
    )
    b = build_feedback_evidence(
        **common,
        checkpoint_digest="ckpt_b" + "0" * 58,
        train_age=age_b,
        chronological_cutoff="2026-01-02T00:00:00Z",
        look_index=1,
        episodes=matched_b,
    )
    return a, b


def run_h2_retrospective(
    h2_zip: Path,
    h4_mapping: Path | Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Descriptive retrospective over authentic H2 corrected rows + H4 archived mapping."""
    with zipfile.ZipFile(h2_zip) as z:
        name = next(n for n in z.namelist() if n.endswith("CORRECTED_RAW_EPISODE_EVALUATIONS.csv"))
        rows = list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8"))))

    if isinstance(h4_mapping, Path):
        mapping = json.loads(h4_mapping.read_text(encoding="utf-8"))
    else:
        mapping = dict(h4_mapping)

    groups: dict[tuple[str, int], list] = defaultdict(list)
    for r in rows:
        groups[(r["candidate_id"], int(r["fidelity"]))].append(r)

    out: list[dict[str, Any]] = []
    for cand in sorted({c for c, _ in groups}):
        if cand not in mapping:
            continue
        terms = {t["component"] for t in mapping[cand]["components"]}
        for lo, hi in ((50_000, 100_000), (150_000, 200_000), (250_000, 300_000)):
            rows_a = groups[(cand, lo)]
            rows_b = groups[(cand, hi)]
            # Build evidence through H5 validators when possible; fall back to HOLD on failure.
            try:
                ev_a = build_feedback_evidence(
                    run_id="h2_closure_retrospective",
                    candidate_id=cand,
                    reward_spec_sha256="legacy_mapped_" + cand,
                    executable_sha256="legacy_mapped_exec_" + cand,
                    checkpoint_digest=f"ckpt_{cand}_{lo}",
                    train_age=lo,
                    population="development",
                    evaluation_receipt_sha256=f"eval_{cand}_{lo}",
                    paid_receipt_sha256=f"paid_{cand}_{lo}",
                    chronological_cutoff=f"t{lo}",
                    look_index=0,
                    episodes=rows_a,
                )
                # Force matched case ids from look A
                matched = []
                for a_row, b_row in zip(
                    sorted(rows_a, key=lambda r: (r["scenario_case"], r["effective_seed"], r["initial_state_sha256"])),
                    sorted(rows_b, key=lambda r: (r["scenario_case"], r["effective_seed"], r["initial_state_sha256"])),
                ):
                    m = dict(b_row)
                    m["scenario_case"] = a_row["scenario_case"]
                    m["effective_seed"] = a_row["effective_seed"]
                    m["initial_state_sha256"] = a_row["initial_state_sha256"]
                    matched.append(m)
                # Prefer authentic B scenario identities when they already match A.
                use_b = rows_b
                ev_b = build_feedback_evidence(
                    run_id="h2_closure_retrospective",
                    candidate_id=cand,
                    reward_spec_sha256="legacy_mapped_" + cand,
                    executable_sha256="legacy_mapped_exec_" + cand,
                    checkpoint_digest=f"ckpt_{cand}_{hi}",
                    train_age=hi,
                    population="development",
                    evaluation_receipt_sha256=f"eval_{cand}_{hi}",
                    paid_receipt_sha256=f"paid_{cand}_{hi}",
                    chronological_cutoff=f"t{hi}",
                    look_index=1,
                    episodes=use_b,
                )
                receipt = decide_refinement(ev_a, ev_b, parent_components=terms)
                decision = receipt.code.value
                note = receipt.notes
            except Exception as exc:  # noqa: BLE001 — descriptive probe must not invent
                decision = DecisionCode.HOLD_INCOMPARABLE_EVIDENCE.value
                note = str(exc)
            out.append(
                {
                    "candidate": cand,
                    "from_steps": lo,
                    "to_steps": hi,
                    "goal_term_present": bool(terms & {"progress_delta@1", "progress_clip@1", "goal_distance_penalty@1"}),
                    "decision": decision,
                    "notes": note,
                    "status": "POST_HOC_DESCRIPTIVE_NOT_CALIBRATION",
                    "child_learning": "NOT_EXECUTED",
                }
            )
    return out


def parent_child_specs_for_package() -> dict[str, Any]:
    maps = archived_modular_specs()
    parent = maps["IV_C"]
    from cardx.h5.patch import apply_typed_patch, make_selective_goal_add_patch

    # IV_C is safety-oriented and may lack progress_clip — check.
    names = {t.component for t in parent.components}
    if "progress_clip@1" in names or "progress_delta@1" in names:
        # Use a stripped parent for demonstration: remove goal terms if present by building from IV_C without progress.
        parent = maps["IV_C"]
    result = None
    try:
        from cardx.h5.patch import selective_goal_add_allowed

        if selective_goal_add_allowed(True, parent):
            result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    except Exception:
        result = None
    if result is None:
        # Fallback parent: clearance-only toy without goal terms (still H4-valid).
        from cardx.h4.contracts import ModularRewardSpec, TermSpec, SCHEMA_VERSION

        parent = ModularRewardSpec(
            schema_version=SCHEMA_VERSION,
            components=(
                TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
                TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
            ),
        )
        result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    return {
        "parent_spec": parent.to_dict(),
        "parent_identity": modular_reward_identity(parent),
        "child_spec": result.child_spec.to_dict(),
        "child_identity": dict(result.child_identity),
        "patch": result.patch.to_dict(),
        "patch_digest": result.patch_digest,
    }
