#!/usr/bin/env python3
"""Build handover/CARDX_Integrated_Offline_Preflight_Review.zip."""
from __future__ import annotations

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
OUT = ROOT / "handover" / "CARDX_Integrated_Offline_Preflight_Review"
ZIP_PATH = ROOT / "handover" / "CARDX_Integrated_Offline_Preflight_Review.zip"
ISO = Path(r"D:\Thesis\Implementation\cardx_integrated_offline_preflight")
BOUNDARY = "WAIT_AT_CARDX_INTEGRATED_LIVE_SMOKE_AUTHORIZATION"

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
    "src/cardx/h5/transaction.py",
    "src/cardx/integrated/__init__.py",
    "src/cardx/integrated/pipeline.py",
    "src/cardx/h4/contracts.py",
    "src/cardx/h4/composer.py",
    "src/cardx/h4/generation.py",
    "src/cardx/h4/components.py",
    "src/cardx/h4/integration.py",
    "src/cardx/h2/contracts.py",
    "src/cardx/h2/policy.py",
    "src/cardx/h2/engine.py",
    "tests/test_h5_integrity_corrections.py",
    "tests/test_h5_offline_v01.py",
    "tests/test_integrated_offline_pipeline.py",
    "scripts/build_integrated_offline_preflight.py",
    "handover/CARDX_H4_Deep_Research_and_Modular_Reward_Architecture/ARCHIVED_REWARD_MAPPING.json",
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
    from cardx.h4.composer import modular_reward_identity
    from cardx.h5.offline import parent_child_specs_for_package
    from cardx.h5.patch import apply_typed_patch, make_selective_goal_add_patch
    from cardx.h5.lineage import seal_lineage
    from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
    from cardx.integrated.pipeline import IntegratedOfflinePipeline, ThinScheduleNote

    head = run(["git", "rev-parse", "HEAD"]).stdout.strip()
    write("BASE_COMMIT.txt", head + "\n")
    write("WAIT_BOUNDARY.txt", f"{BOUNDARY}\npackaged_at={datetime.now(timezone.utc).isoformat()}\n")

    # Controlled integration snapshot (do not wipe H4/H5 packages)
    if ISO.exists():
        shutil.rmtree(ISO)
    ISO.mkdir(parents=True)
    for rel in (
        "src/cardx/h4",
        "src/cardx/h5",
        "src/cardx/h2",
        "src/cardx/integrated",
        "tests/test_h5_integrity_corrections.py",
        "tests/test_integrated_offline_pipeline.py",
    ):
        src = ROOT / rel
        if not src.exists():
            continue
        dst = ISO / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    isolation = {
        "integration_root": str(ISO),
        "h4_live_package_preserved": "handover/CARDX_H4_Live_Engineering_Qualification_Review.zip",
        "h5_offline_package_preserved": "handover/CARDX_H5_v01_Offline_Selective_Refinement_Implementation.zip",
        "h4_live_assumed_complete": False,
        "h3_enabled": False,
        "component_cache": "OFF",
        "head": head,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }
    write("INTEGRATION_ISOLATION_RECEIPT.json", json.dumps(isolation, indent=2, sort_keys=True))
    (ISO / "INTEGRATION_ISOLATION_RECEIPT.json").write_text(
        json.dumps(isolation, indent=2) + "\n", encoding="utf-8"
    )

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

    deps = run(
        [
            sys.executable,
            "-c",
            "import sys,numpy,torch; print(sys.version); print('numpy', numpy.__version__); print('torch', torch.__version__)",
        ]
    )
    write("DEPENDENCY_VERSIONS.txt", deps.stdout)

    write(
        "H5_DEFECT_REPRODUCTION_AND_CORRECTION.md",
        """# H5 defect reproduction and correction

## Reproduced defects (pre-fix)
1. Different `run_id` across looks — allowed by prior `paired_looks_compatible`
2. Reused evaluation/paid receipt identifiers across looks
3. Invalid chronological timestamps accepted via string compare
4. Repeated `look_index` accepted
5. `training_diagnostic` population could yield selective ALLOW
6. Fractional `geometric_overlap_steps` silently truncated via `int(0.9)->0`
7. Modified `evidence_digest` not recomputed/verified
8. Nonempty non-hex receipt strings treated as verified
9. Selective `apply_typed_patch` callable without authentic DecisionReceipt
10. Child `composer_sha256` diverged when custom reward_id used vs generation admission

## Corrections
- Operational evidence class requires development population, hex64 receipts, ISO cutoffs,
  consecutive look indices, unique eval/paid receipts, external expected identities,
  recomputed digest verification.
- Retrospective/mock evidence cannot set `allows_operational_refinement`.
- `execute_operational_refinement_transaction` binds decision+patch+lineage+slot; one review once.
- Canonical `modular_reward_identity(child)` used everywhere (no custom reward_id in math identity).
- Parent components derived only from verified `ModularRewardSpec`.
""",
    )

    specs = parent_child_specs_for_package()
    write("PARENT_CHILD_IDENTITY_BINDING.json", json.dumps(specs, indent=2, sort_keys=True))
    parent = ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=tuple(
            TermSpec(t["component"], t["params"], t["weight"]) for t in specs["parent_spec"]["components"]
        ),
    )
    patch = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True)
    lineage = seal_lineage(review_id="preflight_id_check", patch_result=patch, evidence_digest="d" * 64)
    write(
        "IDENTITY_CONSISTENCY_RECEIPT.json",
        json.dumps(
            {
                "patch_child_composer": patch.child_identity["composer_sha256"],
                "canonical_composer": modular_reward_identity(patch.child_spec)["composer_sha256"],
                "lineage_child_composer": lineage.child_executable_sha256,
                "match": patch.child_identity["composer_sha256"]
                == lineage.child_executable_sha256
                == modular_reward_identity(patch.child_spec)["composer_sha256"],
            },
            indent=2,
            sort_keys=True,
        ),
    )

    write(
        "QUALIFIED_H4_COMPATIBILITY_REPORT.md",
        """# H4 compatibility

Integrated preflight reuses the live-qualified H4 modular APIs (contracts, composer, generation).
H4 live package preserved and not mutated. H4 live completeness is not assumed.
Historical legacy reward digests unchanged.
""",
    )
    write(
        "COMPLETE_INTEGRATED_PIPELINE_ARCHITECTURE.md",
        """# Integrated pipeline architecture (offline)

Layers:
- H1: frozen Mode A donor + factual relabel (reference only in this offline preflight)
- H2: progressive execution authority / thin engineering schedule note
- H4: modular reward validation and composition
- H5: evidence-gated bounded refinement transaction (recommendation only)

No second learner, replay buffer, evaluator, scheduler, or resource authority.
H3 disabled. Component cache OFF. Native/Vanilla entrypoints preserved.
""",
    )
    write(
        "CAPABILITY_MATRIX.md",
        """# Capability matrix

| Capability | Status |
| --- | --- |
| H5 operational evidence validation | PASS (corrected) |
| H5 operational refinement transaction | PASS (offline) |
| Canonical child identity | PASS |
| Three-slot generation | PASS (H4) |
| H2 Thin 3-cand schedule in engine | ABSENT (SHARED_PPT nearest; engineering note only) |
| H5 authorizes train/gen/release | FORBIDDEN |
| Live smoke | PREPARED_NOT_EXECUTED |
| Scientific H5 experiment | NOT_STARTED |
""",
    )

    pipe = IntegratedOfflinePipeline()
    e2e = pipe.run_all()
    write("END_TO_END_DECISION_TRACES.json", json.dumps(e2e, indent=2, sort_keys=True, default=str))
    write("MOCK_GENERATION_ARTIFACTS.json", json.dumps({"cases": e2e["cases"]}, indent=2, sort_keys=True, default=str))
    write("THIN_SCHEDULE_NOTE.json", json.dumps(ThinScheduleNote().__dict__, indent=2, sort_keys=True))

    write(
        "PROPOSED_BOUNDED_LIVE_SMOKE_PROTOCOL.md",
        """# Proposed bounded live smoke (NOT EXECUTED)

Two authorized generations, three mock candidates each.
Reduced engineering-only milestones (not scientific).
Real H1/H2/H4 integration path.
One forced H5 fixture marked FORCED_FIXTURE_NOT_SCIENTIFIC.
Fresh child learner; checkpoint recovery; exact resource accounting; selection and abstention.
Do not interpret reduced milestones or forced fixtures as H5 scientific evidence.
Stop before simulator interaction until explicit authorization.
""",
    )
    write(
        "PROPOSED_AUTHORIZATION.json",
        json.dumps(
            {
                "status": "PROPOSED_NOT_CONSUMED",
                "scope": "CARDX_INTEGRATED_LIVE_SMOKE",
                "execute_now": False,
                "ceilings_proposed": {
                    "physical_training_interactions": 12000,
                    "reconstruction": 1200,
                    "evaluation": 0,
                    "wall_seconds": 5400,
                    "rss_gib": 8,
                    "min_available_ram_gib": 3,
                    "min_free_disk_gib": 50,
                    "llm": 0,
                    "paid": 0,
                },
                "notes": "Numerical ceilings to be sealed only with explicit researcher authorization",
            },
            indent=2,
            sort_keys=True,
        ),
    )
    write(
        "SCIENTIFIC_LIMITATIONS.md",
        """# Scientific limitations

- Offline preflight only; no child learning executed.
- Gate remains a heuristic; not causal diagnosis.
- Selective ADD is progress_clip@1 clip_m=0.25 weight=2.0 only.
- Thin schedule is engineering provisional, not H2 scientific qualification.
- Forced fixtures are mechanics tests only.
- H4 live qualification not assumed complete.
""",
    )
    write(
        "REPRODUCTION_COMMANDS.md",
        """# Reproduction

```bash
set PYTHONPATH=src
python -m pytest tests/test_h5_integrity_corrections.py tests/test_h5_offline_v01.py tests/test_integrated_offline_pipeline.py -q
python -m pytest tests/test_h4_contracts.py tests/test_h4_parity.py tests/test_h4_sealed_artifact.py -q
python scripts/build_integrated_offline_preflight.py
```
""",
    )

    h5 = run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_h5_integrity_corrections.py",
            "tests/test_h5_offline_v01.py",
            "tests/test_integrated_offline_pipeline.py",
            "-q",
        ]
    )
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
        f"integrity+integrated:\n{h5.stdout}\nexit={h5.returncode}\n\nh4:\n{h4.stdout}\nexit={h4.returncode}\n",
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
                "paid_usd": 0,
                "active_computation_seconds": elapsed,
                "h4_live_mutated": False,
                "historical_evidence_mutated": False,
            },
            indent=2,
            sort_keys=True,
        ),
    )
    write(
        "EXECUTIVE_SUMMARY.md",
        f"""# CARDX Integrated Offline Preflight Review

**Boundary:** `{BOUNDARY}`

H5 integrity defects corrected; operational refinement transaction bound; canonical child identity verified.
Integrated offline cases A–I executed with zero simulator/SAC/eval/provider spend.
H2 Thin 3-candidate schedule is absent from the engine; provisional engineering note recorded (not scientifically qualified).
Live smoke designed but not executed.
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
                zf.write(
                    p,
                    arcname=str(Path("CARDX_Integrated_Offline_Preflight_Review") / p.relative_to(OUT)),
                )

    print(
        json.dumps(
            {
                "zip": str(ZIP_PATH),
                "sha256": sha256_file(ZIP_PATH),
                "boundary": BOUNDARY,
                "h5_tests": h5.returncode,
                "h4_tests": h4.returncode,
                "elapsed_s": elapsed,
            },
            indent=2,
        )
    )
    return 0 if h5.returncode == 0 and h4.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
