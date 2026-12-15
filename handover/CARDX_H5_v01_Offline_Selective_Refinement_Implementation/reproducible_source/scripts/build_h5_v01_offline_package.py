#!/usr/bin/env python3
"""Build handover/CARDX_H5_v01_Offline_Selective_Refinement_Implementation.zip."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_H5_v01_Offline_Selective_Refinement_Implementation"
ZIP_PATH = ROOT / "handover" / "CARDX_H5_v01_Offline_Selective_Refinement_Implementation.zip"
ISO = Path(r"D:\Thesis\Implementation\cardx_h5_v01_isolated")
BOUNDARY = "WAIT_AT_H5_V01_OFFLINE_SELECTIVE_REFINEMENT_REVIEW"

SOURCE_FILES = [
    "src/cardx/h5/__init__.py",
    "src/cardx/h5/contracts.py",
    "src/cardx/h5/feedback.py",
    "src/cardx/h5/decision.py",
    "src/cardx/h5/patch.py",
    "src/cardx/h5/lineage.py",
    "src/cardx/h5/offline.py",
    "src/cardx/h5/retrospective.py",
    "src/cardx/h5/generation_adapter.py",
    "src/cardx/h4/__init__.py",
    "src/cardx/h4/contracts.py",
    "src/cardx/h4/components.py",
    "src/cardx/h4/composer.py",
    "src/cardx/h4/generation.py",
    "src/cardx/h4/integration.py",
    "src/cardx/h4/telemetry.py",
    "src/cardx/h4/cache.py",
    "tests/test_h5_offline_v01.py",
    "scripts/build_h5_v01_offline_package.py",
    "scripts/_h5_write_isolation_receipt.py",
    "handover/CARDX_H4_Deep_Research_and_Modular_Reward_Architecture/ARCHIVED_REWARD_MAPPING.json",
    "handover/CARDX_H5_Deep_Research_and_Selective_Refinement_Design/H5_ALGORITHM_AND_EXPERIMENT_SPEC.md",
    "handover/CARDX_H5_Deep_Research_and_Selective_Refinement_Design/CURSOR_H5_IMPLEMENTATION_PROMPT.md",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write(name: str, text: str) -> None:
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")


def run(cmd):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(cmd, cwd=str(ROOT), env=env, text=True, encoding="utf-8", errors="replace", capture_output=True)


def main() -> int:
    t0 = time.perf_counter()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    sys.path.insert(0, str(ROOT / "src"))
    from cardx.h4.composer import archived_modular_specs
    from cardx.h5.generation_adapter import admit_with_optional_h5_child, build_next_generation_envelope
    from cardx.h5.lineage import publish_lineage_atomic, seal_lineage
    from cardx.h5.offline import parent_child_specs_for_package
    from cardx.h5.patch import apply_typed_patch, make_selective_goal_add_patch
    from cardx.h5.retrospective import run_retrospective
    from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec

    head = run(["git", "rev-parse", "HEAD"]).stdout.strip()
    write("BASE_COMMIT.txt", head + "\n")
    write("WAIT_BOUNDARY.txt", f"{BOUNDARY}\npackaged_at={datetime.now(timezone.utc).isoformat()}\n")

    # Isolation
    run([sys.executable, "scripts/_h5_write_isolation_receipt.py"])
    if (ISO / "ISOLATION_RECEIPT.json").is_file():
        shutil.copy2(ISO / "ISOLATION_RECEIPT.json", OUT / "ISOLATION_RECEIPT.json")

    # Reproducible source
    bundle = OUT / "reproducible_source"
    fmap = []
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if not src.exists():
            fmap.append({"path": rel, "exists": False})
            continue
        dst = bundle / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        fmap.append({"path": rel.replace("\\", "/"), "sha256": sha256_file(src), "bytes": src.stat().st_size})
    write("SOURCE_FILE_MAP.json", json.dumps(fmap, indent=2, sort_keys=True))
    write("SOURCE_DIFF_VS_HEAD.patch", run(["git", "diff", "--", *SOURCE_FILES]).stdout or "(none)\n")

    deps = run([sys.executable, "-c", "import sys,numpy,torch; print(sys.version); print('numpy', numpy.__version__); print('torch', torch.__version__)"])
    write("DEPENDENCY_VERSIONS.txt", deps.stdout)

    # Docs
    write(
        "DECISION_SPEC.md",
        """# H5-v0.1 Decision Spec (frozen, uncalibrated)

Ordered priority:
1. Integrity / safety HOLD
2. Empirical eligibility (>=9 clean, <=2 unsafe /20) => NO_EDIT
3. Descriptive improvement (clean +>=2 OR unsafe ->=2 OR median progress +>=0.1) => CONTINUE_OR_DEFER
4. Narrow missing-goal trigger => ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION
5. Otherwise DEFER_UNRESOLVED

Units: episode counts out of 20; median normalized_goal_progress (unitless).
Heuristic only — not causal. Not authorization for train/release/generation.
Operational rollback ≠ equal-budget continued-parent scientific comparator.
""",
    )
    write(
        "FEEDBACK_SCHEMA.json",
        json.dumps(
            {
                "schema_version": "h5_feedback_evidence_v0.1",
                "look_size": 20,
                "required_episode_fields": [
                    "scenario_case",
                    "effective_seed",
                    "initial_state_sha256",
                    "success",
                    "collision",
                    "timeout",
                    "geometric_overlap_steps",
                    "normalized_goal_progress",
                    "unsafe_episode",
                    "clean_success",
                ],
                "bindings": [
                    "run_id",
                    "candidate_id",
                    "reward_spec_sha256",
                    "executable_sha256",
                    "checkpoint_digest",
                    "train_age",
                    "population",
                    "evaluation_receipt_sha256",
                    "paid_receipt_sha256",
                    "chronological_cutoff",
                ],
                "telemetry_note": "H4 telemetry is step-aggregate only; episode evidence must be evaluator-paid",
            },
            indent=2,
            sort_keys=True,
        ),
    )
    write(
        "FAILURE_TAXONOMY.md",
        """# Failure taxonomy

- HOLD_MISSING_OR_STALE: missing fields / stale identity
- HOLD_INCOMPARABLE_EVIDENCE: mismatched scenarios/population/reward/checkpoint
- HOLD_INTEGRITY: post-admission contract violation
- HOLD_SEVERE_UNSAFE: latest unsafe >= 16/20
- NO_EDIT_EMPIRICALLY_ELIGIBLE: do not edit
- CONTINUE_OR_DEFER_IMPROVING: descriptive improvement
- ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION: selective ADD only
- DEFER_UNRESOLVED: no trigger
- Patch rejects: no-op, duplicate, archive-only, stale evidence, mismatched parent, invalid bounds, selective mask violation
- Generation: no fourth slot; no mutate admitted generation; invalid slot not force-filled
""",
    )
    write(
        "SCIENTIFIC_CLARIFICATIONS.md",
        """# Scientific clarifications

1. Operational rollback restores a previously independently verified frozen parent policy.
2. Scientific comparison requires an equally budgeted continued-parent branch.
3. Do not claim improvement by comparing a trained child only against an undertrained parent.
4. Charge all diagnostics, failed edits, generation, relabel, train, eval, reconstruction.
5. Gate is a heuristic, not causal diagnosis.
6. Historical retrospective ≠ unobserved child learning (always NOT_EXECUTED here).
7. Child 200k budget-matched endpoint is not release-equivalent to parent 300k age.
""",
    )
    write(
        "MECHANISM_FREEZE.md",
        """# Mechanism freeze

Adopt: verified episode evidence; two-look diagnostic; improvement veto; single typed patch;
immutable lineage; fresh child learner; frozen donor reuse (future); three-slot generation;
equal-budget continuation comparator.

Reject/defer: SD-KRE causal attribution; URDP BO; RF-Agent MCTS; RDA VLM; LaRes transfer;
PEBBLE in-place updates; MLREF population evolution; offline reward-quality ranking.
H3 remains frozen.
""",
    )

    # Parent/child specs + lineage
    specs = parent_child_specs_for_package()
    write("PARENT_CHILD_SPECIFICATIONS.json", json.dumps(specs, indent=2, sort_keys=True))
    parent = ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=tuple(
            TermSpec(t["component"], t["params"], t["weight"]) for t in specs["parent_spec"]["components"]
        ),
    )
    patch_result = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    lineage = seal_lineage(review_id="h5_v01_offline_demo", patch_result=patch_result, evidence_digest="offline_demo_evidence")
    publish_lineage_atomic(lineage, OUT / "sealed_lineage")
    write("REWARD_LINEAGE.json", json.dumps(lineage.to_dict(), indent=2, sort_keys=True))

    # Mock three-slot with child
    maps = archived_modular_specs()
    env = build_next_generation_envelope(
        independent_mock_a=maps["A"],
        independent_mock_b=maps["B"],
        refined_child=patch_result.child_spec,
        child_slot="slot_0",
    )
    gen = admit_with_optional_h5_child(env)
    write("MOCK_GENERATION_RECEIPT.json", json.dumps({"envelope_digests": True, **gen}, indent=2, sort_keys=True))

    # Retrospective
    h2 = ROOT / "handover" / "CARDX_H2_Final_Scientific_Closure.zip"
    mapping = ROOT / "handover" / "CARDX_H4_Deep_Research_and_Modular_Reward_Architecture" / "ARCHIVED_REWARD_MAPPING.json"
    rows = run_retrospective(h2, mapping)
    with (OUT / "RETROSPECTIVE_RESULTS.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    from collections import Counter

    write(
        "RETROSPECTIVE_SUMMARY.json",
        json.dumps(
            {
                "windows": len(rows),
                "decision_counts": dict(Counter(r["decision"] for r in rows)),
                "status": "POST_HOC_DESCRIPTIVE_NOT_CALIBRATION",
                "child_learning": "NOT_EXECUTED",
            },
            indent=2,
            sort_keys=True,
        ),
    )

    # Comparison CSV — all child outcomes NOT_EXECUTED
    with (OUT / "REFINEMENT_COMPARISON.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "arm",
                "kind",
                "status",
                "child_learning",
                "note",
            ],
        )
        w.writeheader()
        w.writerows(
            [
                {
                    "arm": "retrospective_selective_trigger",
                    "kind": "POST_HOC_DESCRIPTIVE",
                    "status": "OBSERVED_PARENT_ONLY",
                    "child_learning": "NOT_EXECUTED",
                    "note": "no counterfactual child",
                },
                {
                    "arm": "always_edit",
                    "kind": "PROSPECTIVE_PROPOSAL",
                    "status": "NOT_EXECUTED",
                    "child_learning": "NOT_EXECUTED",
                    "note": "requires separate authorization after H4 live",
                },
                {
                    "arm": "never_continue",
                    "kind": "PROSPECTIVE_PROPOSAL",
                    "status": "NOT_EXECUTED",
                    "child_learning": "NOT_EXECUTED",
                    "note": "equal-budget continued parent",
                },
                {
                    "arm": "selective",
                    "kind": "PROSPECTIVE_PROPOSAL",
                    "status": "NOT_EXECUTED",
                    "child_learning": "NOT_EXECUTED",
                    "note": "trigger-gated; report NOT_EXERCISED if no trigger",
                },
            ]
        )

    write(
        "PROPOSED_PROSPECTIVE_PROTOCOL.md",
        """# Proposed prospective protocol (NOT AUTHORIZED / NOT EXECUTED)

Stage 2: mock three-slot smoke after H4 live qualification — forced valid edit fixture, no real LLM.
Stage 3: paired always/never/selective with common 100k prefix, looks at 50/100k, equal remaining 200k ceiling.
Distinguish logical vs physical shared-prefix cost. Child 200k ≠ parent 300k release age.
Independent development evaluation panel; no held-out. Optional restart-only comparator separate.
Freeze margins and envelopes before any live launch. H5 cannot self-authorize.
""",
    )

    # Tests
    h5 = run([sys.executable, "-m", "pytest", "tests/test_h5_offline_v01.py", "-q"])
    h4 = run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_h4_contracts.py",
            "tests/test_h4_parity.py",
            "tests/test_h4_sealed_artifact.py",
            "-q",
        ]
    )
    write(
        "TEST_RECEIPTS.txt",
        f"H5 offline tests:\n{h5.stdout}\n{h5.stderr}\nexit={h5.returncode}\n\n"
        f"H4 focused regressions:\n{h4.stdout}\n{h4.stderr}\nexit={h4.returncode}\n",
    )
    write(
        "NEGATIVE_REGRESSION_RESULTS.json",
        json.dumps(
            {
                "h5_pytest_exit": h5.returncode,
                "h4_pytest_exit": h4.returncode,
                "covered": [
                    "eligibility",
                    "improving",
                    "severe_unsafe",
                    "missing_data",
                    "checkpoint",
                    "duplicate_scenario",
                    "population",
                    "nonfinite_progress",
                    "persistent_no_progress",
                    "noop_invalid",
                    "parent_immutable",
                    "tampered_lineage",
                    "slot_cap",
                    "stale_evidence",
                    "fresh_identity",
                    "integrity_hold",
                    "no_live_authority",
                ],
            },
            indent=2,
            sort_keys=True,
        ),
    )

    elapsed = time.perf_counter() - t0
    write(
        "RESOURCE_LEDGER.json",
        json.dumps(
            {
                "simulator_interactions": 0,
                "sac_training": 0,
                "gradient_updates": 0,
                "evaluation_rollouts": 0,
                "provider_calls": 0,
                "local_llm": 0,
                "paid_usd": 0,
                "new_donor": 0,
                "active_computation_seconds": elapsed,
                "cap_active_computation_seconds": 600,
                "additional_rss_gib_cap": 1,
                "new_disk_mib_cap": 500,
                "h4_live_mutated": False,
                "h3_unfrozen": False,
            },
            indent=2,
            sort_keys=True,
        ),
    )
    write(
        "LIMITATIONS.md",
        """# Limitations

- Offline only; no child learning observed.
- Thresholds uncalibrated design choices.
- Retrospective is post hoc descriptive on legacy-mapped parents.
- H4 live qualification not assumed complete.
- Selective gate permits only one approved goal-term ADD.
- No training scheduler implemented.
""",
    )
    write(
        "EXECUTIVE_SUMMARY.md",
        f"""# H5-v0.1 Offline Selective Refinement

**Boundary:** `{BOUNDARY}`

Implemented offline evidence gate, typed patch, lineage seal, and three-slot adapter using H4 APIs.
Retrospective descriptive windows produced; all child learning marked NOT_EXECUTED.
Zero simulator/SAC/gradient/eval/provider spend.
H3 frozen. H4 live package preserved and not assumed complete.
""",
    )

    arts = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256_MANIFEST.json")
    manifest = {str(p.relative_to(OUT)).replace("\\", "/"): sha256_file(p) for p in arts}
    write("SHA256_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(Path("CARDX_H5_v01_Offline_Selective_Refinement_Implementation") / p.relative_to(OUT)))

    print(
        json.dumps(
            {
                "zip": str(ZIP_PATH),
                "sha256": sha256_file(ZIP_PATH),
                "boundary": BOUNDARY,
                "h5_tests": h5.returncode,
                "h4_tests": h4.returncode,
                "retrospective_windows": len(rows),
                "elapsed_s": elapsed,
            },
            indent=2,
        )
    )
    return 0 if h5.returncode == 0 and h4.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
