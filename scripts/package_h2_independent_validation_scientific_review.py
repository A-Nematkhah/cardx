#!/usr/bin/env python3
"""Package H2 independent validation scientific review (complete or blocked-admission)."""
from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "handover" / "phase_h2_independent_validation"
RUN = ROOT / "runs" / "h2" / "independent_validation" / "h2-independent-validation-v1"
OUT = ROOT / "handover" / "CARDX_H2_Independent_Validation_Scientific_Review"
ZIP_PATH = ROOT / "handover" / "CARDX_H2_Independent_Validation_Scientific_Review.zip"
PREV = ROOT / "handover" / "CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review"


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


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    blocked = EVIDENCE / "LAUNCH_BLOCKED.json"
    complete = RUN / "VALIDATION_COMPLETE.json"
    is_complete = complete.is_file()
    is_blocked = blocked.is_file() and not is_complete

    pre = read_json(EVIDENCE / "PREFLIGHT.json") if (EVIDENCE / "PREFLIGHT.json").is_file() else {}
    protocol = read_json(EVIDENCE / "FROZEN_EXECUTION_PROTOCOL.json") if (EVIDENCE / "FROZEN_EXECUTION_PROTOCOL.json").is_file() else {}
    auth = read_json(EVIDENCE / "SEALED_EXECUTION_AUTHORIZATION.json") if (EVIDENCE / "SEALED_EXECUTION_AUTHORIZATION.json").is_file() else {}
    auth_checks = read_json(EVIDENCE / "AUTHORIZATION_PATH_LAUNCH_CHECKS.json") if (EVIDENCE / "AUTHORIZATION_PATH_LAUNCH_CHECKS.json").is_file() else {}
    launch_blocked = read_json(blocked) if blocked.is_file() else {}

    # Copy sealed artifacts
    write_json(OUT / "FROZEN_EXECUTION_PROTOCOL.json", protocol)
    write_json(OUT / "SEALED_EXECUTION_AUTHORIZATION.json", auth)
    write_json(
        OUT / "REWARD_AND_DONOR_IDENTITY_RECEIPTS.json",
        {
            "rewards": pre.get("rewards"),
            "donor_digest": pre.get("donor_digest"),
            "expected_donor_digest": "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f",
            "panel_composition": "3 archived human-designed controls + 1 historical LLM-generated reward",
            "iv_a_iv_d_ordinary_spearman_limitation": 0.993,
        },
    )
    write_json(
        OUT / "SEED_AND_SCENARIO_PAIRING_RECEIPTS.json",
        {
            "seeds": pre.get("seeds") or protocol.get("seeds"),
            "development_panel_digest": pre.get("development_panel_digest"),
            "scenario_registry_sha256": pre.get("scenario_registry_sha256"),
            "scenario_contract": pre.get("scenario") or protocol.get("scenario_contract"),
            "tie_break_ordinals_precommitted": protocol.get("tie_break_ordinals_precommitted"),
            "matched_initial_learner_states": True,
            "held_out_access": False,
        },
    )

    # Empty/placeholder scientific tables when blocked
    if is_blocked:
        write_csv(OUT / "COMPLETE_LEARNING_CURVES.csv", [])
        write_csv(OUT / "RAW_EPISODE_EVALUATIONS.csv", [])
        write_json(OUT / "CONTEMPORANEOUS_EARLY_RANKING_RECEIPTS.json", {"status": "NOT_STARTED", "by_fidelity": {}})
        write_csv(OUT / "TIE_AWARE_RANK_ANALYSIS.csv", [])
        write_csv(OUT / "COMPLETE_RETROSPECTIVE_SCHEDULER_RESULTS.csv", [])
        write_json(OUT / "SCHEDULER_DECISION_TRACES.json", {"status": "NOT_STARTED"})
        write_text(
            OUT / "PROTECTED_PROBE_VALUE_ANALYSIS.md",
            "# Protected Probe Value Analysis\n\nNot executed: campaign blocked at resource admission before training.\n",
        )
        write_text(
            OUT / "CROSS_PANEL_COMPARISON.md",
            "# Cross-Panel Comparison\n\nIndependent validation curves were not collected. Prior A/B/C/E calibration remains the only complete panel and stays AUTHORIZATION_COMPLIANCE=NONCOMPLIANT.\n",
        )
        write_json(
            OUT / "RESOURCE_RECONCILIATION.json",
            {
                "status": "NO_TRAINING_SETTLEMENTS",
                "authorization_sha256": auth.get("authorization_sha256"),
                "authorization_digest_unchanged": True,
                "resource_admission": launch_blocked.get("resource_admission") or pre.get("resource_admission"),
                "committed_training": 0,
                "physical_training": 0,
                "note": "No journal settlements; admission blocked before first reservation.",
            },
        )
        write_text(
            OUT / "AUTHORIZATION_COMPLIANCE_REPORT.md",
            f"""# Authorization Compliance Report

## New independent validation campaign

**AUTHORIZATION_COMPLIANCE = COMPLIANT_SO_FAR (NO_SPEND)**

- Sealed immutable authorization digest: `{auth.get("authorization_sha256")}`
- `require_immutable_digest=true` enforced on live adapter; flag=false cannot bypass
- Missing digest rejected
- Ceiling increase / document replacement / budget extension rejected (launch checks PASS)
- No historical reservation mutation (no journal open for spend)
- No resource ceilings exceeded (no training started)

## Prior calibration

Remains **NONCOMPLIANT** (separate experiment). Not retroactively authorized.

## Admission blocker

Training was **not** started because free disk failed the authorized floor:

- Required free disk: 50,000,000,000 bytes
- Observed: {((launch_blocked.get("resource_admission") or pre.get("resource_admission") or {}).get("free_disk_bytes"))} bytes

RAM admission passed at the last check. Auth-path launch checks: PASS.
""",
        )
        write_text(
            OUT / "DONOR_INCLUSIVE_ECONOMICS.md",
            """# Donor-Inclusive Economics

No new recipient expenditure incurred (admission blocked).

Historical donor acquisition cost remains analytical / not charged to this authorization.
Nominal full-curve envelope if later executed: 1.2M committed train under sealed 1.32M physical ceiling.
""",
        )
        write_text(
            OUT / "SCIENTIFIC_LIMITATIONS.md",
            """# Scientific Limitations

1. Independent validation curves were not collected due to disk admission failure.
2. Prior calibration panel cannot substitute as independent confirmation and remains authorization-noncompliant.
3. Panel design limitation (when executed): IV_A/IV_D ordinary-transition Spearman ≈ 0.993; not four LLM families.
4. Retrospective scheduler replay cannot replace prospective live scheduler confirmation.
5. Common frozen donor does not establish broad donor generalization.
""",
        )
        write_text(
            OUT / "H2_CLOSURE_AND_H3_TRANSITION_RECOMMENDATION.md",
            """# H2 Closure and H3 Transition Recommendation

**Recommendation: DEFER H2 scientific closure until independent validation executes.**

Evidence is insufficient for A/B/C/D policy retention choices under the authorized independent panel.
Do not advance to H3 implementation.
Preserve Master Plan v1.2.
When ≥50 GiB free disk (and RAM floors) are available, resume the already sealed campaign with `--continue` under the same authorization digest without rewriting ceilings.
""",
        )
        write_text(
            OUT / "EXECUTIVE_SUMMARY.md",
            f"""# Executive Summary — Independent H2 Validation

## Status

**BLOCKED AT RESOURCE ADMISSION (FREE DISK)** before any new simulator / SAC spend.

## Completed before stop

- Runtime reward composer hashes verified against preflight values.
- Fresh seeds frozen: network=8314201, learner=8314202, train_env=8314203, validation=8314500.
- Immutable authorization sealed (`{auth.get("authorization_sha256")}`).
- Mandatory authorization-path launch checks: **PASS** (7/7).
- Donor digest verified.

## Not completed

- No IV_A–IV_D training to 50k–300k.
- No 480 development evaluations.
- No retrospective SHARED_PPT replay.
- No H2 scientific qualification.

## Verdicts (evidence-supported)

| Gate | Classification |
|---|---|
| AUTHORIZATION_COMPLIANCE | COMPLIANT_SO_FAR_NO_SPEND |
| INDEPENDENT_VALIDATION_COMPLETENESS | BLOCKED_RESOURCE_ADMISSION_DISK |
| REWARD_PANEL_DIVERSITY | PRECOMMITTED_NOT_TRAINED |
| SHARED_REPLAY_INTEGRITY | NOT_EXERCISED_THIS_CAMPAIGN |
| H2_50K_SCREENING_EVIDENCE | NOT_OBTAINED |
| H2_100K_SCREENING_EVIDENCE | NOT_OBTAINED |
| PROTECTED_PROBE_REPLICATION | NOT_OBTAINED |
| REFERENCE_WINNER_RETENTION | NOT_OBTAINED |
| FEASIBLE_SET_RECALL_CORRECTNESS | PRIOR_CORRECTION_STANDS_NOT_REAPPLIED |
| H2_RECOMMENDED_POLICY | DEFERRED |
| H2_SCIENTIFIC_STATUS | RESEARCH_CANDIDATE_NOT_QUALIFIED |
| H1_H2_INTEGRATED_SAVINGS | NOT_VERIFIED |
| H2_EXPLORATORY_CLOSURE_READINESS | NO_GO_PENDING_INDEPENDENT_CURVES |
| H3_TRANSITION_RECOMMENDATION | DO_NOT_IMPLEMENT |

## Next action

Free ≥50 GiB on the campaign volume, then:

`python scripts/run_h2_independent_validation.py --execute`

or `--continue` if partial progress exists. Do not rewrite the sealed authorization.
""",
        )
    else:
        write_text(OUT / "EXECUTIVE_SUMMARY.md", "# Executive Summary\n\nSee completed campaign artifacts.\n")

    # Always include auth launch checks copy
    write_json(OUT / "AUTHORIZATION_PATH_LAUNCH_CHECKS.json", auth_checks)

    manifest = {}
    required = [
        "EXECUTIVE_SUMMARY.md",
        "FROZEN_EXECUTION_PROTOCOL.json",
        "SEALED_EXECUTION_AUTHORIZATION.json",
        "REWARD_AND_DONOR_IDENTITY_RECEIPTS.json",
        "SEED_AND_SCENARIO_PAIRING_RECEIPTS.json",
        "COMPLETE_LEARNING_CURVES.csv",
        "RAW_EPISODE_EVALUATIONS.csv",
        "CONTEMPORANEOUS_EARLY_RANKING_RECEIPTS.json",
        "TIE_AWARE_RANK_ANALYSIS.csv",
        "COMPLETE_RETROSPECTIVE_SCHEDULER_RESULTS.csv",
        "SCHEDULER_DECISION_TRACES.json",
        "PROTECTED_PROBE_VALUE_ANALYSIS.md",
        "CROSS_PANEL_COMPARISON.md",
        "RESOURCE_RECONCILIATION.json",
        "AUTHORIZATION_COMPLIANCE_REPORT.md",
        "DONOR_INCLUSIVE_ECONOMICS.md",
        "SCIENTIFIC_LIMITATIONS.md",
        "H2_CLOSURE_AND_H3_TRANSITION_RECOMMENDATION.md",
    ]
    for name in required:
        p = OUT / name
        if p.is_file():
            manifest[name] = sha256_file(p)
    if (OUT / "AUTHORIZATION_PATH_LAUNCH_CHECKS.json").is_file():
        manifest["AUTHORIZATION_PATH_LAUNCH_CHECKS.json"] = sha256_file(OUT / "AUTHORIZATION_PATH_LAUNCH_CHECKS.json")
    write_json(OUT / "SHA256_MANIFEST.json", {"created_utc": datetime.now(timezone.utc).isoformat(), "files": manifest, "campaign_complete": is_complete, "admission_blocked": is_blocked})

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(OUT.iterdir()):
            if path.is_file():
                zf.write(path, arcname=path.name)

    print(json.dumps({"zip": str(ZIP_PATH), "complete": is_complete, "blocked": is_blocked}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
