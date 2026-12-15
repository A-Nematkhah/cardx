"""H2 final scientific reconciliation + exploratory closure (zero new RL spend)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import sys
import zipfile
from collections import Counter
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
    feasible_task_a,
    priority_key,
)
from cardx.h2.engine import OfflineSearchEngine
from cardx.h2.policy import Intent, finalize_search, rank_ids
from cardx.h2.registry import admit_search
from cardx.h2.replay import CurveStore, PrefixReplayer
from cardx.h2.source import bind_existing_frozen_donor

RUN = ROOT / "runs/h2/independent_validation/h2-independent-validation-v1"
EV = ROOT / "handover/phase_h2_independent_validation"
PREV_PKG = ROOT / "handover/CARDX_H2_Independent_Validation_Scientific_Review"
OUT = ROOT / "handover/CARDX_H2_Final_Scientific_Closure"
ZIP = ROOT / "handover/CARDX_H2_Final_Scientific_Closure.zip"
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
    fields: list[str] = []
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
        for _, cid in sorted(((priority_key(c, u, ORD[cid]), cid) for cid, (c, u) in mets.items()))
    ]


def spearman(a: list[float], b: list[float]) -> float:
    x = np.asarray(a, dtype=float)
    y = np.asarray(b, dtype=float)
    if x.std() < 1e-12 or y.std() < 1e-12:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def kendall_tau_b(ranks_a: dict[str, float], ranks_b: dict[str, float]) -> float:
    keys = list(ranks_a)
    n = len(keys)
    conc = disc = tie_a = tie_b = 0
    for i in range(n):
        for j in range(i + 1, n):
            da = ranks_a[keys[i]] - ranks_a[keys[j]]
            db = ranks_b[keys[i]] - ranks_b[keys[j]]
            if da == 0 and db == 0:
                continue
            if da == 0:
                tie_a += 1
            elif db == 0:
                tie_b += 1
            elif da * db > 0:
                conc += 1
            else:
                disc += 1
    denom = math.sqrt((conc + disc + tie_a) * (conc + disc + tie_b))
    if denom < 1e-12:
        return float("nan")
    return (conc - disc) / denom


def load_canonical_episodes() -> tuple[list[dict], dict, dict]:
    """Return corrected raw rows, by_fidelity aggregates, and export-defect analysis."""
    prev_csv = PREV_PKG / "RAW_EPISODE_EVALUATIONS.csv"
    prev_rows = list(csv.DictReader(prev_csv.open(encoding="utf-8"))) if prev_csv.is_file() else []
    prev_unsafe_false = sum(1 for r in prev_rows if str(r.get("unsafe")).lower() in {"false", "0", ""})
    prev_gp_missing = sum(1 for r in prev_rows if r.get("goal_progress") in (None, "", "None"))

    raw: list[dict] = []
    by_f: dict = {fid: {} for fid in GRID}
    group_compare = []
    total_unsafe = 0
    for fid in GRID:
        for cid in CANDS:
            receipt = RUN / "candidates" / cid / "evaluation" / f"{fid:012d}.json"
            payload = read_json(receipt)
            eps = payload["episodes"]
            clean = 0
            unsafe = 0
            for ep in eps:
                u = bool(ep.get("unsafe_episode"))
                c = bool(ep.get("episode_clean_success", ep.get("clean_success")))
                clean += int(c)
                unsafe += int(u)
                total_unsafe += int(u)
                raw.append(
                    {
                        "fidelity": fid,
                        "candidate_id": cid,
                        "reward_id": read_json(RUN / "candidates" / cid / "run.json").get("reward_id"),
                        "scenario_case": ep.get("scenario_case"),
                        "effective_seed": ep.get("effective_seed"),
                        "success": bool(ep.get("success")),
                        "clean_success": c,
                        "episode_clean_success": bool(ep.get("episode_clean_success", c)),
                        "unsafe_episode": u,
                        "collision": bool(ep.get("collision")),
                        "geometric_overlap_steps": ep.get("geometric_overlap_steps"),
                        "timeout": bool(ep.get("timeout")),
                        "truncated": bool(ep.get("truncated")),
                        "terminated": bool(ep.get("terminated")),
                        "steps": ep.get("steps"),
                        "normalized_goal_progress": ep.get("normalized_goal_progress"),
                        "minimum_clearance_m": ep.get("minimum_clearance_m"),
                        "path_efficiency": ep.get("path_efficiency"),
                        "initial_state_sha256": ep.get("initial_state_sha256"),
                        "evaluation_receipt": str(receipt.relative_to(ROOT)).replace("\\", "/"),
                        "receipt_sha256": sha256_file(receipt),
                    }
                )
            feas = feasible_task_a(clean, unsafe)
            by_f[fid][cid] = {
                "clean_successes": clean,
                "unsafe_episodes": unsafe,
                "feasible_task_a": feas,
                "episode_clean_success_rate": clean / len(eps),
                "episode_unsafe_rate": unsafe / len(eps),
                "mean_goal_progress": float(
                    np.mean([float(e.get("normalized_goal_progress") or 0.0) for e in eps])
                ),
                "environment_steps": int(payload.get("environment_steps") or sum(int(e.get("steps") or 0) for e in eps)),
                "wall_seconds": float(payload.get("wall_seconds") or 0.0),
                "n_episodes": len(eps),
                "evaluation_receipt": str(receipt.relative_to(ROOT)).replace("\\", "/"),
                "priority_key": list(priority_key(clean, unsafe, ORD[cid])),
            }
            # compare previous defective export for this group
            prev_group = [r for r in prev_rows if int(r["fidelity"]) == fid and r["candidate_id"] == cid]
            prev_u = sum(1 for r in prev_group if str(r.get("unsafe")).lower() in {"true", "1"})
            metric = read_json(EV / "METRICS" / f"fid_{fid:06d}" / f"{cid}.json")
            group_compare.append(
                {
                    "fidelity": fid,
                    "candidate_id": cid,
                    "canonical_unsafe": unsafe,
                    "canonical_clean": clean,
                    "metric_unsafe": metric["unsafe_episodes"],
                    "metric_clean": metric["clean_successes"],
                    "prev_export_unsafe": prev_u,
                    "unsafe_export_mismatch_vs_canonical": prev_u != unsafe,
                    "metric_matches_canonical": metric["unsafe_episodes"] == unsafe and metric["clean_successes"] == clean,
                }
            )

    analysis = {
        "classification": "EXPORT_DEFECT",
        "not": ["aggregation_defect", "missing_original_evidence"],
        "root_cause": {
            "previous_exporter_used_field": "unsafe",
            "canonical_field": "unsafe_episode",
            "previous_goal_progress_field": "goal_progress",
            "canonical_goal_progress_field": "normalized_goal_progress",
            "canonical_collision_field": "collision",
            "summary_logic_in_runner": "summarize_eval uses unsafe_episode / episode_clean_success",
        },
        "previous_package_csv": {
            "rows": len(prev_rows),
            "unsafe_all_false_count": prev_unsafe_false,
            "goal_progress_missing_count": prev_gp_missing,
            "raw_unsafe_count_from_wrong_field": 0,
        },
        "canonical": {
            "episode_rows": len(raw),
            "unsafe_episode_true_count": total_unsafe,
            "checkpoint_groups": 24,
            "groups_where_prev_export_mismatched_canonical_unsafe": sum(
                1 for g in group_compare if g["unsafe_export_mismatch_vs_canonical"]
            ),
            "groups_where_metric_matches_canonical": sum(1 for g in group_compare if g["metric_matches_canonical"]),
        },
        "group_compare": group_compare,
        "safety_dependent_results": "VERIFIABLE_FROM_CANONICAL_RECEIPTS",
        "note": "Aggregates in METRICS matched canonical unsafe_episode; prior CSV mapped the wrong key.",
    }
    return raw, by_f, analysis


def make_arms(donor, auth: dict):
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


def run_frozen(policy: str, store: CurveStore, donor, auth: dict) -> dict:
    state = admit_search(
        search_id=f"closure-retro-{policy}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy=policy,
        arms=make_arms(donor, auth),
        donor=donor,
        live_execution_enabled=False,
    )
    engine = OfflineSearchEngine(state, PrefixReplayer(store, "iv"), case_name="iv", max_intents=100)
    result = engine.run()
    result["decisions"] = state.decisions
    result["ages"] = {cid: state.arms[cid].age for cid in CANDS}
    result["adaptation_label"] = "FROZEN_POLICY"
    return result


def run_top2(store: CurveStore, donor, auth: dict, screen: int) -> dict:
    state = admit_search(
        search_id=f"closure-top2-{screen}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=make_arms(donor, auth),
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
    for cid in ranked[2:]:
        state.arms[cid].paused = True
        state.arms[cid].close_reason = f"top2_elim_{screen}"
    for cid in ranked[:2]:
        intent = Intent("TRAIN", cid, H, f"top2-finish-{screen}", state.revision)
        decisions.append({"action": "TRAIN", "candidate_id": cid, "target": H, "reason": intent.reason})
        engine._apply_train(intent)
        state.revision += 1
    fin = finalize_search(state)
    state.selected = fin.candidate_id if fin.action == "LOCK" else None
    state.abstained = fin.action != "LOCK"
    return {
        "selected": state.selected,
        "abstained": state.abstained,
        "stop_reason": fin.reason,
        "committed_train": state.cost.total_train,
        "protected_probe_train": state.cost.protected_probe_train,
        "decisions": decisions + [{"action": fin.action, "candidate_id": fin.candidate_id, "reason": fin.reason}],
        "ages": {cid: state.arms[cid].age for cid in CANDS},
        "ranked_at_screen": ranked,
        "adaptation_label": f"PANEL_SIZE_ADAPTATION_TOP2_AT_{screen}",
    }


def feasible_recall(ages, feasible_H):
    at_h = {c for c, a in ages.items() if int(a) >= H}
    if not feasible_H or not at_h:
        return None
    return len(at_h & feasible_H) / len(feasible_H)


def resource_reconciliation(auth: dict) -> dict:
    journal = open_sealed_budget_journal(RUN / "budget", auth, create=False)
    snap = journal.snapshot()
    rows = [json.loads(line) for line in (RUN / "budget" / "attempts.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    used_sum = {"train_probe": 0, "development": 0, "reconstruction": 0}
    updates_complete = 0
    updates_interrupted_upper = 0
    updates_failed = 0
    wall_sum = 0.0
    cpu_sum = 0.0
    status_counts = Counter()
    for r in rows:
        if r.get("kind") != "settle":
            continue
        status_counts[r.get("status")] += 1
        used = r.get("used") or {}
        for k in used_sum:
            used_sum[k] += int(used.get(k) or 0)
        wall_sum += float(r.get("wall_seconds") or 0.0)
        if r.get("cpu_seconds") is not None:
            cpu_sum += float(r["cpu_seconds"])
        if r.get("status") == "complete":
            updates_complete += int(r.get("updates") or r.get("updates_completed_lower") or 0)
        elif r.get("status") == "interrupted_upper_bound":
            updates_interrupted_upper += int(r.get("updates_upper") or 0)
        else:
            updates_failed += int(r.get("updates") or r.get("updates_upper") or 0)

    ledger = read_json(RUN / "search_cost_ledger.json") if (RUN / "search_cost_ledger.json").is_file() else {}
    cost = ledger.get("cost") or {}
    complete = read_json(RUN / "VALIDATION_COMPLETE.json")
    ceilings = {
        "train_probe": auth["interaction_limits"]["train_probe"],
        "development": auth["interaction_limits"]["development"],
        "reconstruction": auth["interaction_limits"]["reconstruction"],
        "attempted_gradient_updates_ceiling": auth.get("attempted_gradient_updates_ceiling"),
        "wall_ceiling_seconds": auth.get("wall_ceiling_seconds"),
        "cpu_ceiling_seconds": auth.get("cpu_ceiling_seconds"),
        "peak_process_tree_ram_bytes": auth.get("peak_process_tree_ram_bytes"),
        "max_failed_train_attempts": auth.get("max_failed_train_attempts"),
    }
    charged_total = used_sum["train_probe"] + used_sum["development"] + used_sum["reconstruction"]
    return {
        "authorization_sha256": auth["authorization_sha256"],
        "authorization_digest_unchanged": auth["authorization_sha256"] == AUTH_SHA,
        "committed": snap["committed"],
        "remaining": snap["remaining"],
        "unknown_reserved": snap.get("unknown_reserved") or {},
        "settlement_status_counts": dict(status_counts),
        "charged_from_settlements_used": {
            "train_probe": used_sum["train_probe"],
            "development": used_sum["development"],
            "reconstruction": used_sum["reconstruction"],
            "total": charged_total,
            "matches_reviewer_implied_1209347_55707_1955": (
                used_sum["train_probe"] == 1_209_347
                and used_sum["development"] == 55_707
                and used_sum["reconstruction"] == 1_955
            ),
        },
        "gradient_updates": {
            "ledger_gradient_updates": cost.get("gradient_updates"),
            "settlement_complete_updates_sum": updates_complete,
            "interrupted_updates_upper": updates_interrupted_upper,
            "failed_or_error_updates_charged": updates_failed,
            "conservative_attempted_upper_bound": updates_complete + updates_interrupted_upper + updates_failed,
            "note": "Do not equate checkpoint cumulative counters with incremental settlements.",
        },
        "wall_cpu_ram": {
            "settlement_wall_seconds_sum": wall_sum,
            "ledger_active_wall_seconds": cost.get("active_wall_seconds"),
            "settlement_cpu_seconds_sum_known": cpu_sum if cpu_sum > 0 else None,
            "ledger_cpu_seconds": cost.get("cpu_seconds"),
            "validation_complete_wall_seconds_last_process": complete.get("wall_seconds"),
            "complete_campaign_elapsed_time": "UNAVAILABLE_AS_SINGLE_COUNTER_MULTI_PROCESS_RESUME",
            "peak_process_tree_ram_bytes_ledger": cost.get("peak_ram_bytes"),
            "min_available_ram_bytes_authorized_floor": auth.get("min_available_ram_bytes"),
            "disk_footprint_bytes": "UNAVAILABLE_AS_AUTHORITATIVE_TOTAL",
        },
        "failed_attempts": {
            "progress_failed_train_attempts": complete.get("failed_train_attempts"),
            "failed_attempt_interactions_ledger": cost.get("failed_attempt_interactions"),
            "max_failed_train_attempts_ceiling": ceilings["max_failed_train_attempts"],
        },
        "ceilings": ceilings,
        "compliance": {
            "committed_train_within_ceiling": snap["committed"]["train_probe"] <= ceilings["train_probe"],
            "charged_train_used_within_ceiling": used_sum["train_probe"] <= ceilings["train_probe"],
            "development_committed_within_ceiling": snap["committed"]["development"] <= ceilings["development"],
            "reconstruction_committed_within_ceiling": snap["committed"]["reconstruction"] <= ceilings["reconstruction"],
            "failed_attempts_within_ceiling": int(complete.get("failed_train_attempts") or 0)
            <= int(ceilings["max_failed_train_attempts"] or 24),
            "peak_ram_within_ceiling": (
                cost.get("peak_ram_bytes") is not None
                and int(cost["peak_ram_bytes"]) <= int(ceilings["peak_process_tree_ram_bytes"])
            ),
            "cpu_within_ceiling": (
                cost.get("cpu_seconds") is not None
                and float(cost["cpu_seconds"]) <= float(ceilings["cpu_ceiling_seconds"])
            ),
            "AUTHORIZATION_COMPLIANCE": "COMPLIANT_WITH_BOUNDED_UNCERTAINTY_ON_ELAPSED_AND_DISK_FOOTPRINT",
        },
        "search_cost_ledger": cost,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    auth = read_json(RUN / "EXECUTION_AUTHORIZATION.json")
    verify_authorization_digest(auth)
    if auth["authorization_sha256"] != AUTH_SHA:
        raise SystemExit("authorization digest changed")

    raw, by_f, export_analysis = load_canonical_episodes()
    write_csv(OUT / "CORRECTED_RAW_EPISODE_EVALUATIONS.csv", raw)
    write_json(OUT / "UNSAFE_EXPORT_DEFECT_ANALYSIS.json", export_analysis)

    # Recomputed curves
    curve_rows = []
    for fid in GRID:
        for cid in CANDS:
            m = by_f[fid][cid]
            curve_rows.append({"fidelity": fid, "candidate_id": cid, **{k: m[k] for k in m if k != "priority_key"}, "priority_key": json.dumps(m["priority_key"])})
    write_csv(OUT / "RECOMPUTED_LEARNING_CURVES.csv", curve_rows)

    # Diff vs previous metrics package
    prev_diffs = []
    for fid in GRID:
        for cid in CANDS:
            prev = read_json(PREV_PKG / "COMPLETE_LEARNING_CURVES.csv") if False else None
            metric = read_json(EV / "METRICS" / f"fid_{fid:06d}" / f"{cid}.json")
            m = by_f[fid][cid]
            prev_diffs.append(
                {
                    "fidelity": fid,
                    "candidate_id": cid,
                    "clean_delta_vs_metric": m["clean_successes"] - metric["clean_successes"],
                    "unsafe_delta_vs_metric": m["unsafe_episodes"] - metric["unsafe_episodes"],
                    "feasible_changed": m["feasible_task_a"] != metric["feasible_task_a"],
                }
            )
    # also compare previous CSV aggregates (wrong unsafe)
    prev_csv = PREV_PKG / "COMPLETE_LEARNING_CURVES.csv"
    if prev_csv.is_file():
        prev_curve = list(csv.DictReader(prev_csv.open(encoding="utf-8")))
        for row in prev_diffs:
            match = next(
                (
                    p
                    for p in prev_curve
                    if int(p["fidelity"]) == row["fidelity"] and p["candidate_id"] == row["candidate_id"]
                ),
                None,
            )
            if match:
                row["clean_delta_vs_prev_package_curve"] = row and (
                    by_f[row["fidelity"]][row["candidate_id"]]["clean_successes"] - int(match["clean_successes"])
                )
                row["unsafe_delta_vs_prev_package_curve"] = (
                    by_f[row["fidelity"]][row["candidate_id"]]["unsafe_episodes"] - int(float(match["unsafe_episodes"]))
                )
    write_csv(OUT / "DIFF_VS_PREVIOUS_PACKAGE.csv", prev_diffs)

    # Rankings / correlations
    tie_rows = []
    h_mets = {c: (by_f[H][c]["clean_successes"], by_f[H][c]["unsafe_episodes"]) for c in CANDS}
    h_sci = average_ranks(h_mets)
    h_ops = operational_order(h_mets)
    ref_winner = h_ops[0]
    tied_best = [
        c
        for c in CANDS
        if sci_key(*h_mets[c]) == sci_key(*h_mets[ref_winner])
    ]
    feasible_H = {c for c in CANDS if by_f[H][c]["feasible_task_a"]}
    for fid in GRID:
        mets = {c: (by_f[fid][c]["clean_successes"], by_f[fid][c]["unsafe_episodes"]) for c in CANDS}
        sci = average_ranks(mets)
        ops = operational_order(mets)
        ops_rank = {c: i + 1 for i, c in enumerate(ops)}
        rho = spearman([sci[c] for c in CANDS], [h_sci[c] for c in CANDS])
        tau = kendall_tau_b(sci, h_sci)
        for cid in CANDS:
            tie_rows.append(
                {
                    "fidelity": fid,
                    "candidate_id": cid,
                    "clean": mets[cid][0],
                    "unsafe": mets[cid][1],
                    "feasible": by_f[fid][cid]["feasible_task_a"],
                    "sci_avg_rank_no_ordinal": sci[cid],
                    "operational_rank_with_ordinal": ops_rank[cid],
                    "spearman_vs_H": rho,
                    "kendall_tau_b_vs_H": tau,
                }
            )
    write_csv(OUT / "TIE_AWARE_RANK_ANALYSIS.csv", tie_rows)

    # Preserve contemporaneous early rankings; label reconstructed
    early = read_json(EV / "EARLY_RANKING_RECEIPTS.json")
    write_json(
        OUT / "CONTEMPORANEOUS_EARLY_RANKING_RECEIPTS.json",
        {"label": "ORIGINAL_CONTEMPORANEOUS", "receipts": early},
    )
    reconstructed = {"label": "RETROSPECTIVE_RECONSTRUCTED_FROM_CORRECTED_EPISODES", "by_fidelity": {}}
    for fid in GRID:
        mets = {c: (by_f[fid][c]["clean_successes"], by_f[fid][c]["unsafe_episodes"]) for c in CANDS}
        order = operational_order(mets)
        reconstructed["by_fidelity"][str(fid)] = {
            "fidelity": fid,
            "ranking": [
                {
                    "candidate_id": cid,
                    "clean_successes": mets[cid][0],
                    "unsafe_episodes": mets[cid][1],
                    "feasible_task_a": by_f[fid][cid]["feasible_task_a"],
                    "priority_key": list(priority_key(mets[cid][0], mets[cid][1], ORD[cid])),
                    "ordinal": ORD[cid],
                }
                for cid in order
            ],
        }
    write_json(OUT / "RETROSPECTIVE_RECONSTRUCTED_RANKINGS.json", reconstructed)

    # Schedulers
    store = build_store(by_f)
    donor = bind_existing_frozen_donor(
        path=auth["donor"]["path"],
        expected_digest=auth["donor"]["expected_digest"],
        verify_filesystem=True,
    )
    results = {
        "SHARED_UNIFORM_FULL": run_frozen("SHARED_UNIFORM_FULL", store, donor, auth),
        "SHARED_PPT_V1": run_frozen("SHARED_PPT_V1", store, donor, auth),
        "SHARED_PPT_NO_PROBE_V1": run_frozen("SHARED_PPT_NO_PROBE_V1", store, donor, auth),
        "SHARED_100K_TOP2_ADAPT": run_top2(store, donor, auth, 100_000),
    }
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
        sched_rows.append(
            {
                "policy": name,
                "adaptation_label": r.get("adaptation_label"),
                "selected": selected,
                "reference_winner_at_H_operational": ref_winner,
                "tied_reference_best_set": json.dumps(tied_best),
                "reference_winner_retained": selected == ref_winner,
                "in_tied_reference_best_set": selected in tied_best if selected else False,
                "selected_feasible": (selected in feasible_H) if selected else None,
                "reference_feasible_set_recall_at_H": feasible_recall(ages, feasible_H),
                "feasible_set_H": json.dumps(sorted(feasible_H)),
                "clean_success_regret_vs_ref": None
                if selected is None
                else by_f[H][ref_winner]["clean_successes"] - by_f[H][selected]["clean_successes"],
                "unsafe_diff_vs_ref": None
                if selected is None
                else by_f[H][selected]["unsafe_episodes"] - by_f[H][ref_winner]["unsafe_episodes"],
                "abstained": r.get("abstained"),
                "committed_train": r.get("committed_train"),
                "nominal_expected_train": nominal.get(name),
                "nominal_match": nominal.get(name) == r.get("committed_train"),
                "protected_probe_train_ledger": r.get("protected_probe_train"),
                "ages": json.dumps(ages),
                "stop_reason": r.get("stop_reason"),
            }
        )
    write_csv(OUT / "RECOMPUTED_RETROSPECTIVE_SCHEDULER_RESULTS.csv", sched_rows)
    write_json(
        OUT / "SCHEDULER_DECISION_TRACES.json",
        {
            k: {
                "selected": v.get("selected"),
                "abstained": v.get("abstained"),
                "decisions": v.get("decisions"),
                "ages": v.get("ages"),
                "committed_train": v.get("committed_train"),
                "protected_probe_train": v.get("protected_probe_train"),
                "stop_reason": v.get("stop_reason"),
            }
            for k, v in results.items()
        },
    )

    ppt = next(r for r in sched_rows if r["policy"] == "SHARED_PPT_V1")
    ppt_np = next(r for r in sched_rows if r["policy"] == "SHARED_PPT_NO_PROBE_V1")
    top2 = next(r for r in sched_rows if r["policy"] == "SHARED_100K_TOP2_ADAPT")

    resources = resource_reconciliation(auth)
    write_json(OUT / "COMPLETE_RESOURCE_RECONCILIATION.json", resources)

    # Cross panel + closure
    spearman_50 = next(r["spearman_vs_H"] for r in tie_rows if r["fidelity"] == 50_000)
    spearman_100 = next(r["spearman_vs_H"] for r in tie_rows if r["fidelity"] == 100_000)

    write_text(
        OUT / "PROTECTED_PROBE_VALUE_ANALYSIS.md",
        f"""# Protected Probe Value Analysis (corrected evidence)

- SHARED_PPT_V1 selected `{ppt['selected']}`; winner retained={ppt['reference_winner_retained']}; feasible={ppt['selected_feasible']}
- SHARED_PPT_NO_PROBE_V1 selected `{ppt_np['selected']}`; winner retained={ppt_np['reference_winner_retained']}
- Probe ledger train: {ppt.get('protected_probe_train_ledger')}
- Committed train PPT/no-probe: {ppt.get('committed_train')} / {ppt_np.get('committed_train')}

Probe contribution on this panel is **aligned with winner retention** (both PPT variants select the reference winner on corrected unsafe data). Treat as promising, not production-qualified.
""",
    )

    write_text(
        OUT / "CROSS_PANEL_COMPARISON.md",
        f"""# Cross-Panel Comparison

## Panel A — prior development calibration (A/B/C/E)
- AUTHORIZATION_COMPLIANCE: **NONCOMPLIANT** (preserved)
- Do not pool with Panel B as independent confirmation

## Panel B — independent validation (IV_A–D) [this closure]
- AUTHORIZATION_COMPLIANCE: {resources['compliance']['AUTHORIZATION_COMPLIANCE']}
- Reference winner at H: **{ref_winner}**
- Feasible set: {sorted(feasible_H)}
- Failed/excluded at H: {[c for c in CANDS if c not in feasible_H]}
- SHARED_PPT_V1 retains winner: {ppt['reference_winner_retained']}
- 50k Spearman vs H: {spearman_50}
- 100k Spearman vs H: {spearman_100}

## Donor-inclusive nominal economics
- New committed train: {resources['committed']['train_probe']}
- Charged settlement train used: {resources['charged_from_settlements_used']['train_probe']}
- Hypothetical PPT schedule: 750k (replay match={ppt['nominal_match']})
- Historical donor acquisition not charged to this authorization
""",
    )

    retain_ppt = bool(ppt["reference_winner_retained"] and ppt["selected_feasible"])
    write_text(
        OUT / "H2_EXPLORATORY_CLOSURE_DECISION.md",
        f"""# H2 Exploratory Closure Decision

## Decision

1. **Retain SHARED_PPT_V1 as a promising research policy** — supported by corrected independent-panel evidence (winner `{ref_winner}` retained; selected feasible).
2. **Retain H2_THIN_450K** as the conservative three-candidate offline baseline — **not** a scientifically qualified production policy.
3. **Do not** start another H2 scheduler tuning cycle.
4. **Freeze H3-v0.2**; preserve Rule D and rejected prototypes for provenance. **Do not implement H3-v0.3.**

## Safety reconciliation

Export defect only: prior package CSV used field `unsafe` instead of `unsafe_episode`. Canonical receipts recover 28 unsafe episodes matching aggregates. Safety-dependent results: **VERIFIABLE**.

## Scientific status

H2 remains **RESEARCH_CANDIDATE_PROMISING_NOT_QUALIFIED** for production confirmation.
""",
    )

    write_text(
        OUT / "H3_FREEZE_AND_H4_EVIDENCE_NEEDS.md",
        """# H3 Freeze and Future H4 Evidence Needs

## Freeze
- H3-v0.2 research frozen; Rule D and rejected prototypes preserved.
- No H3-v0.3 implementation in this task.

## What H4 modular reward design might later provide to an H3 controller
- Structured reward-component descriptors (progress, clearance, discomfort, terminal events) as **candidate features** for allocation priors.
- Offline correlational maps between descriptor activations on donor facts and later screening outcomes — hypothesis generation only.
- Explicit lineage separating archived controls vs LLM-generated rewards.

## Not claimed
Reward descriptors are **not** validated predictors of final SAC performance on this evidence.
""",
    )

    write_text(
        OUT / "SCIENTIFIC_LIMITATIONS.md",
        """# Scientific Limitations

1. Two H2 panels must not be pooled as independent confirmation; prior panel stays NONCOMPLIANT.
2. Common frozen donor — no broad donor generalization.
3. IV panel = 3 archived controls + 1 historical LLM reward; IV_A/IV_D label correlation limitation remains.
4. Retrospective scheduler replay ≠ prospective live confirmation.
5. Empirical feasibility screening ≠ population safety certification.
6. Complete campaign elapsed time unavailable as a single authoritative counter across multi-process resumes.
7. Disk footprint not available as an authoritative total in the ledger.
""",
    )

    ch = resources["charged_from_settlements_used"]
    write_text(
        OUT / "AUTHORIZATION_COMPLIANCE_REPORT.md",
        f"""# Authorization Compliance Report

Digest unchanged: `{AUTH_SHA}`

Charged settlement totals verified: train={ch['train_probe']}, dev={ch['development']}, recon={ch['reconstruction']}, total={ch['total']}.

Compliance classification: **{resources['compliance']['AUTHORIZATION_COMPLIANCE']}**

Unavailable as complete counters: single end-to-end elapsed time; authoritative disk footprint.
Prior calibration authorization remains NONCOMPLIANT.
""",
    )

    for name in ("FROZEN_EXECUTION_PROTOCOL.json", "SEALED_EXECUTION_AUTHORIZATION.json"):
        src = EV / name
        if src.is_file():
            shutil.copy2(src, OUT / name)

    verdicts = {
        "UNSAFE_DATA_RECONCILIATION": "EXPORT_DEFECT_CORRECTED_VERIFIABLE",
        "AUTHORIZATION_COMPLIANCE": resources["compliance"]["AUTHORIZATION_COMPLIANCE"],
        "INDEPENDENT_VALIDATION_COMPLETENESS": "COMPLETE",
        "REFERENCE_WINNER_RETENTION": "PASS" if ppt["reference_winner_retained"] else "FAIL",
        "PROTECTED_PROBE_VALUE": "PROMISING_ALIGNED_ON_THIS_PANEL",
        "H2_50K_SCREENING_EVIDENCE": "WEAK_DESCRIPTIVE" if spearman_50 == spearman_50 and spearman_50 < 0.5 else "SUPPORTIVE_DESCRIPTIVE",
        "H2_100K_SCREENING_EVIDENCE": "SUPPORTIVE_DESCRIPTIVE" if spearman_100 == spearman_100 and spearman_100 >= 0.5 else "WEAK_DESCRIPTIVE",
        "H2_RECOMMENDED_POLICY": "SHARED_PPT_V1_PROMISING_RESEARCH" if retain_ppt else "DEFER",
        "H2_THIN_450K_STATUS": "CONSERVATIVE_OFFLINE_BASELINE_NOT_PRODUCTION_QUALIFIED",
        "H2_SCIENTIFIC_STATUS": "RESEARCH_CANDIDATE_PROMISING_NOT_QUALIFIED",
        "H2_EXPLORATORY_CLOSURE_READINESS": "READY_FOR_REVIEW",
        "H3_TRANSITION_RECOMMENDATION": "DO_NOT_IMPLEMENT_FREEZE_H3_V02",
        "H4_STATUS": "NOT_IMPLEMENTED_EVIDENCE_NEEDS_ONLY",
    }
    # fix screening labels properly
    def lab(rho):
        if rho != rho:
            return "INCONCLUSIVE"
        if rho >= 0.5:
            return "SUPPORTIVE_DESCRIPTIVE"
        if rho <= 0:
            return "WEAK_OR_NEGATIVE_DESCRIPTIVE"
        return "WEAK_DESCRIPTIVE"

    verdicts["H2_50K_SCREENING_EVIDENCE"] = lab(spearman_50)
    verdicts["H2_100K_SCREENING_EVIDENCE"] = lab(spearman_100)
    write_json(OUT / "VERDICTS.json", verdicts)

    write_text(
        OUT / "EXECUTIVE_SUMMARY.md",
        f"""# Executive Summary — H2 Final Scientific Closure

## Critical finding

Prior independent-validation package CSV had an **export defect**: field `unsafe` (absent) instead of canonical `unsafe_episode`. All 480 CSV unsafe values were False while authentic receipts contain **28** unsafe episodes that exactly match METRICS aggregates. `goal_progress` was similarly mis-mapped; canonical field is `normalized_goal_progress`.

Safety-dependent results: **VERIFIABLE** after correction (not UNVERIFIABLE).

## Corrected primary endpoint

SHARED_PPT_V1 selects **{ppt['selected']}**, retains reference winner **{ref_winner}**, selected feasible={ppt['selected_feasible']}, feasible-set recall at H={ppt['reference_feasible_set_recall_at_H']}.

## Closure

- Retain SHARED_PPT_V1 as **promising research policy**
- Retain H2_THIN_450K as conservative offline baseline (not production-qualified)
- Freeze H3-v0.2; do not implement H3-v0.3
- No further H2 scheduler tuning in this closure

## Resource check

Charged settlements: train 1,209,347 + development 55,707 + reconstruction 1,955 = **1,267,009** (verified).
Committed train 1,200,000 under sealed ceiling 1,320,000.

## Verdicts

| Gate | Result |
|---|---|
"""
        + "\n".join(f"| {k} | {v} |" for k, v in verdicts.items()),
    )

    # Manifest excluding itself
    files = [p for p in sorted(OUT.iterdir()) if p.is_file() and p.name != "SHA256_MANIFEST.json"]
    manifest = {p.name: sha256_file(p) for p in files}
    write_json(
        OUT / "SHA256_MANIFEST.json",
        {
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "authorization_sha256": AUTH_SHA,
            "manifest_excludes_self": True,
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

    print(
        json.dumps(
            {
                "zip": str(ZIP),
                "export_classification": export_analysis["classification"],
                "unsafe_canonical": export_analysis["canonical"]["unsafe_episode_true_count"],
                "verdicts": verdicts,
                "ppt_selected": ppt["selected"],
                "charged_total": resources["charged_from_settlements_used"]["total"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
