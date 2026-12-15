"""Authentic H2 retrospective using H5 decision rule (post hoc descriptive only)."""
from __future__ import annotations

import collections
import csv
import io
import json
import math
import statistics
import zipfile
from pathlib import Path
from typing import Any, Mapping

from cardx.h5.contracts import GOAL_COMPONENTS
from cardx.h5.decision import decide_refinement
from cardx.h5.feedback import build_feedback_evidence

GOAL_TERMS = set(GOAL_COMPONENTS)


def _summary(rows: list[dict[str, str]]) -> dict[str, Any]:
    n = len(rows)
    if n != 20:
        raise ValueError("expected 20 paid episodes")
    cases = {(r["scenario_case"], r["effective_seed"], r["initial_state_sha256"]) for r in rows}
    if len(cases) != n:
        raise ValueError("duplicate scenario identity")
    for r in rows:
        for k in ("success", "clean_success", "unsafe_episode", "collision", "timeout"):
            if r[k] not in ("True", "False"):
                raise ValueError("missing/invalid canonical boolean")
        unsafe = r["collision"] == "True" or int(r["geometric_overlap_steps"]) > 0
        if unsafe != (r["unsafe_episode"] == "True") or (
            ((r["success"] == "True") and not unsafe) != (r["clean_success"] == "True")
        ):
            raise ValueError("inconsistent safety semantics")
    progress = [float(r["normalized_goal_progress"]) for r in rows]
    if not all(math.isfinite(x) for x in progress):
        raise ValueError("missing progress")
    safe_timeout = [
        r
        for r in rows
        if r["timeout"] == "True"
        and r["unsafe_episode"] == "False"
        and r["clean_success"] == "False"
    ]
    return dict(
        n=n,
        clean=sum(r["clean_success"] == "True" for r in rows),
        unsafe=sum(r["unsafe_episode"] == "True" for r in rows),
        safe_timeout=len(safe_timeout),
        negative_safe_timeout=sum(float(r["normalized_goal_progress"]) < 0 for r in safe_timeout),
        median_progress=statistics.median(progress),
        mean_progress=statistics.mean(progress),
        cases=cases,
        rows=rows,
    )


def run_retrospective(h2_zip: Path, h4_mapping: Path | Mapping[str, Any]) -> list[dict[str, Any]]:
    with zipfile.ZipFile(h2_zip) as z:
        name = next(n for n in z.namelist() if n.endswith("CORRECTED_RAW_EPISODE_EVALUATIONS.csv"))
        rows = list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8"))))
    if isinstance(h4_mapping, Path):
        mapping = json.loads(h4_mapping.read_text(encoding="utf-8"))
    else:
        mapping = dict(h4_mapping)

    groups: dict[tuple[str, int], list] = collections.defaultdict(list)
    for r in rows:
        groups[(r["candidate_id"], int(r["fidelity"]))].append(r)

    result: list[dict[str, Any]] = []
    for cand in sorted({c for c, _ in groups}):
        if cand not in mapping:
            continue
        terms = {t["component"] for t in mapping[cand]["components"]}
        for lo, hi in ((50_000, 100_000), (150_000, 200_000), (250_000, 300_000)):
            a = _summary(groups[(cand, lo)])
            b = _summary(groups[(cand, hi)])
            try:
                ev_a = build_feedback_evidence(
                    run_id="h2_closure_retrospective",
                    candidate_id=cand,
                    reward_spec_sha256=f"legacy_mapped_{cand}",
                    executable_sha256=f"legacy_exec_{cand}",
                    checkpoint_digest=f"ckpt_{cand}_{lo}",
                    train_age=lo,
                    population="development",
                    evaluation_receipt_sha256=f"eval_{cand}_{lo}",
                    paid_receipt_sha256=f"paid_{cand}_{lo}",
                    chronological_cutoff=f"2026-01-01T{lo:08d}Z",
                    look_index=0,
                    episodes=a["rows"],
                )
                ev_b = build_feedback_evidence(
                    run_id="h2_closure_retrospective",
                    candidate_id=cand,
                    reward_spec_sha256=f"legacy_mapped_{cand}",
                    executable_sha256=f"legacy_exec_{cand}",
                    checkpoint_digest=f"ckpt_{cand}_{hi}",
                    train_age=hi,
                    population="development",
                    evaluation_receipt_sha256=f"eval_{cand}_{hi}",
                    paid_receipt_sha256=f"paid_{cand}_{hi}",
                    chronological_cutoff=f"2026-01-01T{hi:08d}Z",
                    look_index=1,
                    episodes=b["rows"],
                )
                receipt = decide_refinement(ev_a, ev_b, parent_components=terms)
                decision = receipt.code.value
            except Exception as exc:  # noqa: BLE001
                decision = f"HOLD_INCOMPARABLE_EVIDENCE:{exc}"
            result.append(
                dict(
                    candidate=cand,
                    from_steps=lo,
                    to_steps=hi,
                    case_match=a["cases"] == b["cases"],
                    goal_term_present=bool(terms & GOAL_TERMS),
                    clean_before=a["clean"],
                    clean_after=b["clean"],
                    unsafe_before=a["unsafe"],
                    unsafe_after=b["unsafe"],
                    safe_timeout_before=a["safe_timeout"],
                    safe_timeout_after=b["safe_timeout"],
                    negative_safe_timeout_before=a["negative_safe_timeout"],
                    negative_safe_timeout_after=b["negative_safe_timeout"],
                    median_progress_before=a["median_progress"],
                    median_progress_after=b["median_progress"],
                    decision=decision,
                    status="POST_HOC_DESCRIPTIVE_NOT_CALIBRATION",
                    child_learning="NOT_EXECUTED",
                )
            )
    return result
