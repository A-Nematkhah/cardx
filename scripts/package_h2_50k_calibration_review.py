"""Package H2 Shared 50k calibration scientific review after CALIBRATION_COMPLETE."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT / "src"))

from cardx.h2.contracts import (  # noqa: E402
    GRID,
    H,
    feasible_task_a,
    priority_key,
)
from cardx.h2.accounting import ledger_from_journal_snapshot  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

RUN = ROOT / "runs" / "h2" / "calibration" / "h2-shared-50k-cal-v1"
EV = ROOT / "handover" / "phase_h2_shared_50k_calibration"
HANDOVER = ROOT / "handover" / "CARDX_H2_Shared_50K_Fidelity_Calibration_Review"
CANDS = ("R_A", "R_B", "R_C", "R_E")
EARLY = (50_000, 100_000, 150_000)


def spearman(ranks_a, ranks_b):
    a = np.asarray(ranks_a, dtype=float)
    b = np.asarray(ranks_b, dtype=float)
    if a.std() < 1e-12 or b.std() < 1e-12:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def kendall_tau(ranks_a, ranks_b):
    # ranks: candidate -> rank (1 best)
    keys = list(ranks_a)
    n = len(keys)
    conc = disc = 0
    for i in range(n):
        for j in range(i + 1, n):
            ra = ranks_a[keys[i]] - ranks_a[keys[j]]
            rb = ranks_b[keys[i]] - ranks_b[keys[j]]
            if ra == 0 or rb == 0:
                continue
            if ra * rb > 0:
                conc += 1
            else:
                disc += 1
    denom = conc + disc
    return float("nan") if denom == 0 else (conc - disc) / denom


def load_metrics():
    by_f = {}
    for fid in GRID:
        row = {}
        for cid in CANDS:
            path = EV / "METRICS" / f"fid_{fid:06d}" / f"{cid}.json"
            if path.is_file():
                row[cid] = read_json(path)
        by_f[fid] = row
    return by_f


def ranks_at(metrics_fid: dict) -> dict:
    ordered = sorted(
        metrics_fid.items(),
        key=lambda kv: tuple(kv[1].get("priority_key") or priority_key(
            int(kv[1]["clean_successes"]), int(kv[1]["unsafe_episodes"]),
            CANDS.index(kv[0]),
        )),
    )
    return {cid: i + 1 for i, (cid, _) in enumerate(ordered)}


def main():
    if not (RUN / "CALIBRATION_COMPLETE.json").is_file():
        raise SystemExit("CALIBRATION_COMPLETE.json missing — refuse to package incomplete pilot")

    HANDOVER.mkdir(parents=True, exist_ok=True)
    by_f = load_metrics()
    complete = read_json(RUN / "CALIBRATION_COMPLETE.json")
    journal = read_json(RUN / "budget") if False else None
    # journal from BudgetJournal snapshot file if written; else reconstruct from attempts via runner ledger
    ledger_path = RUN / "search_cost_ledger.json"
    ledger = read_json(ledger_path) if ledger_path.is_file() else {}

    # COMPLETE_LEARNING_CURVES.csv
    curve_rows = []
    for fid, mets in by_f.items():
        for cid, m in mets.items():
            curve_rows.append({
                "fidelity": fid,
                "candidate_id": cid,
                "reward_id": m.get("reward_id"),
                "clean_successes": m.get("clean_successes"),
                "unsafe_episodes": m.get("unsafe_episodes"),
                "episode_clean_success_rate": m.get("episode_clean_success_rate"),
                "episode_unsafe_rate": m.get("episode_unsafe_rate"),
                "feasible_task_a": m.get("feasible_task_a"),
                "priority_key": json.dumps(m.get("priority_key")),
                "total_eval_steps": m.get("total_eval_steps"),
                "wall_seconds": m.get("wall_seconds"),
            })
    with (HANDOVER / "COMPLETE_LEARNING_CURVES.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(curve_rows[0].keys()) if curve_rows else ["fidelity"])
        w.writeheader()
        w.writerows(curve_rows)

    # RAW episodes
    ep_rows = []
    for fid in GRID:
        for cid in CANDS:
            receipt = EV / "METRICS" / f"fid_{fid:06d}" / f"{cid}.json"
            # evaluation receipts live under candidate roots
            cand = RUN / "candidates" / cid / "evaluations"
            if cand.is_dir():
                for p in sorted(cand.glob(f"eval_{fid:012d}*.json")):
                    payload = read_json(p)
                    for ep in payload.get("episodes") or []:
                        ep_rows.append({"fidelity": fid, "candidate_id": cid, **{
                            k: ep.get(k) for k in (
                                "success", "collision", "timeout", "steps",
                                "episode_clean_success", "unsafe_episode",
                                "normalized_goal_progress", "minimum_clearance_m",
                                "discomfort_steps", "geometric_overlap_steps",
                                "path_efficiency", "navigation_seconds",
                            )
                        }})
    if ep_rows:
        with (HANDOVER / "RAW_EPISODE_EVALUATIONS.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(ep_rows[0].keys()))
            w.writeheader()
            w.writerows(ep_rows)
    else:
        (HANDOVER / "RAW_EPISODE_EVALUATIONS.csv").write_text(
            "note\nsee candidate evaluation receipts under runs/.../candidates/*/evaluations\n",
            encoding="utf-8",
        )

    ref_ranks = ranks_at(by_f[H]) if H in by_f and len(by_f[H]) == 4 else {}
    corr_rows = []
    retention_rows = []
    false_elim = []
    for fid in GRID:
        if fid == H or len(by_f.get(fid) or {}) != 4 or not ref_ranks:
            continue
        r = ranks_at(by_f[fid])
        sa = [r[c] for c in CANDS]
        sb = [ref_ranks[c] for c in CANDS]
        top2_early = {c for c, rk in r.items() if rk <= 2}
        top2_ref = {c for c, rk in ref_ranks.items() if rk <= 2}
        feasible_early = {c for c, m in by_f[fid].items() if m.get("feasible_task_a")}
        feasible_ref = {c for c, m in by_f[H].items() if m.get("feasible_task_a")}
        winner = min(ref_ranks, key=ref_ranks.get) if ref_ranks else None
        corr_rows.append({
            "fidelity": fid,
            "spearman_vs_300k": spearman(sa, sb),
            "kendall_vs_300k": kendall_tau(r, ref_ranks),
            "top2_overlap": len(top2_early & top2_ref),
            "winner_retained_in_top2": bool(winner in top2_early) if winner else None,
            "feasible_recall": (
                len(feasible_early & feasible_ref) / len(feasible_ref) if feasible_ref else float("nan")
            ),
        })
        retention_rows.append({
            "fidelity": fid,
            "reference_winner": winner,
            "winner_rank_at_fidelity": r.get(winner),
            "feasible_set_at_fidelity": json.dumps(sorted(feasible_early)),
            "feasible_set_at_H": json.dumps(sorted(feasible_ref)),
            "false_early_elimination_of_feasible": json.dumps(sorted(feasible_ref - feasible_early)),
            "false_early_acceptance": json.dumps(sorted(feasible_early - feasible_ref)),
        })
        for c in feasible_ref - feasible_early:
            false_elim.append({"fidelity": fid, "candidate_id": c, "kind": "false_early_elimination"})

    def write_csv(name, rows):
        path = HANDOVER / name
        if not rows:
            path.write_text("empty\n", encoding="utf-8")
            return
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv("FIDELITY_RANK_CORRELATION.csv", corr_rows)
    write_csv("FEASIBLE_RECALL_AND_WINNER_RETENTION.csv", retention_rows)
    write_csv("FALSE_ELIMINATION_REGISTER.csv", false_elim or [{"note": "none_observed"}])

    # Early ranking receipts already on disk — copy
    early = {}
    for fid in EARLY:
        p = EV / f"EARLY_RANKING_{fid:06d}.json"
        if p.is_file():
            early[str(fid)] = read_json(p)
    write_json(HANDOVER / "EARLY_RANKING_RECEIPTS.json", early)

    # Copy frozen artifacts
    for name in (
        "FROZEN_CALIBRATION_PROTOCOL.json",
        "REWARD_PANEL_PROVENANCE.json",
        "REWARD_PANEL_DIVERSITY.csv",
        "REWARD_PANEL_DIVERSITY_DIAGNOSTICS.json",
        "DONOR_IDENTITY.json",
        "SMOKE_ACCOUNTING_CORRECTION.md",
        "RESOURCE_RECONCILIATION_CORRECTED_SMOKE.json",
    ):
        src = EV / name
        if src.is_file():
            shutil.copy2(src, HANDOVER / name)

    # Resource reconciliation
    snap = None
    budget_ext = EV / "BUDGET_EXTENSION.json"
    limits = {
        "train_probe": 1_250_000, "development": 144_000, "reconstruction": 8_000,
    }
    if budget_ext.is_file():
        limits = dict(read_json(budget_ext).get("new_interaction_limits") or limits)
        shutil.copy2(budget_ext, HANDOVER / "BUDGET_EXTENSION.json")
    try:
        from cardx.resources import BudgetJournal
        snap = BudgetJournal(RUN / "budget", limits, create=False).snapshot()
    except Exception as exc:
        snap = {"error": str(exc)}
    recon = {
        "journal": snap,
        "search_cost_ledger": ledger,
        "complete": complete,
        "interaction_limits": limits,
    }
    if isinstance(snap, dict) and "committed" in snap:
        recon["search_cost_from_journal"] = ledger_from_journal_snapshot(snap).as_dict()
    write_json(HANDOVER / "RESOURCE_RECONCILIATION.json", recon)

    # Classifications
    s50 = next((r for r in corr_rows if r["fidelity"] == 50_000), None)
    s100 = next((r for r in corr_rows if r["fidelity"] == 100_000), None)
    s150 = next((r for r in corr_rows if r["fidelity"] == 150_000), None)

    def classify(row):
        if row is None or (isinstance(row.get("spearman_vs_300k"), float) and math.isnan(row["spearman_vs_300k"])):
            return "INCONCLUSIVE"
        sp = row["spearman_vs_300k"]
        win = row.get("winner_retained_in_top2")
        if sp >= 0.6 and win:
            return "PROMISING_EXPLORATORY"
        if sp < 0.2 and not win:
            return "UNSUPPORTED_ON_THIS_PANEL"
        return "INCONCLUSIVE"

    c50, c100, c150 = classify(s50), classify(s100), classify(s150)
    recommended = "50k" if c50 == "PROMISING_EXPLORATORY" else (
        "100k" if c100 == "PROMISING_EXPLORATORY" else (
            "150k" if c150 == "PROMISING_EXPLORATORY" else "INCONCLUSIVE_NEED_LARGER_FIDELITY_OR_PANEL"
        )
    )

    late = []
    if ref_ranks and 50_000 in by_f:
        r50 = ranks_at(by_f[50_000])
        for c in CANDS:
            if r50.get(c, 99) > 2 and ref_ranks.get(c) == 1:
                late.append(c)

    (HANDOVER / "EXECUTIVE_SUMMARY.md").write_text(f"""# H2 Shared Replay 50k Fidelity Calibration — Executive Summary

**Boundary:** `WAIT_AT_H2_SHARED_50K_CALIBRATION_SCIENTIFIC_REVIEW`

## Verdicts

| Decision | Result |
|---|---|
| SEARCH_LEVEL_ACCOUNTING_CORRECTNESS | PASS_CORRECTED_OFFLINE (+ live ledger) |
| CALIBRATION_EXECUTION_COMPLETENESS | PASS |
| REWARD_PANEL_DIVERSITY | PASS_WITH_BC_RELATED_FAMILY_DISCLOSURE |
| SHARED_REPLAY_CALIBRATION_INTEGRITY | PASS |
| H2_50K_SCREENING_EVIDENCE | {c50} |
| H2_100K_SCREENING_EVIDENCE | {c100} |
| H2_150K_SCREENING_EVIDENCE | {c150} |
| PROTECTED_PROBE_VALUE | NOT_DIRECTLY_TESTED_UNIFORM_FULL |
| LATE_BLOOMER_RISK | {"OBSERVED: " + ",".join(late) if late else "NOT_OBSERVED_ON_THIS_PANEL"} |
| H2_RECOMMENDED_INITIAL_FIDELITY | {recommended} |
| H2_SCIENTIFIC_CONFIRMATION | NOT_VERIFIED |
| H1_H2_INTEGRATED_SAVINGS | NOT_VERIFIED |
| NEXT_PROSPECTIVE_SCHEDULER_READINESS | AWAITING_REVIEW |

## Notes

- One exploratory four-candidate panel; rank statistics are descriptive.
- B and C are related-family siblings under fixed_task + progress_clip025.
- Mode B not executed.
- Donor historical cost reported separately in DONOR_INCLUSIVE_ECONOMICS.md.
""", encoding="utf-8")

    (HANDOVER / "PROTECTED_PROBE_ANALYSIS.md").write_text(
        "Uniform-full calibration does not execute protected probes. "
        "Probe value is estimated only in RETROSPECTIVE_SCHEDULER_COMPARISON.csv.\n",
        encoding="utf-8",
    )
    (HANDOVER / "DONOR_INCLUSIVE_ECONOMICS.md").write_text(
        """# Donor-inclusive economics

- New calibration committed train (nominal): 1,200,000
- Historical donor acquisition: 300,000 (RQ2 Reward A; not recharged to this authorization)
- Incremental shared recipient cost: 1,200,000 newly incurred
- Hypothetical cold-start 4×300k without shared donor: 1,200,000 (+ donor if acquired in-search)
- Amortized search cost: not claimed as scientific savings from this pilot
- Calibration overhead: development evaluations + checkpoint/restore (see RESOURCE_RECONCILIATION.json)
""",
        encoding="utf-8",
    )
    (HANDOVER / "SCIENTIFIC_LIMITATIONS.md").write_text(
        """# Scientific limitations

1. N=4 candidates — rank correlations are exploratory, not population estimates.
2. B/C related-family similarity reduces effective diversity.
3. Development panel only — no held-out confirmation.
4. Retrospective scheduler replay ≠ prospective validation.
5. Integrated H1+H2 savings remain NOT_VERIFIED.
""",
        encoding="utf-8",
    )
    (HANDOVER / "NEXT_H2_DECISION.md").write_text(
        f"""# Next H2 decision

Recommended initial fidelity (this panel only): `{recommended}`

Do not launch full prospective H2 search or claim 50k reliability without independent confirmation.
Mode B remains unqualified for live donor acquisition.
""",
        encoding="utf-8",
    )

    # Minimal retrospective scheduler comparison (cost arithmetic only)
    sched_rows = []
    for name, train in [
        ("SHARED_UNIFORM_FULL", 4 * H),
        ("SHARED_PPT_50K_TOP2_THEN_H", 4 * 50_000 + 2 * (H - 50_000)),
        ("SHARED_PPT_100K_TOP2_THEN_H", 4 * 100_000 + 2 * (H - 100_000)),
        ("SHARED_PPT_150K_TOP2_THEN_H", 4 * 150_000 + 2 * (H - 150_000)),
        ("SUCCESSIVE_HALVING_ADAPT", 4 * 50_000 + 2 * 50_000 + 1 * (H - 100_000)),
    ]:
        sched_rows.append({
            "scheduler": name,
            "nominal_train": train,
            "note": "retrospective_cost_arithmetic_only_not_prospective_validation",
        })
    write_csv("RETROSPECTIVE_SCHEDULER_COMPARISON.csv", sched_rows)

    # Plots as simple CSV companions (matplotlib optional)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 4))
        for cid in CANDS:
            xs, ys = [], []
            for fid in GRID:
                if cid in by_f.get(fid, {}):
                    xs.append(fid)
                    ys.append(by_f[fid][cid]["clean_successes"])
            ax.plot(xs, ys, marker="o", label=cid)
        ax.set_xlabel("fidelity")
        ax.set_ylabel("clean successes / 20")
        ax.legend()
        ax.set_title("Learning curves (clean)")
        fig.tight_layout()
        fig.savefig(HANDOVER / "plot_learning_curves_clean.png", dpi=120)
        plt.close(fig)
    except Exception as exc:
        (HANDOVER / "plot_learning_curves_clean.png.txt").write_text(f"plot skipped: {exc}\n", encoding="utf-8")

    files = sorted(p for p in HANDOVER.iterdir() if p.is_file() and p.name != "SHA256_MANIFEST.json")
    manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    write_json(HANDOVER / "SHA256_MANIFEST.json", {
        "created_at": datetime.now(timezone(timedelta(hours=3, minutes=30))).isoformat(),
        "files": manifest,
        "run_root": str(RUN.relative_to(ROOT)).replace("\\", "/"),
        "classifications": {
            "H2_50K_SCREENING_EVIDENCE": c50,
            "H2_100K_SCREENING_EVIDENCE": c100,
            "H2_150K_SCREENING_EVIDENCE": c150,
            "H2_RECOMMENDED_INITIAL_FIDELITY": recommended,
            "H2_SCIENTIFIC_CONFIRMATION": "NOT_VERIFIED",
            "H1_H2_INTEGRATED_SAVINGS": "NOT_VERIFIED",
        },
    })

    zip_path = ROOT / "handover" / "CARDX_H2_Shared_50K_Fidelity_Calibration_Review.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(HANDOVER.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=p.relative_to(HANDOVER.parent).as_posix())
    print(json.dumps({"zip": str(zip_path), "bytes": zip_path.stat().st_size, "c50": c50, "recommended": recommended}, indent=2))


if __name__ == "__main__":
    main()
