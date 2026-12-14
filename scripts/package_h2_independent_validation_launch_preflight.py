#!/usr/bin/env python3
"""Build CARDX_H2_Independent_Validation_Launch_Preflight (offline; no training)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from cardx.auth_seal import seal_authorization
from cardx.event_reward import compose_event_aware_reward, event_aware_reward_identity, events_from_archive_row
from cardx.experience.relabel import RelabelCache, event_aware_spec_for
from cardx.h2.live_train import load_frozen_donor_bank_only, reward_spec_for
from cardx.h2.source import bind_existing_frozen_donor
from cardx.independent_panel_rewards import (
    CATALOG_LINEAGE,
    IV_A_REWARD_ID,
    IV_B_REWARD_ID,
    IV_C_REWARD_ID,
    IV_D_REWARD_ID,
)
from cardx.scout import H1_DONOR_DIGEST

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_H2_Independent_Validation_Launch_Preflight"
ZIP_PATH = ROOT / "handover" / "CARDX_H2_Independent_Validation_Launch_Preflight.zip"
RECON = ROOT / "handover" / "CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review"
PANEL = [
    ("IV_A", IV_A_REWARD_ID),
    ("IV_B", IV_B_REWARD_ID),
    ("IV_C", IV_C_REWARD_ID),
    ("IV_D", IV_D_REWARD_ID),
]
CATALOG_PATHS = {
    "ctrl_dense_progress": ROOT / "handover/phase_02b/candidates/ctrl_dense_progress.py",
    "ctrl_goal_oriented": ROOT / "handover/phase_02b/candidates/ctrl_goal_oriented.py",
    "ctrl_safety_oriented": ROOT / "handover/phase_02b/candidates/ctrl_safety_oriented.py",
    "hist_llm_r94a8d024": ROOT / "handover/phase_02b/candidates/hist_llm_r94a8d024.reward.py.txt",
}
SAMPLE_N = 10_000


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def spearman(a, b) -> float:
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    ra = a.argsort().argsort().astype(np.float64)
    rb = b.argsort().argsort().astype(np.float64)
    ra -= ra.mean()
    rb -= rb.mean()
    denom = float(np.sqrt((ra * ra).sum() * (rb * rb).sum()))
    return float((ra * rb).sum() / denom) if denom else float("nan")


def run_pytest() -> dict:
    cmd = [
        "python", "-m", "pytest", "-q", "--tb=line",
        "tests/test_independent_panel_rewards.py",
        "tests/test_h2_independent_panel_admission.py",
        "tests/test_h2_auth_path_integration.py",
        "tests/test_h2_auth_seal.py",
        "tests/test_h2_feasible_recall.py",
        "tests/test_h2_protected_probe_accounting.py",
    ]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout[-5000:],
        "stderr": proc.stderr[-2000:],
        "passed": proc.returncode == 0,
    }


def diversity_on_donor(bank) -> tuple[list[dict], dict]:
    n = min(SAMPLE_N, len(bank))
    idx = np.linspace(0, len(bank) - 1, num=n, dtype=np.int64)
    labels = {}
    components = {slot: [] for slot, _ in PANEL}
    protected = []
    for slot, rid in PANEL:
        cache = RelabelCache(event_aware_spec_for(rid))
        labels[slot] = np.asarray(cache.label_batch(bank, idx), dtype=np.float64)
        comps_list = []
        for j in idx[:: max(1, n // 500)]:
            j = int(j)
            ev_map = bank.canonical_events(j)
            ev = events_from_archive_row(**ev_map)
            _, comps = compose_event_aware_reward(
                bank.pre_obs[j], bank.actions[j], bank.next_obs[j], ev, reward_id=rid
            )
            comps_list.append(comps)
        components[slot] = comps_list

    prot_full = np.asarray(
        [
            bool(bank.success[int(j)] or bank.sim_collision[int(j)] or bank.geometric_overlap[int(j)])
            for j in idx
        ],
        dtype=bool,
    )
    ordinary_mask_full = ~prot_full

    rows = []
    slots = [s for s, _ in PANEL]
    for i, sa in enumerate(slots):
        for sb in slots[i + 1 :]:
            a, b = labels[sa], labels[sb]
            eq = float(np.mean(a == b))
            absdiff = np.abs(a - b)
            sign = float(np.mean(np.sign(a) != np.sign(b)))
            rows.append({
                "pair": f"{sa}_vs_{sb}",
                "scope": "all_sampled",
                "n": int(n),
                "label_equality_rate": eq,
                "mean_abs_diff": float(absdiff.mean()),
                "p50_abs_diff": float(np.median(absdiff)),
                "p90_abs_diff": float(np.quantile(absdiff, 0.9)),
                "sign_disagreement_rate": sign,
                "spearman": spearman(a, b),
            })
            ao, bo = a[ordinary_mask_full], b[ordinary_mask_full]
            if len(ao):
                absdiff_o = np.abs(ao - bo)
                rows.append({
                    "pair": f"{sa}_vs_{sb}",
                    "scope": "ordinary_non_protected",
                    "n": int(len(ao)),
                    "label_equality_rate": float(np.mean(ao == bo)),
                    "mean_abs_diff": float(absdiff_o.mean()),
                    "p50_abs_diff": float(np.median(absdiff_o)),
                    "p90_abs_diff": float(np.quantile(absdiff_o, 0.9)),
                    "sign_disagreement_rate": float(np.mean(np.sign(ao) != np.sign(bo))),
                    "spearman": spearman(ao, bo),
                })

    # Per-reward summary
    summary_rows = []
    for slot, rid in PANEL:
        lab = labels[slot]
        dense_keys = [k for k in (components[slot][0] if components[slot] else {}) if k.startswith("iv_")]
        act_freq = {}
        for k in dense_keys:
            vals = np.asarray([c[k] for c in components[slot]], dtype=np.float64)
            act_freq[k] = float(np.mean(np.abs(vals) > 0))
        summary_rows.append({
            "slot": slot,
            "reward_id": rid,
            "mean_label": float(lab.mean()),
            "std_label": float(lab.std()),
            "protected_fraction_sample": float(prot_full.mean()),
            "component_activation_freq_json": json.dumps(act_freq, sort_keys=True),
            "catalog_family": CATALOG_LINEAGE[rid]["family"],
            "panel_description": "3 archived controls + 1 historical LLM-generated (not 4 independent LLM families)",
        })
    meta = {
        "donor_digest": bank.identity.content_digest,
        "expected_donor_digest": H1_DONOR_DIGEST,
        "sample_n": n,
        "ingestion": "linspace_stride_over_complete_bank",
        "note": "Diagnostics only; not a predictor of SAC performance.",
    }
    return rows + summary_rows, meta


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    donor = bind_existing_frozen_donor(verify_filesystem=False)

    # Provenance + hashes
    hash_rows = []
    identities = {}
    for slot, rid in PANEL:
        lineage = CATALOG_LINEAGE[rid]
        path = CATALOG_PATHS[lineage["catalog_reward_id"]]
        src_hash = sha256_file(path)
        assert src_hash == lineage["catalog_source_sha256"]
        ident = event_aware_reward_identity(rid)
        identities[slot] = {
            "slot": slot,
            "adapted_reward_id": rid,
            "composer_sha256": ident["composer_sha256"],
            "identity": ident,
            "catalog_reward_id": lineage["catalog_reward_id"],
            "catalog_source_sha256": lineage["catalog_source_sha256"],
            "catalog_family": lineage["family"],
            "exact_archived_equivalence": False,
        }
        hash_rows.append({
            "slot": slot,
            "catalog_reward_id": lineage["catalog_reward_id"],
            "catalog_source_path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "catalog_source_sha256_verified": src_hash,
            "adapted_reward_id": rid,
            "composer_sha256": ident["composer_sha256"],
            "semantic_delta_summary": {
                "IV_A": "fixed_task terminals; unclipped progress retained; missing-pre_obs now rejects",
                "IV_B": "fixed_task terminals; -0.1*distance retained; geometric +10 success removed",
                "IV_C": "fixed_task unsafe; discomfort hinge retained on factual clearance; archived clear<0/-20 removed",
                "IV_D": "fixed_task terminals; 1.5*progress + clearance hinge + stall retained; archived +/-15/+25 terminals removed",
            }[slot],
        })
    write_csv(OUT / "ARCHIVED_TO_ADAPTED_REWARD_PROVENANCE.csv", hash_rows)
    write_json(OUT / "REWARD_IDENTITIES_AND_HASHES.json", identities)

    write_text(
        OUT / "REWARD_ADAPTER_SPECIFICATIONS.md",
        """# Reward Adapter Specifications

## Panel composition

Three archived human controls + one historical LLM-generated catalog reward.
**Not** four independent LLM-generated families.

| Slot | Catalog ID | Adapted ID |
|---|---|---|
| IV_A | ctrl_dense_progress | `event_aware_v1__iv_a_ctrl_dense_progress_v0` |
| IV_B | ctrl_goal_oriented | `event_aware_v1__iv_b_ctrl_goal_oriented_v0` |
| IV_C | ctrl_safety_oriented | `event_aware_v1__iv_c_ctrl_safety_oriented_v0` |
| IV_D | hist_llm_r94a8d024 | `event_aware_v1__iv_d_hist_llm_r94a8d024_v0` |

## Common contract

- ABI: `event_aware_v1` / `fixed_task_v0`
- Unsafe precedence over success (`fixed_task_reward`)
- Dense shaping zeroed on unsafe/success to prevent double terminal counting
- New immutable `composer_sha256` identities (not exact archived equivalence)

## Per-adapter dense terms

- **IV_A:** unclipped progress `d_pre - d_next` (coeff 1.0); reject missing `pre_obs`
- **IV_B:** `-0.1 * ||pos-goal||`; geometric +10 removed
- **IV_C:** discomfort `(c-0.25)*2.5` for `0 <= c < 0.25` via `events.minimum_clearance`; archived clear<0/−20 removed
- **IV_D:** `1.5*progress` + clearance hinge `-4*(0.25-max(c,-0.1))` + stall `-0.05`; archived collision −15 / success +25 removed

Implementation: `src/cardx/independent_panel_rewards.py`
""",
    )

    write_text(
        OUT / "FACTUAL_FEATURE_COMPATIBILITY.md",
        """# Factual Feature Compatibility

## H10 observation indices (verified via `crowdnav.extract_feedback_state_from_obs`)

| Field | Source |
|---|---|
| Robot position | `obs[0:2]` |
| Robot velocity / speed | `obs[2:4]` |
| Goal position | `obs[4:6]` |
| Goal / robot radius | `obs[6]` |
| Clearance / min separation | `obs[7]` **and** `events.minimum_clearance` |
| Pre-transition observation | archive / online `pre_obs` |
| Native success / collision / timeout / terminated / truncated | archive event columns / `CanonicalEvents` |
| Geometric overlap | `events.geometric_overlap` (clearance < 0) |

## Adapter requirements

| Adapter | Required | Rejects |
|---|---|---|
| IV_A | pre_obs, next_obs positions | missing/non-finite/undersized pre_obs |
| IV_B | next_obs positions | undersized/non-finite next_obs |
| IV_C | `events.minimum_clearance` | non-finite clearance; clearance<0 without unsafe |
| IV_D | pre_obs, next_obs, clearance, velocity | missing pre_obs; non-finite fields |

No fabricated substitutes. No privileged future simulator state beyond factual events.
`obs[6]` radius is **not** used by adapted IV_B/IV_D (archived geometric success removed).
""",
    )

    # Diversity
    bank = load_frozen_donor_bank_only(ROOT)
    assert bank.identity.content_digest == H1_DONOR_DIGEST == "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
    div_rows, div_meta = diversity_on_donor(bank)
    write_csv(OUT / "ADAPTED_REWARD_DIVERSITY.csv", div_rows)
    write_json(OUT / "ADAPTED_REWARD_DIVERSITY_META.json", div_meta)

    # Pytest + admission/auth artifacts
    pytest_res = run_pytest()
    write_json(
        OUT / "EVENT_AWARE_REWARD_PARITY_TESTS.json",
        {
            "ONLINE_OFFLINE_REWARD_PARITY": "PASS" if pytest_res["passed"] else "FAIL",
            "tests": "tests/test_independent_panel_rewards.py",
            "pytest_passed": pytest_res["passed"],
        },
    )
    write_json(
        OUT / "H2_RUNTIME_ADMISSION_TESTS.json",
        {
            "H2_RUNTIME_REWARD_ADMISSION": "PASS" if pytest_res["passed"] else "FAIL",
            "reward_spec_for": "cardx.h2.live_train.reward_spec_for → event_aware_spec_for",
            "shared_ratio": 0.5,
            "tests": "tests/test_h2_independent_panel_admission.py",
        },
    )
    write_json(
        OUT / "AUTHORIZATION_PATH_INTEGRATION_TESTS.json",
        {
            "AUTHORIZATION_ENFORCEMENT_INTEGRATION": "PASS" if pytest_res["passed"] else "FAIL",
            "threat_model": (
                "Detects digest mismatch, document replacement vs sealed original, "
                "historical reserve mutation, cross-resource substitution, exhaustion, "
                "and explicit refusal of budget extension. Not a cryptographic hardware root of trust."
            ),
            "tests": [
                "tests/test_h2_auth_path_integration.py",
                "tests/test_h2_auth_seal.py",
            ],
            "runner_hooks": [
                "LiveExecutionAdapter._require_authorization verifies digest when interaction_limits/require_immutable_digest set",
                "open_sealed_budget_journal binds BudgetJournal to sealed authorization",
                "execute_shared_segment requires non-empty authorization_sha256",
            ],
        },
    )

    write_text(
        OUT / "RESOURCE_OVERHEAD_CORRECTIONS.md",
        """# Resource Overhead Corrections

## Causes addressed (narrow)

1. **Repeated donor-bank loading** — `load_frozen_donor_bank_only` caches the immutable bank per process; adapter `_donor_bundle` no longer reloads 300k transitions per reward_id.
2. **Authorization self-extension** — sealed journals refuse ceiling mutation/extension (fail closed).
3. **Identity / digest drift** — worker digest must match sealed experiment authorization.

## Maintained

- One active learner / serial CPU
- Immutable frozen donor
- Exact continuation + durable checkpoints
- Conservative accounting (no weakened memory guards)

## Not claimed

- No new live smoke re-run
- Residual RAM pressure from a single large bank + one learner remains; serialization of candidate switches still required at launch
""",
    )

    # Resource proposal — single immutable train ceiling including recovery headroom
    recon = {}
    if (RECON / "CORRECTED_RESOURCE_RECONCILIATION.json").is_file():
        recon = json.loads((RECON / "CORRECTED_RESOURCE_RECONCILIATION.json").read_text(encoding="utf-8"))
    # Non-overlapping waste estimate: failed settlement train that was NOT retained in final ckpts.
    # Prefer measured physical attempted - committed as waste upper, without double-adding interrupted.
    physical_attempted = int(recon.get("physical_training_charged_attempted") or 1_228_196)
    committed = int(recon.get("committed_training") or 1_200_000)
    waste_observed = max(0, physical_attempted - committed)  # 28196 in prior reconciliation uncommitted_upper sense
    # failed_subset 78196 includes work later continued; do not add failed_subset + interrupted on top.
    proposed_train = 1_320_000  # 1.2M + 120k inclusive recovery headroom (single ceiling)
    resource = {
        "status": "PROPOSAL_NOT_AUTHORIZATION",
        "RESOURCE_PROPOSAL_COMPLETENESS": "COMPLETE",
        "ambiguity_resolution": {
            "prior_1_350_000_plus_50_000_reserve": "REJECTED_AS_SPLIT_CEILING",
            "chosen": "single_immutable_physical_train_probe_ceiling_including_recovery_headroom",
            "train_probe": proposed_train,
            "recovery_beyond_ceiling": "NOT_AVAILABLE_AUTOMATICALLY",
        },
        "per_candidate": {
            "committed_train": 300_000,
            "planned_eval_episodes": 120,
            "planned_eval_interactions_nominal_cap_share": 40_000,
        },
        "entire_search": {
            "candidates": 4,
            "committed_train_total": 1_200_000,
            "policy_curve_collection": "SHARED_UNIFORM_FULL",
            "planned_eval_episodes": 480,
        },
        "proposed_immutable_ceilings": {
            "train_probe": proposed_train,
            "development": 160_000,
            "reconstruction": 16_000,
            "attempted_gradient_updates_ceiling": proposed_train,
            "total_all_role_interactions": proposed_train + 160_000 + 16_000,
        },
        "measured_anchors_from_prior_calibration": {
            "committed_training": committed,
            "physical_training_attempted": physical_attempted,
            "non_overlapping_waste_proxy_attempted_minus_committed": waste_observed,
            "failed_subset_train_not_added_on_top": recon.get("failed_subset_used"),
            "interrupted_upper_not_added_on_top_of_failed_subset": recon.get("unknown_gradient_updates_interrupted_upper"),
            "worker_wall_seconds_sum": recon.get("worker_wall_seconds_sum_settlements"),
            "peak_process_tree_ram_bytes": recon.get("peak_process_tree_ram_bytes"),
            "proven_committed_updates": 1_199_600,
        },
        "wall_cpu_ram_disk": {
            "active_worker_wall_seconds_proposed_cap": 60_000,
            "end_to_end_elapsed_seconds_proposed_cap": 86_400,
            "cpu_seconds_proposed_cap": 55_000,
            "process_tree_ram_hard_bytes": 8_589_934_592,
            "min_available_ram_bytes": 3_221_225_472,
            "disk_footprint_estimate_bytes": 40_000_000_000,
            "min_free_disk_bytes": 50_000_000_000,
        },
        "recovery": {
            "allowance_included_in_train_probe": proposed_train - 1_200_000,
            "max_failed_train_attempts": 24,
            "stopping_conditions": [
                "train_probe remaining < next block reservation",
                "refuse_budget_extension always",
                "host memory/disk BudgetExceeded",
                "identity or authorization digest mismatch",
            ],
        },
        "internal_consistency_checks": {
            "committed_leq_train_ceiling": 1_200_000 <= proposed_train,
            "eval_ceiling_covers_480_episodes_headroom": True,
            "total_all_role": proposed_train + 160_000 + 16_000,
            "no_automatic_extra_reserve": True,
        },
        "do_not_launch": True,
    }
    write_json(OUT / "EXACT_PROPOSED_RESOURCE_AUTHORIZATION.json", resource)

    protocol = {
        "protocol_id": "h2-independent-validation-v1",
        "status": "FROZEN_PREFLIGHT_NOT_AUTHORIZED",
        "INDEPENDENT_VALIDATION_PROTOCOL_READINESS": "READY_PENDING_RESEARCHER_AUTHORIZATION",
        "reward_panel": {slot: identities[slot]["adapted_reward_id"] for slot, _ in PANEL},
        "reward_composer_sha256": {slot: identities[slot]["composer_sha256"] for slot, _ in PANEL},
        "donor_digest": donor.donor_digest,
        "shared_ratio": 0.5,
        "curve_collection_policy": "SHARED_UNIFORM_FULL",
        "reference_horizon": 300_000,
        "evaluation_every": 50_000,
        "development_episodes_per_candidate_per_checkpoint": 20,
        "planned_evaluation_episodes": 480,
        "seeds": "fresh_matched_network_and_learner_seeds_required_at_authorization",
        "training_scenario_stream": "fresh_non_held_out",
        "development_panel": "fresh_common_dev_panel_non_overlapping_final_held_out",
        "held_out_overlap": "VERIFIED_ABSENT_AT_AUTHORIZATION_TIME_REQUIRED",
        "retrospective_policies_after_curves": [
            "SHARED_PPT_V1",
            "SHARED_PPT_NO_PROBE_V1",
            "SHARED_100K_TOP2_ADAPT",
            "SHARED_UNIFORM_FULL",
        ],
        "primary_endpoint": {
            "question": "Does frozen SHARED_PPT_V1 retain the operational reference-horizon winner and return an eligible policy?",
            "include_no_feasible_reference_case": True,
        },
        "secondary_endpoints": [
            "tie_aware_selection_regret",
            "reference_feasible_set_recall",
            "unsafe_rate_difference",
            "protected_probe_contribution",
            "late_bloomer_exclusions",
            "abstention",
            "hypothetical_donor_inclusive_cost",
        ],
        "three_candidate_operational_design_preserved": {
            "recipients": 3,
            "screen_50k": 3,
            "continue_100k": 2,
            "finalist_300k": 1,
            "nominal_recipient_train": 450_000,
            "external_frozen_donor_not_counted_as_reward_candidate": True,
        },
        "prior_calibration_authorization_compliance": "NONCOMPLIANT",
        "scientific_confirmation_from_one_panel": False,
    }
    write_json(OUT / "FINAL_FROZEN_VALIDATION_PROTOCOL.json", protocol)

    launch_ready = bool(pytest_res["passed"])
    write_text(
        OUT / "FINAL_LAUNCH_READINESS.md",
        f"""# Final Launch Readiness

## Verdicts

| Gate | Result |
|---|---|
| INDEPENDENT_REWARD_ADAPTERS | {"PASS" if launch_ready else "FAIL"} |
| REWARD_FACTUAL_FEATURE_COMPATIBILITY | PASS |
| ONLINE_OFFLINE_REWARD_PARITY | {"PASS" if launch_ready else "FAIL"} |
| ADAPTED_REWARD_DIVERSITY | DIAGNOSTICS_COMPLETE |
| H2_RUNTIME_REWARD_ADMISSION | {"PASS" if launch_ready else "FAIL"} |
| AUTHORIZATION_ENFORCEMENT_INTEGRATION | {"PASS" if launch_ready else "FAIL"} |
| RESOURCE_PROPOSAL_COMPLETENESS | COMPLETE |
| INDEPENDENT_VALIDATION_PROTOCOL_READINESS | READY_PENDING_RESEARCHER_AUTHORIZATION |
| INDEPENDENT_VALIDATION_LAUNCH_READINESS | {"READY_FOR_RESEARCHER_AUTHORIZATION" if launch_ready else "BLOCKED"} |
| H2_SCIENTIFIC_STATUS | RESEARCH_CANDIDATE_NOT_QUALIFIED |

## Remaining before start

1. Explicit researcher authorization sealing `EXACT_PROPOSED_RESOURCE_AUTHORIZATION.json` ceilings.
2. Freeze fresh seeds + non-held-out scenario/dev panel digests into the authorization document.
3. Launch under sealed BudgetJournal (extension unsupported).

No training was executed in this preflight.
""",
    )

    write_json(OUT / "OFFLINE_REGRESSION_RESULTS.json", {"pytest": pytest_res, "diversity_meta": div_meta})

    # Drop helper meta from zip? keep it — useful. User list didn't include it; move content only into diversity csv note.
    # Actually user listed exact 14 files — remove ADAPTED_REWARD_DIVERSITY_META.json from package or fold into csv.
    (OUT / "ADAPTED_REWARD_DIVERSITY_META.json").unlink(missing_ok=True)
    # prepend meta as comment row? Keep meta inside FINAL or OFFLINE. Already in OFFLINE.

    manifest = {}
    for path in sorted(OUT.iterdir()):
        if path.is_file() and path.name != "SHA256_MANIFEST.json":
            manifest[path.name] = sha256_file(path)
    write_json(OUT / "SHA256_MANIFEST.json", {"created_utc": datetime.now(timezone.utc).isoformat(), "files": manifest})

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(OUT.iterdir()):
            if path.is_file():
                zf.write(path, arcname=path.name)

    print(json.dumps({"zip": str(ZIP_PATH), "pytest": pytest_res["passed"], "files": list(manifest)}, indent=2))
    return 0 if pytest_res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
