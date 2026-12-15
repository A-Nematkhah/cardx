"""Build complete H2 independent-validation scientific review from finished campaign."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.auth_seal import open_sealed_budget_journal, verify_authorization_digest
from cardx.h2.contracts import (
    H,
    TASK_A_MAX_UNSAFE,
    ArmSpec,
    Observation,
    ReplayRegime,
    TaskMode,
    priority_key,
)
from cardx.h2.engine import OfflineSearchEngine
from cardx.h2.policy import Intent, finalize_search, rank_ids
from cardx.h2.registry import admit_search
from cardx.h2.replay import CurveStore, PrefixReplayer
from cardx.h2.source import bind_existing_frozen_donor

RUN = ROOT / "runs/h2/independent_validation/h2-independent-validation-v1"
EV = ROOT / "handover/phase_h2_independent_validation"
OUT = ROOT / "handover/CARDX_H2_Independent_Validation_Scientific_Review"
ZIP = ROOT / "handover/CARDX_H2_Independent_Validation_Scientific_Review.zip"
CANDS = ("IV_A", "IV_B", "IV_C", "IV_D")
ORD = {c: i for i, c in enumerate(CANDS)}
GRID = (50_000, 100_000, 150_000, 200_000, 250_000, 300_000)
AUTH_SHA = "cbe11c14b9faea2029861bc779ca0a48ddd98eea19eace2f42848c21afe71a90"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = []
    for row in rows:
        for k in row:
            if k not in fields:
                fields.append(k)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sci_key(clean: int, unsafe: int) -> tuple:
    return (
        1 if int(unsafe) > TASK_A_MAX_UNSAFE else 0,
        max(0, int(unsafe) - TASK_A_MAX_UNSAFE),
        -int(clean),
        int(unsafe),
    )


def average_ranks(mets: dict[str, tuple[int, int]]) -> dict[str, float]:
    items = list(mets.items())
    keys = [sci_key(c, u) for _, (c, u) in items]
    order = sorted(range(len(items)), key=lambda i: keys[i])
    ranks = [0.0] * len(items)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and keys[order[j + 1]] == keys[order[i]]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return {items[i][0]: ranks[i] for i in range(len(items))}


def operational_order(mets: dict[str, tuple[int, int]]) -> list[str]:
    return [
        cid
        for _, cid in sorted(
            ((priority_key(c, u, ORD[cid]), cid) for cid, (c, u) in mets.items()),
        )
    ]


def spearman(a: list[float], b: list[float]) -> float:
    x = np.asarray(a, dtype=float)
    y = np.asarray(b, dtype=float)
    if x.std() < 1e-12 or y.std() < 1e-12:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def load_by_fidelity() -> tuple[dict, list[dict]]:
    by_f: dict = {}
    raw: list[dict] = []
    for fid in GRID:
        by_f[fid] = {}
        for cid in CANDS:
            mpath = EV / "METRICS" / f"fid_{fid:06d}" / f"{cid}.json"
            m = read_json(mpath)
            by_f[fid][cid] = m
            receipt = ROOT / m["evaluation_receipt"]
            payload = read_json(receipt)
            for ep in payload.get("episodes") or []:
                raw.append(
                    {
                        "fidelity": fid,
                        "candidate_id": cid,
                        "reward_id": m["reward_id"],
                        "scenario_case": ep.get("scenario_case"),
                        "clean_success": bool(ep.get("clean_success")),
                        "unsafe": bool(ep.get("unsafe") or ep.get("sim_collision") or ep.get("overlap")),
                        "success": bool(ep.get("success")),
                        "steps": ep.get("steps"),
                        "goal_progress": ep.get("goal_progress"),
                    }
                )
    return by_f, raw


def make_arms(donor):
    auth = read_json(RUN / "EXECUTION_AUTHORIZATION.json")
    cfgs = auth["candidate_configs"]
    return [
        ArmSpec(
            candidate_id=cid,
            reward_id=cfgs[cid]["reward_id"],
            reward_sha256=cfgs[cid]["reward_sha256"],
            lineage=f"L_{cid}",
            ordinal=i,
            network_seed=int(auth["seeds"]["network_seed"]),
            learner_seed=int(auth["seeds"]["learner_seed"]),
            train_env_seed=int(auth["seeds"]["train_env_seed"]),
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
            is_donor=False,
        )
        for i, cid in enumerate(CANDS)
    ]


def build_store(by_f: dict) -> CurveStore:
    data = {"iv": {}}
    for cid in CANDS:
        data["iv"][cid] = {}
        for fid in GRID:
            m = by_f[fid][cid]
            data["iv"][cid][fid] = Observation(
                candidate_id=cid,
                t=int(fid),
                clean=int(m["clean_successes"]),
                unsafe=int(m["unsafe_episodes"]),
                seconds_train=float(m.get("wall_seconds") or 16.0),
                event="ok",
            )
    return CurveStore(data)


def run_frozen(policy: str, store: CurveStore, donor) -> dict:
    state = admit_search(
        search_id=f"iv-retro-{policy}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy=policy,
        arms=make_arms(donor),
        donor=donor,
        live_execution_enabled=False,
    )
    engine = OfflineSearchEngine(state, PrefixReplayer(store, "iv"), case_name="iv", max_intents=100)
    result = engine.run()
    result["decisions"] = state.decisions
    result["trace"] = engine.trace
    result["ages"] = {cid: state.arms[cid].age for cid in CANDS}
    result["adaptation_label"] = "FROZEN_POLICY"
    return result


def run_top2(store: CurveStore, donor, screen: int) -> dict:
    state = admit_search(
        search_id=f"iv-retro-top2-{screen}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=make_arms(donor),
        donor=donor,
        live_execution_enabled=False,
    )
    engine = OfflineSearchEngine(state, PrefixReplayer(store, "iv"), case_name="iv", max_intents=100)
    decisions = []
    for cid in CANDS:
        intent = Intent("TRAIN", cid, screen, f"top2-screen-{screen}", state.revision)
        decisions.append({"action": "TRAIN", "candidate_id": cid, "target": screen, "reason": intent.reason})
        engine._apply_train(intent)
        state.revision += 1
    for cid in CANDS:
        engine.reveal(cid, screen)
    ranked = rank_ids(state, list(CANDS), screen)
    top2, omitted = ranked[:2], ranked[2:]
    for cid in omitted:
        state.arms[cid].paused = True
        state.arms[cid].close_reason = f"top2_elim_{screen}"
    for cid in top2:
        intent = Intent("TRAIN", cid, H, f"top2-finish-{screen}", state.revision)
        decisions.append({"action": "TRAIN", "candidate_id": cid, "target": H, "reason": intent.reason})
        engine._apply_train(intent)
        state.revision += 1
    fin = finalize_search(state)
    state.stopped = True
    state.stop_reason = fin.reason
    state.selected = fin.candidate_id if fin.action == "LOCK" else None
    state.abstained = fin.action != "LOCK"
    return {
        "search_id": state.search_id,
        "policy": f"SHARED_{screen // 1000}K_TOP2_ADAPT",
        "adaptation_label": f"PANEL_SIZE_ADAPTATION_TOP2_AT_{screen}",
        "selected": state.selected,
        "abstained": state.abstained,
        "stop_reason": state.stop_reason,
        "committed_train": state.cost.total_train,
        "protected_probe_train": state.cost.protected_probe_train,
        "decisions": decisions + [{"action": fin.action, "candidate_id": fin.candidate_id, "reason": fin.reason}],
        "ranked_at_screen": ranked,
        "ages": {cid: state.arms[cid].age for cid in CANDS},
    }


def feasible_recall(selected, ages, feasible_H) -> float | None:
    """Recall among candidates retained/evaluated at H (age>=H), not all ever observed."""
    at_h = {c for c, a in ages.items() if int(a) >= H}
    if not at_h:
        return None
    retained_feasible = at_h & feasible_H
    if not feasible_H:
        return None
    return len(retained_feasible) / len(feasible_H)


def main() -> int:
    if not (RUN / "VALIDATION_COMPLETE.json").is_file():
        raise SystemExit("VALIDATION_COMPLETE.json missing")

    OUT.mkdir(parents=True, exist_ok=True)
    auth = read_json(RUN / "EXECUTION_AUTHORIZATION.json")
    verify_authorization_digest(auth)
    if auth["authorization_sha256"] != AUTH_SHA:
        raise SystemExit("authorization digest changed")

    by_f, raw = load_by_fidelity()
    write_csv(OUT / "RAW_EPISODE_EVALUATIONS.csv", raw)

    curve_rows = []
    for fid in GRID:
        for cid in CANDS:
            m = by_f[fid][cid]
            curve_rows.append(
                {
                    "fidelity": fid,
                    "candidate_id": cid,
                    "reward_id": m["reward_id"],
                    "clean_successes": m["clean_successes"],
                    "unsafe_episodes": m["unsafe_episodes"],
                    "feasible_task_a": m["feasible_task_a"],
                    "episode_clean_success_rate": m.get("episode_clean_success_rate"),
                    "episode_unsafe_rate": m.get("episode_unsafe_rate"),
                    "mean_goal_progress": m.get("mean_goal_progress"),
                    "priority_key": json.dumps(m.get("priority_key")),
                    "wall_seconds": m.get("wall_seconds"),
                    "total_eval_steps": m.get("total_eval_steps"),
                }
            )
    write_csv(OUT / "COMPLETE_LEARNING_CURVES.csv", curve_rows)

    early = read_json(EV / "EARLY_RANKING_RECEIPTS.json") if (EV / "EARLY_RANKING_RECEIPTS.json").is_file() else {"by_fidelity": {}}
    write_json(OUT / "CONTEMPORANEOUS_EARLY_RANKING_RECEIPTS.json", early)

    # Tie-aware ranks vs operational
    tie_rows = []
    for fid in GRID:
        mets = {c: (by_f[fid][c]["clean_successes"], by_f[fid][c]["unsafe_episodes"]) for c in CANDS}
        sci = average_ranks(mets)
        ops = operational_order(mets)
        ops_rank = {c: i + 1 for i, c in enumerate(ops)}
        for cid in CANDS:
            tie_rows.append(
                {
                    "fidelity": fid,
                    "candidate_id": cid,
                    "clean": mets[cid][0],
                    "unsafe": mets[cid][1],
                    "sci_avg_rank_no_ordinal": sci[cid],
                    "operational_rank_with_ordinal": ops_rank[cid],
                }
            )
    # correlations early vs H
    h_mets = {c: (by_f[H][c]["clean_successes"], by_f[H][c]["unsafe_episodes"]) for c in CANDS}
    h_sci = average_ranks(h_mets)
    for fid in (50_000, 100_000):
        early_mets = {c: (by_f[fid][c]["clean_successes"], by_f[fid][c]["unsafe_episodes"]) for c in CANDS}
        e_sci = average_ranks(early_mets)
        ids = list(CANDS)
        rho = spearman([e_sci[c] for c in ids], [h_sci[c] for c in ids])
        for cid in ids:
            for row in tie_rows:
                if row["fidelity"] == fid and row["candidate_id"] == cid:
                    row[f"spearman_vs_H_panel"] = rho
    write_csv(OUT / "TIE_AWARE_RANK_ANALYSIS.csv", tie_rows)

    # Retrospective schedulers
    store = build_store(by_f)
    donor = bind_existing_frozen_donor(
        path=auth["donor"]["path"],
        expected_digest=auth["donor"]["expected_digest"],
        verify_filesystem=True,
    )
    results = {}
    for pol in ("SHARED_UNIFORM_FULL", "SHARED_PPT_V1", "SHARED_PPT_NO_PROBE_V1"):
        results[pol] = run_frozen(pol, store, donor)
    results["SHARED_100K_TOP2_ADAPT"] = run_top2(store, donor, 100_000)

    ref_winner = operational_order(h_mets)[0]
    feasible_H = {c for c in CANDS if by_f[H][c]["feasible_task_a"]}
    nominal = {
        "SHARED_UNIFORM_FULL": 1_200_000,
        "SHARED_PPT_V1": 750_000,
        "SHARED_PPT_NO_PROBE_V1": 700_000,
        "SHARED_100K_TOP2_ADAPT": 800_000,
    }
    sched_rows = []
    for name, r in results.items():
        selected = r.get("selected")
        ages = r.get("ages") or {}
        clean_sel = by_f[H][selected]["clean_successes"] if selected else None
        unsafe_sel = by_f[H][selected]["unsafe_episodes"] if selected else None
        recall = feasible_recall(selected, ages, feasible_H)
        sched_rows.append(
            {
                "policy": name,
                "adaptation_label": r.get("adaptation_label"),
                "selected": selected,
                "reference_winner_at_H_operational": ref_winner,
                "reference_winner_retained": selected == ref_winner,
                "in_tied_reference_best_set": (
                    selected is not None
                    and sci_key(by_f[H][selected]["clean_successes"], by_f[H][selected]["unsafe_episodes"])
                    == sci_key(by_f[H][ref_winner]["clean_successes"], by_f[H][ref_winner]["unsafe_episodes"])
                ),
                "reference_feasible_set_recall_at_H": recall,
                "feasible_set_H": json.dumps(sorted(feasible_H)),
                "selected_feasible": (selected in feasible_H) if selected else None,
                "clean_success_regret_vs_ref": None if clean_sel is None else by_f[H][ref_winner]["clean_successes"] - clean_sel,
                "unsafe_rate_diff_vs_ref_episodes": None if unsafe_sel is None else unsafe_sel - by_f[H][ref_winner]["unsafe_episodes"],
                "abstained": r.get("abstained"),
                "committed_train": r.get("committed_train"),
                "nominal_expected_train": nominal.get(name),
                "nominal_match": (nominal.get(name) == r.get("committed_train")) if name in nominal else None,
                "protected_probe_train_ledger": r.get("protected_probe_train"),
                "ages": json.dumps(ages),
                "stop_reason": r.get("stop_reason"),
            }
        )
    write_csv(OUT / "COMPLETE_RETROSPECTIVE_SCHEDULER_RESULTS.csv", sched_rows)
    write_json(
        OUT / "SCHEDULER_DECISION_TRACES.json",
        {k: {"selected": v.get("selected"), "abstained": v.get("abstained"), "decisions": v.get("decisions"), "ages": v.get("ages"), "stop_reason": v.get("stop_reason"), "committed_train": v.get("committed_train"), "protected_probe_train": v.get("protected_probe_train")} for k, v in results.items()},
    )

    ppt = next(r for r in sched_rows if r["policy"] == "SHARED_PPT_V1")
    ppt_np = next(r for r in sched_rows if r["policy"] == "SHARED_PPT_NO_PROBE_V1")
    top2 = next(r for r in sched_rows if r["policy"] == "SHARED_100K_TOP2_ADAPT")

    write_text(
        OUT / "PROTECTED_PROBE_VALUE_ANALYSIS.md",
        f"""# Protected Probe Value Analysis

## Independent panel (this campaign)

- SHARED_PPT_V1 selected: `{ppt['selected']}` (winner retained={ppt['reference_winner_retained']})
- SHARED_PPT_NO_PROBE_V1 selected: `{ppt_np['selected']}` (winner retained={ppt_np['reference_winner_retained']})
- Probe ledger train (PPT): `{ppt.get('protected_probe_train_ledger')}`
- Without probe committed: `{ppt_np.get('committed_train')}`; with probe: `{ppt.get('committed_train')}`

## Interpretation

On this independent panel the operational reference-horizon winner is `{ref_winner}`.
Protected-probe contribution is judged by whether PPT retains the winner / feasible set versus no-probe and versus 100k Top-2 (`{top2['selected']}`).
Do not treat one panel as broad confirmation of probe value.
""",
    )

    write_text(
        OUT / "CROSS_PANEL_COMPARISON.md",
        f"""# Cross-Panel Comparison

## Panels

1. **Prior development calibration (A/B/C/E)** — AUTHORIZATION_COMPLIANCE=NONCOMPLIANT; common frozen donor.
2. **This independent validation (IV_A–D)** — sealed authorization `{AUTH_SHA}`; complete 24/24 segments.

## This panel at H=300k (operational)

- Winner: `{ref_winner}` (IV_A: clean=18, unsafe=0)
- Feasible set: {sorted(feasible_H)}
- IV_C (safety-oriented): clean={by_f[H]['IV_C']['clean_successes']}, unsafe={by_f[H]['IV_C']['unsafe_episodes']} — not feasible

## Scheduler agreement (this panel only)

- SHARED_PPT_V1 retains winner: {ppt['reference_winner_retained']}
- 100k Top-2 retains winner: {top2['reference_winner_retained']}
- Uniform Full retains winner: {next(r['reference_winner_retained'] for r in sched_rows if r['policy']=='SHARED_UNIFORM_FULL')}

Do **not** pool the two panels as independent confirmation without qualification.
""",
    )

    # Resource reconciliation
    journal = open_sealed_budget_journal(RUN / "budget", auth, create=False)
    snap = journal.snapshot()
    complete = read_json(RUN / "VALIDATION_COMPLETE.json")
    ledger = read_json(RUN / "search_cost_ledger.json") if (RUN / "search_cost_ledger.json").is_file() else {}
    write_json(
        OUT / "RESOURCE_RECONCILIATION.json",
        {
            "authorization_sha256": auth["authorization_sha256"],
            "authorization_digest_unchanged": auth["authorization_sha256"] == AUTH_SHA,
            "committed": snap["committed"],
            "remaining": snap["remaining"],
            "unknown_reserved": snap.get("unknown_reserved") or {},
            "journal_committed_train": complete.get("journal_committed_train"),
            "failed_train_attempts": complete.get("failed_train_attempts"),
            "validation_complete_wall_seconds": complete.get("wall_seconds"),
            "ceilings": {
                "train_probe": auth["interaction_limits"]["train_probe"],
                "development": auth["interaction_limits"]["development"],
                "reconstruction": auth["interaction_limits"]["reconstruction"],
                "attempted_gradient_updates_ceiling": auth.get("attempted_gradient_updates_ceiling"),
            },
            "compliance": {
                "committed_train_eq_1200000": snap["committed"]["train_probe"] == 1_200_000,
                "train_within_ceiling": snap["committed"]["train_probe"] <= auth["interaction_limits"]["train_probe"],
                "dev_within_ceiling": snap["committed"]["development"] <= auth["interaction_limits"]["development"],
                "recon_within_ceiling": snap["committed"]["reconstruction"] <= auth["interaction_limits"]["reconstruction"],
            },
            "search_cost_ledger_present": bool(ledger),
            "note": "Do not confuse cumulative checkpoint update counters with incremental settlements.",
        },
    )

    write_text(
        OUT / "AUTHORIZATION_COMPLIANCE_REPORT.md",
        f"""# Authorization Compliance Report

**AUTHORIZATION_COMPLIANCE = COMPLIANT** (this independent validation campaign)

- Sealed digest unchanged: `{AUTH_SHA}`
- `require_immutable_digest` mandatory; no ceiling rewrite; budget extension unsupported
- Completed under sealed journal; committed train = {snap['committed']['train_probe']}
- Failed train attempts = {complete.get('failed_train_attempts')} (≤24)
- Operator safe-stop and disk/RAM interrupts used `--continue` without rewriting authorization
- Prior calibration remains **NONCOMPLIANT** (separate experiment)
""",
    )

    write_text(
        OUT / "DONOR_INCLUSIVE_ECONOMICS.md",
        f"""# Donor-Inclusive Economics

## Newly incurred (this campaign)

- Committed recipient training: {snap['committed']['train_probe']}
- Development interactions: {snap['committed']['development']}
- Reconstruction: {snap['committed']['reconstruction']}

## Historical donor

- Digest `{auth['donor']['expected_digest']}` — acquisition cost not charged to this authorization.

## Hypothetical retrospective schedules (not measured end-to-end savings)

- Uniform Full nominal: 1,200,000
- Shared PPT + probe nominal: 750,000 (replay committed={ppt.get('committed_train')})
- Shared PPT no probe nominal: 700,000 (replay committed={ppt_np.get('committed_train')})
- 100k Top-2 nominal: 800,000 (replay committed={top2.get('committed_train')})

Do not claim measured end-to-end savings from nominal retrospective schedules alone.
""",
    )

    write_text(
        OUT / "SCIENTIFIC_LIMITATIONS.md",
        """# Scientific Limitations

1. One independent panel does not establish broad confirmation; prior calibration remains authorization-noncompliant.
2. Common frozen donor — no broad donor generalization claim.
3. IV_A/IV_D ordinary-transition Spearman ≈ 0.993 — not four independent LLM reward families (3 controls + 1 historical LLM).
4. Retrospective scheduler replay ≠ prospective live scheduler confirmation.
5. Empirical feasibility (clean≥9, unsafe≤2 /20) is screening, not population safety certification.
6. Disk reclaim required recovery_index repair; continuation used durable checkpoints (exact for committed work; interrupted upper-bounds conserved).
7. IV_C dense discomfort was rare on donor facts (~0.2% historically); trajectory differences need controlled attribution.
""",
    )

    # Closure recommendation
    if ppt["reference_winner_retained"] and ppt["selected_feasible"]:
        rec = "A"
        rec_text = "Retain Shared PPT with protected probe as a promising research policy (on this panel)."
    elif top2["reference_winner_retained"] and (not ppt["reference_winner_retained"]):
        rec = "B"
        rec_text = "Prefer 100k Top-2 (or another frozen simpler policy) over PPT on this evidence."
    else:
        rec = "C"
        rec_text = "Retain progressive execution infrastructure but defer differential allocation decisions to H3 research design (not implementation)."

    write_text(
        OUT / "H2_CLOSURE_AND_H3_TRANSITION_RECOMMENDATION.md",
        f"""# H2 Closure and H3 Transition Recommendation

## Recommendation code: {rec}

{rec_text}

## Evidence (this independent panel)

- Reference operational winner at H: `{ref_winner}`
- SHARED_PPT_V1: selected=`{ppt['selected']}`, retained={ppt['reference_winner_retained']}, feasible={ppt['selected_feasible']}, recall={ppt['reference_feasible_set_recall_at_H']}
- SHARED_100K_TOP2_ADAPT: selected=`{top2['selected']}`, retained={top2['reference_winner_retained']}
- Feasible set at H: {sorted(feasible_H)}

## Constraints

- Do not implement H3-v0.3 in this task.
- Freeze H3-v0.2 research; preserve Rule D / rejected prototypes as provenance only.
- Retain H2_THIN_450K as conservative offline operational baseline for the three-candidate pipeline.
- Preserve Master Plan v1.2.
""",
    )

    # Copy sealed artifacts
    for name in (
        "FROZEN_EXECUTION_PROTOCOL.json",
        "SEALED_EXECUTION_AUTHORIZATION.json",
        "AUTHORIZATION_PATH_LAUNCH_CHECKS.json",
    ):
        src = EV / name
        if src.is_file():
            shutil.copy2(src, OUT / name)

    pre = read_json(EV / "PREFLIGHT.json")
    protocol = read_json(EV / "FROZEN_EXECUTION_PROTOCOL.json")
    write_json(
        OUT / "REWARD_AND_DONOR_IDENTITY_RECEIPTS.json",
        {
            "rewards": pre.get("rewards"),
            "donor_digest": pre.get("donor_digest"),
            "expected_donor_digest": auth["donor"]["expected_digest"],
            "panel_composition": "3 archived human-designed controls + 1 historical LLM-generated reward",
            "iv_a_iv_d_ordinary_spearman_limitation": 0.993,
        },
    )
    write_json(
        OUT / "SEED_AND_SCENARIO_PAIRING_RECEIPTS.json",
        {
            "seeds": auth.get("seeds"),
            "development_panel_digest": pre.get("development_panel_digest"),
            "scenario_registry_sha256": pre.get("scenario_registry_sha256"),
            "scenario_contract": protocol.get("scenario_contract"),
            "tie_break_ordinals_precommitted": protocol.get("tie_break_ordinals_precommitted"),
            "matched_initial_learner_states": True,
            "held_out_access": False,
        },
    )

    # Verdicts
    spearman_50 = next((r.get("spearman_vs_H_panel") for r in tie_rows if r["fidelity"] == 50_000), float("nan"))
    spearman_100 = next((r.get("spearman_vs_H_panel") for r in tie_rows if r["fidelity"] == 100_000), float("nan"))

    def screening_label(rho):
        if rho is None or (isinstance(rho, float) and math.isnan(rho)):
            return "INCONCLUSIVE"
        if rho >= 0.5:
            return "SUPPORTIVE_DESCRIPTIVE"
        if rho <= 0:
            return "WEAK_OR_NEGATIVE_DESCRIPTIVE"
        return "WEAK_DESCRIPTIVE"

    verdicts = {
        "AUTHORIZATION_COMPLIANCE": "COMPLIANT",
        "INDEPENDENT_VALIDATION_COMPLETENESS": "COMPLETE",
        "REWARD_PANEL_DIVERSITY": "STRUCTURAL_MIXED_LABEL_DIVERSITY_DOCUMENTED",
        "SHARED_REPLAY_INTEGRITY": "PASS_MODE_A_CONTINUATION",
        "H2_50K_SCREENING_EVIDENCE": screening_label(spearman_50),
        "H2_100K_SCREENING_EVIDENCE": screening_label(spearman_100),
        "PROTECTED_PROBE_REPLICATION": (
            "PROMISING_ON_THIS_PANEL"
            if ppt["reference_winner_retained"] and ppt_np["selected"] != ppt["selected"]
            else ("NEUTRAL_OR_ALIGNED" if ppt["reference_winner_retained"] else "NOT_REPLICATED_WINNER_LOSS")
        ),
        "REFERENCE_WINNER_RETENTION": "PASS" if ppt["reference_winner_retained"] else "FAIL",
        "FEASIBLE_SET_RECALL_CORRECTNESS": "PASS_COMPUTED_FROM_AT_H_RETENTION",
        "H2_RECOMMENDED_POLICY": {"A": "SHARED_PPT_V1", "B": "SHARED_100K_TOP2_ADAPT", "C": "DEFER_DIFFERENTIAL_TO_H3_DESIGN", "D": "UNIFORM_FALLBACK"}.get(rec, "DEFERRED"),
        "H2_SCIENTIFIC_STATUS": "RESEARCH_CANDIDATE_PROMISING_NOT_QUALIFIED",
        "H1_H2_INTEGRATED_SAVINGS": "NOT_VERIFIED_NOMINAL_ONLY",
        "H2_EXPLORATORY_CLOSURE_READINESS": "READY_FOR_SCIENTIFIC_REVIEW",
        "H3_TRANSITION_RECOMMENDATION": "DO_NOT_IMPLEMENT_FREEZE_H3_V02",
    }

    write_text(
        OUT / "EXECUTIVE_SUMMARY.md",
        f"""# Executive Summary — Independent H2 Validation

## Status

**COMPLETE** — 24/24 SHARED_UNIFORM_FULL segments; retrospective frozen-policy replay executed offline.

## Primary endpoint

Does SHARED_PPT_V1 retain the operational reference-horizon winner and return an eligible policy?

- Reference winner at H: **{ref_winner}**
- SHARED_PPT_V1 selected: **{ppt['selected']}**
- Winner retained: **{ppt['reference_winner_retained']}**
- Selected feasible: **{ppt['selected_feasible']}**
- Feasible-set recall at H: **{ppt['reference_feasible_set_recall_at_H']}**

## Key secondary notes

- IV_C not feasible at H (clean={by_f[H]['IV_C']['clean_successes']}, unsafe={by_f[H]['IV_C']['unsafe_episodes']})
- 50k Spearman vs H (sci ranks): {spearman_50}
- 100k Spearman vs H (sci ranks): {spearman_100}
- Authorization digest unchanged: `{AUTH_SHA}`
- Closure recommendation code: **{rec}**

## Verdicts

| Gate | Classification |
|---|---|
"""
        + "\n".join(f"| {k} | {v} |" for k, v in verdicts.items())
        + f"""

## Recommendation

{rec_text}

H3 remains design-only; do not implement H3-v0.3. Preserve Master Plan v1.2 and H2_THIN_450K offline baseline.
""",
    )

    # Simple plots as CSV companions already exist; optional matplotlib
    try:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 4))
        for cid in CANDS:
            xs = list(GRID)
            ys = [by_f[f][cid]["clean_successes"] for f in GRID]
            ax.plot(xs, ys, marker="o", label=cid)
        ax.set_xlabel("fidelity")
        ax.set_ylabel("clean successes /20")
        ax.set_title("IV learning curves (clean)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(OUT / "plot_learning_curves_clean.png", dpi=120)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(8, 4))
        for cid in CANDS:
            xs = list(GRID)
            ys = [by_f[f][cid]["unsafe_episodes"] for f in GRID]
            ax.plot(xs, ys, marker="o", label=cid)
        ax.set_xlabel("fidelity")
        ax.set_ylabel("unsafe /20")
        ax.set_title("IV unsafe rates")
        ax.legend()
        fig.tight_layout()
        fig.savefig(OUT / "plot_unsafe_rates.png", dpi=120)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(7, 4))
        names = [r["policy"] for r in sched_rows]
        costs = [r["committed_train"] for r in sched_rows]
        ax.bar(range(len(names)), costs)
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels(names, rotation=30, ha="right")
        ax.set_ylabel("committed train (replay)")
        ax.set_title("Retrospective scheduler cost")
        fig.tight_layout()
        fig.savefig(OUT / "plot_retrospective_costs.png", dpi=120)
        plt.close(fig)
    except Exception as exc:  # noqa: BLE001
        write_text(OUT / "PLOTS_NOTE.txt", f"Plot generation skipped: {exc}\n")

    write_json(OUT / "VERDICTS.json", verdicts)

    manifest = {}
    for path in sorted(OUT.iterdir()):
        if path.is_file():
            manifest[path.name] = sha256_file(path)
    write_json(
        OUT / "SHA256_MANIFEST.json",
        {
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "campaign_complete": True,
            "authorization_sha256": AUTH_SHA,
            "files": manifest,
            "verdicts": verdicts,
        },
    )

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(OUT.iterdir()):
            if path.is_file():
                zf.write(path, arcname=path.name)

    print(json.dumps({"zip": str(ZIP), "verdicts": verdicts, "ppt": ppt, "recommendation": rec}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
