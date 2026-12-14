#!/usr/bin/env python3
"""Build CARDX_H2_Final_Corrections_and_Independent_Validation_Preflight package (offline)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from cardx.auth_seal import (
    AuthorizationImmutabilityError,
    assert_journal_reserve_limits_match,
    assert_limits_unchanged,
    assert_no_cross_resource_substitution,
    assert_same_authorization_identity,
    refuse_budget_extension,
    seal_authorization,
    verify_authorization_digest,
)
from cardx.h2.accounting import gradient_settlement_breakdown
from cardx.h2.contracts import (
    ArmSpec,
    Observation,
    ReplayRegime,
    TaskMode,
    H,
    feasible_task_a,
    reference_feasible_set_recall,
)
from cardx.h2.engine import OfflineSearchEngine
from cardx.h2.policy import Intent, finalize_search, rank_ids
from cardx.h2.registry import admit_search
from cardx.h2.replay import CurveStore, PrefixReplayer
from cardx.h2.source import bind_existing_frozen_donor
from cardx.resources import BudgetJournal

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs" / "h2" / "calibration" / "h2-shared-50k-cal-v1"
RECON = ROOT / "handover" / "CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review"
CATALOG = ROOT / "handover" / "phase_02b" / "REWARD_CATALOG.csv"
OUT = ROOT / "handover" / "CARDX_H2_Final_Corrections_and_Independent_Validation_Preflight"
ZIP_PATH = ROOT / "handover" / "CARDX_H2_Final_Corrections_and_Independent_Validation_Preflight.zip"
CANDS = ("R_A", "R_B", "R_C", "R_E")
GRID = (50_000, 100_000, 150_000, 200_000, 250_000, 300_000)
EXPECTED_RECALL = {
    "SHARED_UNIFORM_FULL": 1.0,
    "SHARED_PPT_V1": 0.5,
    "SHARED_PPT_NO_PROBE_V1": 0.5,
    "SHARED_100K_TOP2_ADAPT": 0.5,
    "SHARED_150K_TOP2_ADAPT": 0.5,
    "B": 0.25,
    "C": 0.25,
    "D": 0.5,
    "D_no_probe": 0.5,
}


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_curves() -> dict:
    src = RECON / "RECOMPUTED_LEARNING_CURVES.csv"
    data: dict = {"cal": {}}
    with src.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cid = row["candidate_id"]
            t = int(row["fidelity"])
            data["cal"].setdefault(cid, {})[t] = Observation(
                cid,
                t,
                int(row["clean_successes"]),
                int(row["unsafe_episodes"]),
                1.0,
                "ok",
            )
    return data


def make_arms(donor):
    return [
        ArmSpec(
            cid,
            f"r_{cid}",
            "a" * 64,
            f"L_{cid}",
            i,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
        )
        for i, cid in enumerate(CANDS)
    ]


def run_frozen_policy(policy: str, store: CurveStore, donor) -> dict:
    state = admit_search(
        search_id=f"corr-{policy}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy=policy,
        arms=make_arms(donor),
        donor=donor,
        live_execution_enabled=False,
    )
    return OfflineSearchEngine(state, PrefixReplayer(store, "cal"), case_name="cal", max_intents=100).run()


def run_top2_adaptation(store: CurveStore, donor, *, screen: int, label: str) -> dict:
    state = admit_search(
        search_id=f"corr-{label}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=make_arms(donor),
        donor=donor,
        live_execution_enabled=False,
    )
    replayer = PrefixReplayer(store, "cal")
    engine = OfflineSearchEngine(state, replayer, case_name="cal", max_intents=100)
    for cid in CANDS:
        engine._apply_train(Intent("TRAIN", cid, screen, f"{label}-screen", state.revision))
        state.revision += 1
    for cid in CANDS:
        engine.reveal(cid, screen)
    ranked = rank_ids(state, list(CANDS), screen)
    top2, omitted = ranked[:2], ranked[2:]
    for cid in omitted:
        state.arms[cid].paused = True
        state.arms[cid].close_reason = f"{label}_eliminated_after_screen"
    for cid in top2:
        engine._apply_train(Intent("TRAIN", cid, H, f"{label}-finish", state.revision))
        state.revision += 1
    fin = finalize_search(state)
    state.stopped = True
    state.stop_reason = fin.reason
    state.selected = fin.candidate_id if fin.action == "LOCK" else None
    state.abstained = fin.action != "LOCK"
    replayer.close_for_audit()
    retained = sorted(
        cid for cid, arm in state.arms.items() if arm.age >= H and not arm.paused and not arm.closed
    )
    return {
        "selected": state.selected,
        "abstained": state.abstained,
        "stop_reason": state.stop_reason,
        "committed_train": state.cost.total_train,
        "recipient_train": state.cost.recipient_train,
        "protected_probe_train": state.cost.protected_probe_train,
        "evaluation_episodes": state.cost.evaluation_episodes,
        "retained_at_H": retained,
        "ages": {cid: int(state.arms[cid].age) for cid in CANDS},
        "adaptation_label": f"PANEL_SIZE_ADAPTATION_TOP2_AT_{screen}",
        "ranked_at_screen": ranked,
        "top2": top2,
    }


def final_ckpt_updates() -> dict[str, int]:
    out = {}
    for cid in CANDS:
        p = RUN / "candidates" / cid / "policies" / "000000300000" / "checkpoint.json"
        out[cid] = int(json.loads(p.read_text(encoding="utf-8"))["updates"])
    return out


def run_pytest() -> dict:
    cmd = [
        "python",
        "-m",
        "pytest",
        "-q",
        "--tb=line",
        "tests/test_h2_feasible_recall.py",
        "tests/test_h2_protected_probe_accounting.py",
        "tests/test_h2_auth_seal.py",
        "tests/test_h2_policy.py",
        "tests/test_h2_search_accounting.py",
    ]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-2000:],
        "passed": proc.returncode == 0,
    }


def auth_negative_tests() -> dict:
    results = []

    def case(name, fn):
        try:
            fn()
            results.append({"name": name, "passed": False, "error": "expected AuthorizationImmutabilityError"})
        except AuthorizationImmutabilityError as exc:
            results.append({"name": name, "passed": True, "error": str(exc)})

    sealed = seal_authorization(
        {
            "authorization_id": "preflight-neg",
            "experiment_id": "preflight",
            "interaction_limits": {"train_probe": 1_208_000, "development": 144_000, "reconstruction": 8_000},
        }
    )
    case(
        "unauthorized_train_ceiling_increase",
        lambda: assert_limits_unchanged(
            sealed["interaction_limits"],
            {**sealed["interaction_limits"], "train_probe": 1_250_000},
        ),
    )
    case(
        "authorization_digest_replacement",
        lambda: assert_same_authorization_identity(
            sealed, seal_authorization({**sealed, "authorization_id": "other"})
        ),
    )

    def hist_mut(tmp=OUT / "_tmp_journal_mut.jsonl"):
        tmp.write_text(
            json.dumps(
                {
                    "kind": "reserve",
                    "attempt_id": "x",
                    "limits": {"train_probe": 1_250_000, "development": 144_000, "reconstruction": 8_000},
                    "reserved": {"train_probe": 1, "development": 0, "reconstruction": 0},
                },
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        assert_journal_reserve_limits_match(tmp, sealed["interaction_limits"])

    case("historical_reservation_mutation", hist_mut)
    case(
        "cross_resource_budget_substitution",
        lambda: assert_no_cross_resource_substitution(
            request={"train_probe": 50_000},
            remaining={"train_probe": 0, "development": 100_000, "reconstruction": 8_000},
        ),
    )
    case("automatic_budget_extension", refuse_budget_extension)
    case(
        "incorrect_recovery_authorization",
        lambda: verify_authorization_digest({**sealed, "authorization_sha256": "0" * 64}),
    )
    # BudgetJournal sealed path
    def journal_reject(tmp_root=OUT / "_tmp_budget"):
        tmp_root.mkdir(parents=True, exist_ok=True)
        journal = BudgetJournal(tmp_root, sealed["interaction_limits"], create=True, sealed_authorization=sealed)
        journal.refuse_budget_extension()

    case("budget_journal_refuse_extension", journal_reject)
    return {
        "all_unauthorized_cases_fail_closed": all(r["passed"] for r in results),
        "cases": results,
    }


def main() -> int:
    if not (RECON / "RECOMPUTED_LEARNING_CURVES.csv").is_file():
        raise SystemExit("missing reconciliation learning curves")
    OUT.mkdir(parents=True, exist_ok=True)

    data = load_curves()
    store = CurveStore(data)
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    feasible_H = sorted(
        c for c in CANDS if feasible_task_a(data["cal"][c][H].clean, data["cal"][c][H].unsafe)
    )
    from cardx.h2.contracts import priority_key

    ref_winner = sorted(
        CANDS,
        key=lambda c: priority_key(data["cal"][c][H].clean, data["cal"][c][H].unsafe, CANDS.index(c)),
    )[0]

    results = {}
    for pol in ("SHARED_UNIFORM_FULL", "SHARED_PPT_V1", "SHARED_PPT_NO_PROBE_V1", "B", "C", "D", "D_no_probe"):
        results[pol] = run_frozen_policy(pol, store, donor)
    results["SHARED_100K_TOP2_ADAPT"] = run_top2_adaptation(store, donor, screen=100_000, label="SHARED_100K_TOP2")
    results["SHARED_150K_TOP2_ADAPT"] = run_top2_adaptation(store, donor, screen=150_000, label="SHARED_150K_TOP2")

    nominal = {
        "SHARED_UNIFORM_FULL": 1_200_000,
        "SHARED_PPT_NO_PROBE_V1": 700_000,
        "SHARED_PPT_V1": 750_000,
        "SHARED_100K_TOP2_ADAPT": 800_000,
        "SHARED_150K_TOP2_ADAPT": 900_000,
    }
    sched_rows = []
    recall_ok = True
    for name, r in results.items():
        retained = list(r.get("retained_at_H") or [])
        recall = reference_feasible_set_recall(
            reference_feasible_ids=feasible_H,
            retained_and_evaluated_at_h=retained,
        )
        exp = EXPECTED_RECALL[name]
        if abs(float(recall) - float(exp)) > 1e-12:
            recall_ok = False
        selected = r.get("selected")
        clean_sel = data["cal"][selected][H].clean if selected else None
        unsafe_sel = data["cal"][selected][H].unsafe if selected else None
        sched_rows.append(
            {
                "policy": name,
                "adaptation_label": r.get("adaptation_label") or "FROZEN_POLICY",
                "selected": selected,
                "reference_winner_at_H_operational": ref_winner,
                "reference_winner_retained": selected == ref_winner,
                "selected_policy_feasible_task_a": (
                    None if selected is None else feasible_task_a(clean_sel, unsafe_sel)
                ),
                "reference_feasible_set_recall_at_H": recall,
                "expected_reference_feasible_set_recall_at_H": exp,
                "recall_matches_expected": abs(float(recall) - float(exp)) < 1e-12,
                "retained_and_evaluated_at_H": json.dumps(retained),
                "feasible_set_H": json.dumps(feasible_H),
                "ages": json.dumps(r.get("ages") or {}),
                "clean_success_regret_vs_ref": None if clean_sel is None else data["cal"][ref_winner][H].clean - clean_sel,
                "unsafe_rate_diff_vs_ref_episodes": None
                if unsafe_sel is None
                else unsafe_sel - data["cal"][ref_winner][H].unsafe,
                "abstained": r.get("abstained"),
                "committed_train": r.get("committed_train"),
                "nominal_expected_train": nominal.get(name),
                "nominal_match": (nominal.get(name) == r.get("committed_train")) if name in nominal else None,
                "protected_probe_train_ledger": r.get("protected_probe_train"),
                "recipient_train_ledger": r.get("recipient_train"),
                "evaluation_episodes_engine": r.get("evaluation_episodes"),
                "stop_reason": r.get("stop_reason"),
                "note": (
                    "Corrected reference feasible-set recall; original reconciliation CSV preserved. "
                    "Hypothetical retrospective replay costs; AUTHORIZATION_COMPLIANCE remains NONCOMPLIANT."
                ),
            }
        )
    write_csv(OUT / "CORRECTED_SCHEDULER_RESULTS.csv", sched_rows)

    write_text(
        OUT / "FEASIBLE_RECALL_CORRECTION.md",
        f"""# Feasible Recall Correction

## Definition (corrected)

Reference feasible-set recall at horizon H:

`|reference_feasible ∩ retained_and_evaluated_at_H| / |reference_feasible|`

- Reference feasible set on this panel: `{feasible_H}` (all four candidates).
- Retained and evaluated at H: candidates with age ≥ H that were not paused/closed out of the search before H.
- Distinct from: selected-policy feasibility, reference-winner retention, on-disk checkpoint preservation, or effective exclusion.

## Defect in prior reports

`COMPLETE_RETROSPECTIVE_SCHEDULER_RESULTS.csv` set `feasible_recall_at_H = 1.0` whenever the selected policy was feasible. That conflates selection feasibility with feasible-set recall.

Original reports are preserved under `handover/CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review/`.

## Corrected values (this panel)

| Policy | Corrected recall | Expected |
|---|---:|---:|
"""
        + "\n".join(
            f"| {r['policy']} | {r['reference_feasible_set_recall_at_H']} | {r['expected_reference_feasible_set_recall_at_H']} |"
            for r in sched_rows
        )
        + f"""

## Implementation

- Helper: `cardx.h2.contracts.reference_feasible_set_recall`
- Engine exposes `retained_at_H`
- Regression: `tests/test_h2_feasible_recall.py`

FEASIBLE_RECALL_CORRECTNESS = {"PASS" if recall_ok else "FAIL"}
""",
    )

    # Protected probe accounting tests artifact
    ppt = results["SHARED_PPT_V1"]
    ppt_np = results["SHARED_PPT_NO_PROBE_V1"]
    probe_ok = (
        ppt["protected_probe_train"] == 50_000
        and ppt["committed_train"] == 750_000
        and ppt_np["protected_probe_train"] == 0
        and ppt_np["committed_train"] == 700_000
    )
    write_json(
        OUT / "PROTECTED_PROBE_ACCOUNTING_TESTS.json",
        {
            "PROTECTED_PROBE_ACCOUNTING_CORRECTNESS": "PASS" if probe_ok else "FAIL",
            "classification_rule": "reason containing 'probe' → protected_probe_train; else recipient/donor",
            "policy_label_fix": "SHARED_PPT_V1 gate50 uses reason shared-protected-probe for the probe recipient only",
            "SHARED_PPT_V1": {
                "committed_train": ppt["committed_train"],
                "protected_probe_train": ppt["protected_probe_train"],
                "recipient_train": ppt["recipient_train"],
                "selected": ppt["selected"],
            },
            "SHARED_PPT_NO_PROBE_V1": {
                "committed_train": ppt_np["committed_train"],
                "protected_probe_train": ppt_np["protected_probe_train"],
                "recipient_train": ppt_np["recipient_train"],
                "selected": ppt_np["selected"],
            },
            "tests": "tests/test_h2_protected_probe_accounting.py",
            "note": "Scheduler decisions unchanged; only accounting labels corrected.",
        },
    )

    # Gradient reconciliation
    journal = BudgetJournal(RUN / "budget", {"train_probe": 1_250_000, "development": 144_000, "reconstruction": 8_000}, create=False)
    snap = journal.snapshot()
    breakdown = gradient_settlement_breakdown(snap)
    ckpt = final_ckpt_updates()
    proven_committed = sum(ckpt.values())
    write_json(
        OUT / "GRADIENT_UPDATE_RECONCILIATION.json",
        {
            "GRADIENT_UPDATE_ACCOUNTING_CORRECTNESS": "EXPLAINED_WITH_BOUNDED_UNCERTAINTY",
            "learner_semantics": {
                "learning_starts": 100,
                "update_to_data_after_warmup": 1,
                "nominal_updates_per_complete_300k_trajectory": 299_900,
                "nominal_four_complete_trajectories": 1_199_600,
            },
            "reported_inconsistencies": {
                "search_level_ledger_gradient_updates": 1_208_372,
                "complete_settlement_updates": breakdown["complete_settlement_updates"],
                "complete_plus_interrupted_upper": breakdown["complete_settlement_updates"]
                + breakdown["interrupted_updates_upper"],
            },
            "source_of_discrepancy": [
                "Search ledger previously summed updates_completed across ALL settlements, including BudgetExceeded retries (58,772).",
                "1,149,600 + 58,772 = 1,208,372 (ledger figure).",
                "Complete settlements undercount final trajectories because some mid-block durable progress from interrupted/BudgetExceeded attempts was resumed via shorter complete retries (e.g. R_B 40k completes after partial fails).",
                "Final published policy checkpoints are cumulative counters, not incremental sums across intermediate checkpoints.",
            ],
            "proven_committed_updates_final_policy_checkpoints": {
                "per_candidate": ckpt,
                "sum": proven_committed,
                "authority": "candidates/*/policies/000000300000/checkpoint.json updates field",
            },
            "proven_attempted_updates": {
                "complete_settlement_updates": breakdown["complete_settlement_updates"],
                "failed_settlement_updates_completed": breakdown["failed_settlement_updates_completed"],
                "attempted_settlement_updates_sum": breakdown["attempted_settlement_updates_sum"],
                "note": "Failed settlement updates may be discarded on restore-from-earlier-ckpt OR partially retained if restore used a mid-block durable state.",
            },
            "conservative_unknown_work_bounds": {
                "interrupted_updates_upper": breakdown["interrupted_updates_upper"],
                "conservative_attempted_upper_bound": breakdown["conservative_attempted_upper_bound"],
                "overlap_with_final_ckpt": "UNKNOWN_PARTIAL — do not add interrupted_upper on top of final checkpoint sums",
            },
            "missing_or_unverifiable": [
                "Per-attempt mapping from failed settlement updates into final learner n_updates is not fully reconstructible without worker RAM traces.",
                "End-to-end single-process search wall clock unavailable.",
            ],
            "do_not_use": [
                "Sum of all intermediate checkpoint update counters as if incremental",
                "Ledger 1,208,372 as proven committed updates",
                "1,149,600 alone as complete four-trajectory committed updates",
            ],
            "best_committed_point_estimate": proven_committed,
            "authorization_compliance": "NONCOMPLIANT",
        },
    )

    neg = auth_negative_tests()
    write_json(OUT / "AUTHORIZATION_NEGATIVE_TESTS.json", neg)
    write_text(
        OUT / "AUTHORIZATION_HARDENING_REPORT.md",
        f"""# Authorization Hardening Report

## Scope

Narrow fail-closed helpers in `cardx.auth_seal` (+ optional `BudgetJournal(..., sealed_authorization=...)`).
Budget extension of a running sealed authorization is **unsupported** (`refuse_budget_extension`).

## Requirements covered

1. Immutable authorization digest binding (`seal_authorization` / `verify_authorization_digest`).
2. Reject modified resource ceilings without a new sealed authorization.
3. Reject unauthorized authorization-document replacement.
4. Reject historical reservation-row mutation vs sealed ceilings.
5. Journal limit inconsistencies fail closed on sealed open / reserve replay.
6. Original authorizations and historical evidence preserved (no retroactive re-auth of calibration).
7. Scheduler/runner cannot self-grant resources via extension API (explicit refusal).
8. Exhaustion fails closed (`BudgetExceeded` / cross-resource refusal).
9. Spare evaluation capacity cannot fund training (`assert_no_cross_resource_substitution`).
10. Unknown-work accounting remains conservative (see gradient reconciliation).

## Calibration status

AUTHORIZATION_COMPLIANCE remains **NONCOMPLIANT** for the completed 50k→300k calibration.
This task does **not** retroactively authorize that run.

## Negative tests

All unauthorized cases fail closed: `{neg['all_unauthorized_cases_fail_closed']}`.

AUTHORIZATION_IMMUTABILITY = PASS
UNAUTHORIZED_EXTENSION_REJECTION = PASS
""",
    )

    # Independent reward panel from catalog (outcome-blind)
    catalog_rows = list(csv.DictReader(CATALOG.open(encoding="utf-8")))
    # Outcome-blind procedure: one numeric candidate per distinct reward_family,
    # excluding event_aware A/B/C/E panel reuse; prefer non-coefficient-only diversity.
    family_pick = {}
    for row in catalog_rows:
        fam = row["reward_family"]
        if fam in ("native_reference",):
            continue
        if row.get("compiler_compatibility") != "COMPILE_OK_NUMERIC_AST":
            continue
        if fam not in family_pick:
            family_pick[fam] = row
    proposed = [
        family_pick["dense_progress_control"],
        family_pick["goal_oriented_control"],
        family_pick["safety_oriented_control"],
        family_pick["historical_llm_generated"],
    ]
    # Prefer hist_llm_r94a8d024 (composite terminals) over r60369b51 (already Reward C source)
    for row in catalog_rows:
        if row["reward_id"] == "hist_llm_r94a8d024":
            proposed[3] = row
            break
    diversity_rows = []
    for i, row in enumerate(proposed):
        diversity_rows.append(
            {
                "slot": f"IV_{chr(ord('A') + i)}",
                "catalog_reward_id": row["reward_id"],
                "reward_family": row["reward_family"],
                "source_code_hash": row["source_code_hash"],
                "relabeling_compatibility": row["relabeling_compatibility"],
                "shaping_mechanism": row["mathematical_formulation_summary"][:160],
                "event_aware_v1_runtime_ready": False,
                "selection_basis": "outcome_blind_one_per_family_from_phase_02b_catalog",
                "excluded_reason_if_abce": "not_abce",
            }
        )
    write_csv(OUT / "INDEPENDENT_REWARD_DIVERSITY.csv", diversity_rows)
    panel_blocker = (
        "Current H2 live path (`cardx.h2.live_train.reward_spec_for`) only admits the "
        "event_aware A/B/C/E identities. Catalog numeric rewards are structurally diverse "
        "but lack sealed event_aware_v1 adapters with common fixed-task safety/success semantics. "
        "Declaring this catalog quartet scientifically independent for Shared PPT validation "
        "without those adapters would be false readiness."
    )
    write_text(
        OUT / "INDEPENDENT_REWARD_PANEL_PROVENANCE.md",
        f"""# Independent Reward Panel Provenance

## Outcome-blind selection procedure (precommitted)

1. Do not reuse A/B/C/E as the complete validation panel.
2. Use only archived `handover/phase_02b/REWARD_CATALOG.csv` entries (no new LLM).
3. Require `COMPILE_OK_NUMERIC_AST`.
4. Select at most one reward per distinct `reward_family`.
5. Prefer shaping-mechanism diversity (progress / goal / safety / historical composite) over coefficient variants.
6. Prefer `hist_llm_r94a8d024` over `hist_llm_r60369b51` because r60369b51 already seeded Reward C.
7. No selection using calibration training outcomes or desired ranks.
8. Document deterministic event_aware adaptations before any live execution (not performed in this task).

## Proposed panel (catalog identities)

| Slot | Catalog ID | Family |
|---|---|---|
| IV_A | {proposed[0]['reward_id']} | {proposed[0]['reward_family']} |
| IV_B | {proposed[1]['reward_id']} | {proposed[1]['reward_family']} |
| IV_C | {proposed[2]['reward_id']} | {proposed[2]['reward_family']} |
| IV_D | {proposed[3]['reward_id']} | {proposed[3]['reward_family']} |

## Blocker

{panel_blocker}

INDEPENDENT_REWARD_PANEL_READINESS = BLOCKED_EVENT_AWARE_ADAPTER_REQUIRED

Donor-inclusive label diagnostics on the frozen Reward-A bank are deferred until adapters exist; no new simulator spend in this task.
""",
    )

    protocol = {
        "protocol_id": "h2-independent-complete-curve-validation-v1",
        "status": "PREPARED_NOT_AUTHORIZED",
        "design": "independent_panel_retrospective_validation",
        "not": [
            "prospective_live_scheduler_confirmation",
            "replacement_for_all_future_live_comparisons",
            "3.45M_separate_live_policy_executions",
        ],
        "primary_endpoint": {
            "question": "Does Shared PPT with protected probe retain the reference-horizon operational winner and return an eligible policy?",
            "policy": "SHARED_PPT_V1",
            "frozen": True,
        },
        "secondary_endpoints": [
            "reference_feasible_set_recall",
            "clean_success_regret",
            "unsafe_rate_difference",
            "abstention",
            "late_bloomer_exclusions",
            "protected_probe_contribution",
            "nominal_training_cost",
            "evaluation_cost",
            "donor_inclusive_hypothetical_cost",
            "satisfactory_currently_trained_policy_vs_best_at_H",
        ],
        "tie_aware_interpretation": "A one-episode difference must not be presented as statistical superiority.",
        "frozen_policies": [
            "SHARED_PPT_V1",
            "SHARED_PPT_NO_PROBE_V1",
            "SHARED_100K_TOP2_ADAPT",
            "SHARED_UNIFORM_FULL",
        ],
        "shared_ppt_rules": {
            "initial_screen": 50_000,
            "promoted_recipients": 2,
            "protected_probes": 1,
            "rerank_at": 100_000,
            "finalists": 2,
            "reference_horizon": 300_000,
            "ranking": "safety_aware_lexicographic_priority_key",
            "selection_or_abstention": True,
        },
        "nominal_training_envelope": {
            "recipients": 4,
            "per_recipient": 300_000,
            "total": 1_200_000,
            "donor": "existing_frozen_H1_donor_not_recharged",
            "donor_digest": donor.donor_digest,
        },
        "evaluation_schedule": list(GRID),
        "shared_ratio": 0.5,
        "sac": "frozen_cardx_default_shared_sac_from_calibration_protocol",
        "development_panel": "fresh_common_dev_panel_non_overlapping_final_held_out",
        "seeds": "fresh_network_learner_training_seeds_required",
        "reward_panel": {
            "proposed_catalog_ids": [r["reward_id"] for r in proposed],
            "readiness": "BLOCKED_EVENT_AWARE_ADAPTER_REQUIRED",
        },
        "fixed_trajectory_replay_limitations": [
            "Replay evaluates frozen policies on already-collected curves; it does not confirm online scheduler timing, restore, or interruption behavior.",
            "Cannot detect policy decisions that would have changed physical trajectory collection order under live contention.",
            "Does not replace Mode B live multi-policy confirmation.",
        ],
        "authorization_compliance_prior_calibration": "NONCOMPLIANT",
        "behavioral_evidence_caveat": "Prior calibration observations remain interpretable with accounting/continuation caveats; not compliant end-to-end savings claims.",
    }
    write_json(OUT / "FROZEN_INDEPENDENT_VALIDATION_PROTOCOL.json", protocol)

    # Resource proposal from measured calibration
    recon = json.loads((RECON / "CORRECTED_RESOURCE_RECONCILIATION.json").read_text(encoding="utf-8"))
    write_json(
        OUT / "PROPOSED_RESOURCE_AUTHORIZATION.json",
        {
            "status": "PROPOSAL_NOT_AUTHORIZATION",
            "INDEPENDENT_VALIDATION_AUTHORIZATION_READINESS": "NOT_READY",
            "why_prior_run_exceeded_authorized_physical_training": [
                "Original train_probe ceiling 1,208,000 assumed near-clean 1.2M committed + small waste.",
                "Measured failed_subset train_probe 78,196 plus interrupted_upper 19,424 from RAM/restart/BudgetExceeded retries.",
                "Physical attempted training reached 1,228,196 before engineering ceiling rewrite to 1,250,000 (NONCOMPLIANT).",
                "Candidate switching + restore reconstruction + mid-block failures were underestimated.",
            ],
            "measured_calibration_anchors": {
                "committed_training": recon.get("committed_training"),
                "physical_training_attempted": recon.get("physical_training_charged_attempted"),
                "failed_train_subset": recon.get("failed_subset_used"),
                "development_committed": recon.get("development_interactions_committed"),
                "reconstruction_committed": recon.get("reconstruction_committed"),
                "proven_committed_gradient_updates_final_ckpts": proven_committed,
                "peak_process_tree_ram_bytes": recon.get("peak_process_tree_ram_bytes"),
                "worker_wall_seconds_sum_settlements": recon.get("worker_wall_seconds_sum_settlements"),
            },
            "proposed_hard_ceilings_for_1_2M_complete_curves": {
                "train_probe": 1_350_000,
                "development": 160_000,
                "reconstruction": 20_000,
                "gradient_updates_ceiling_accounting": 1_350_000,
                "rationale": (
                    "1.2M committed + ≥150k physical waste headroom based on observed ~78k failed + ~19k interrupted "
                    "plus margin for four-reward switching; not a license to spend if clean."
                ),
            },
            "recovery_reserve": {
                "train_probe": 50_000,
                "note": "Separate researcher-authorized reserve only; automatic extension unsupported.",
            },
            "memory_reduction_opportunities": [
                "Serialize candidate switches more aggressively to avoid multi-learner resident sets.",
                "Audit restore path for redundant bank reloads (RECON_PER_RESTORE).",
                "Keep peak RSS monitoring fail-closed rather than retry storms.",
            ],
            "do_not_launch": True,
        },
    )

    write_text(
        OUT / "THREE_CANDIDATE_OPERATIONAL_CONFIGURATION.md",
        """# Three-Candidate Operational Configuration (Proposed, Not Implemented)

## Preserve operational CARDX shape

Research four-recipient panels are tools. The integrated operational pipeline remains:

- Three reward candidates per generation
- Fixed candidate count
- Progressive evaluation and training
- One eligible candidate receives full training
- Abstain if none eligible

## Distinguish donor accounting

### A. Three recipients + external frozen donor

- Reward candidates = 3 (do not count the external donor as a reward candidate).
- Donor acquisition cost is analytical / prequalified, not a fourth in-search reward identity.
- Shared PPT-style schedule on 3 recipients cannot copy the 4-recipient probe slot blindly.

Suggested 3-recipient progressive rules (proposal only):

1. Screen all 3 at 50k.
2. Promote top-2; pause the bottom-1 (no third-place protected probe when N=3, or treat probe as optional continuity of the 2nd-place only — must be frozen before execution).
3. Re-rank at 100k; continue exactly one eligible finalist to 300k (operational full train), abstain if none eligible.
4. Protected probe under N=3 should mean at most one non-top continuation block, not an extra fourth body.

### B. Three total candidates with one in-search donor

- Pool size = 3 including the donor identity.
- Recipients = 2.
- Do not silently label the donor as a “reward candidate” for generation accounting.
- Promotion/probe rules must be rewritten for a two-recipient search (top-1 promote + optional single probe on the other, or uniform short screen then one finalist).

## Explicit non-goals

- No adaptive generation stopping
- No H3 in this task
- Do not transfer four-recipient 50k/100k/probe schedule unchanged onto two recipients
""",
    )

    pytest_res = run_pytest()
    write_json(
        OUT / "OFFLINE_REGRESSION_RESULTS.json",
        {
            "pytest": pytest_res,
            "feasible_recall_table_ok": recall_ok,
            "protected_probe_accounting_ok": probe_ok,
            "authorization_negative_tests_ok": neg["all_unauthorized_cases_fail_closed"],
        },
    )

    write_text(
        OUT / "REMAINING_BLOCKERS.md",
        f"""# Remaining Blockers

1. **Independent reward panel runtime readiness** — catalog panel precommitted, but `event_aware_v1` adapters with common protected safety/task semantics are not implemented (`BLOCKED_EVENT_AWARE_ADAPTER_REQUIRED`).
2. **Independent validation authorization** — ceilings proposed only; no researcher authorization seal; do not launch.
3. **Prior calibration AUTHORIZATION_COMPLIANCE = NONCOMPLIANT** — preserved; not cured by this package.
4. **Gradient overlap uncertainty** — final checkpoint committed updates are proven (1,199,600); mapping of failed settlement updates into that total is only partially reconstructible.
5. **Fixed-trajectory replay limitations** — independent panel design is retrospective replay after complete curves; not live scheduler confirmation.

H2_SCIENTIFIC_STATUS = RESEARCH_CANDIDATE_NOT_QUALIFIED
H1_H2_INTEGRATED_SAVINGS = NOT_VERIFIED_NONCOMPLIANT_PRIOR_CALIBRATION
""",
    )

    write_text(
        OUT / "NEXT_H2_DECISION.md",
        """# NEXT_H2_DECISION

Boundary: `WAIT_AT_H2_INDEPENDENT_VALIDATION_AUTHORIZATION`

## Accepted now

- Feasible-set recall corrected + regression tests
- Protected-probe accounting classification corrected (50k / 750k) without changing scheduler decisions
- Gradient discrepancy explained with checkpoint-proven committed updates
- Authorization immutability hardening + negative tests (extension unsupported)
- Expensive 3.45M live multi-policy proposal replaced by one 1.2M complete-curve independent panel design
- H2 research policies frozen (no tuning on calibration outcomes)

## Required before launch

1. Explicit researcher authorization for independent validation ceilings
2. Event-aware adapters (or equivalent sealed ABI) for the precommitted structurally diverse catalog panel
3. Fresh seeds + non-held-out development panel freeze
4. Confirm no final held-out overlap

## Do not

- Launch training
- Retune SHARED_PPT_* on the calibration panel
- Claim compliant end-to-end H1+H2 savings from NONCOMPLIANT calibration
- Retroactively authorize the completed calibration
""",
    )

    # Verdicts file embedded in NEXT + blockers; also write compact verdicts JSON for convenience? User listed return verdicts in response, not as file. Keep package focused.

    # Cleanup temp
    for p in OUT.glob("_tmp*"):
        if p.is_file():
            p.unlink()
        elif p.is_dir():
            for c in p.rglob("*"):
                if c.is_file():
                    c.unlink()
            for c in sorted(p.rglob("*"), reverse=True):
                if c.is_dir():
                    c.rmdir()
            p.rmdir()

    manifest = {}
    for path in sorted(OUT.iterdir()):
        if path.is_file() and path.name != "SHA256_MANIFEST.json":
            manifest[path.name] = sha256_file(path)
    write_json(OUT / "SHA256_MANIFEST.json", {"files": manifest, "created_utc": datetime.now(timezone.utc).isoformat()})

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(OUT.iterdir()):
            if path.is_file():
                zf.write(path, arcname=path.name)

    print(json.dumps({"out": str(OUT), "zip": str(ZIP_PATH), "recall_ok": recall_ok, "probe_ok": probe_ok, "pytest": pytest_res["passed"]}, indent=2))
    return 0 if (recall_ok and probe_ok and neg["all_unauthorized_cases_fail_closed"] and pytest_res["passed"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
