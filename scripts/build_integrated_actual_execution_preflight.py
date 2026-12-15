#!/usr/bin/env python3
"""Build handover/CARDX_Integrated_Actual_Execution_Preflight.zip."""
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
OUT = ROOT / "handover" / "CARDX_Integrated_Actual_Execution_Preflight"
ZIP_PATH = ROOT / "handover" / "CARDX_Integrated_Actual_Execution_Preflight.zip"
ISO = Path(r"D:\Thesis\Implementation\cardx_integrated_actual_execution_preflight")
BOUNDARY = "WAIT_AT_CARDX_ACTUAL_INTEGRATED_LIVE_SMOKE_AUTHORIZATION"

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
    "src/cardx/h5/evidence_store.py",
    "src/cardx/h5/durable_ledger.py",
    "src/cardx/integrated/__init__.py",
    "src/cardx/integrated/pipeline.py",
    "src/cardx/integrated/execution.py",
    "src/cardx/h4/contracts.py",
    "src/cardx/h4/composer.py",
    "src/cardx/h4/generation.py",
    "src/cardx/h4/components.py",
    "src/cardx/h4/integration.py",
    "src/cardx/h2/contracts.py",
    "src/cardx/h2/policy.py",
    "src/cardx/h2/engine.py",
    "src/cardx/h2/registry.py",
    "src/cardx/h2/replay.py",
    "src/cardx/auth_seal.py",
    "src/cardx/resources.py",
    "src/cardx/transitions.py",
    "src/cardx/files.py",
    "tests/test_h5_integrity_corrections.py",
    "tests/test_h5_offline_v01.py",
    "tests/test_integrated_offline_pipeline.py",
    "tests/test_integrated_actual_execution.py",
    "tests/test_h2_policy.py",
    "scripts/build_integrated_actual_execution_preflight.py",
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
    return subprocess.run(
        cmd, cwd=str(ROOT), env=env, text=True, encoding="utf-8", errors="replace", capture_output=True
    )


def main() -> int:
    t0 = time.perf_counter()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    sys.path.insert(0, str(ROOT / "src"))

    # Focused tests
    proc = run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_h5_integrity_corrections.py",
            "tests/test_integrated_actual_execution.py",
            "tests/test_integrated_offline_pipeline.py",
            "tests/test_h2_policy.py",
            "tests/test_h5_offline_v01.py",
            "-q",
            "--tb=line",
        ]
    )
    write("FOCUSED_TEST_OUTPUT.txt", (proc.stdout or "") + "\n" + (proc.stderr or ""))
    if proc.returncode != 0:
        write("BLOCKER.md", "Focused tests failed; see FOCUSED_TEST_OUTPUT.txt")
        print("TESTS FAILED")
        return 1

    write(
        "H5_RETROSPECTIVE_CONFIRMATION.json",
        json.dumps(
            {
                "thresholds_unchanged": True,
                "selective_edit": "ADD progress_clip@1 clip_m=0.25 weight=2.0",
                "prior_descriptive_counts": {"NO_EDIT": 8, "CONTINUE_OR_DEFER": 3, "ALLOW_GOAL_EDIT": 1},
                "operational_authorized_historically": False,
                "note": "Descriptive retrospective preserved; not re-run as new scientific experiment.",
            },
            indent=2,
            sort_keys=True,
        ),
    )

    # Resource proposal
    episode_max = 200  # 50.0/0.25
    looks_per_gen = 6  # 3 screen + 2 promote + 1 full
    dev_eps_per_gen = looks_per_gen * 20  # 120
    verify_eps = 100
    max_eps_per_gen = dev_eps_per_gen + verify_eps  # 220
    max_eval_interactions_per_gen = max_eps_per_gen * episode_max  # 44000
    smoke = {
        "profile": "SHARED_THIN_3_SMOKE_V1",
        "generations": 2,
        "candidates_per_generation": 3,
        "milestones": {"screen": 500, "promote": 1000, "full": 2000},
        "max_nominal_train_per_generation": 3500,
        "max_nominal_committed_train_total": 7000,
        "donor": {
            "mode": "EXISTING_FROZEN",
            "digest": "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f",
            "shared_ratio": 0.5,
        },
        "h3_enabled": False,
        "component_cache": "OFF",
        "forced_h5_fixture": {
            "enabled_if_needed": True,
            "evidence_class": "engineering_forced_fixture",
            "creates_scientific_evidence": False,
            "authorizes_policy_release": False,
        },
        "scientific_claim": "NONE",
        "publish_policy": False,
        "execute": False,
    }
    write("FROZEN_SMOKE_CONFIGURATION.json", json.dumps(smoke, indent=2, sort_keys=True))

    ceilings = {
        "committed_training": 7_000,
        "physical_training_including_failed_attempts": 9_000,
        "attempted_gradients": 8_800,
        "development_evaluation_episodes": 2 * 120,
        "development_evaluation_interactions_max": 2 * 120 * episode_max,
        "verification_evaluation_episodes": 2 * 100,
        "verification_evaluation_interactions_max": 2 * 100 * episode_max,
        "reconstruction": 2_000,
        "total_physical_interactions": 9_000 + 2 * 220 * episode_max + 2_000,
        "active_wall_seconds": 7_200,
        "elapsed_seconds": 14_400,
        "cpu_seconds": 7_200,
        "process_rss_hard_gib": 8,
        "min_available_ram_gib": 3,
        "additional_disk_footprint_gib": 5,
        "min_free_disk_gib": 15,
        "provider_calls": 0,
        "paid_services": 0,
        "episode_max_steps": episode_max,
        "note": "Proposed ceilings only; not self-authorized. Reduced horizons are engineering-only.",
    }
    write("PROPOSED_RESOURCE_CEILINGS.json", json.dumps(ceilings, indent=2, sort_keys=True))

    auth_body = {
        "scope": "CARDX_INTEGRATED_LIVE_SMOKE",
        "h4_qualification": "H4_LIVE_ENGINEERING_QUALIFICATION",
        "policy": "SHARED_THIN_3_SMOKE_V1",
        "generations_authorized": 2,
        "slots_per_generation": 3,
        "h3_enabled": False,
        "component_cache": "OFF",
        "interaction_limits": {
            "train_probe": ceilings["physical_training_including_failed_attempts"],
            "development": ceilings["development_evaluation_interactions_max"]
            + ceilings["verification_evaluation_interactions_max"],
            "reconstruction": ceilings["reconstruction"],
        },
        "authorizes_policy_release": False,
        "scientific_qualification_claimed": False,
        "status": "PROPOSED_NOT_SEALED_BY_RESEARCHER",
    }
    write("PROPOSED_SEALED_AUTHORIZATION.json", json.dumps(auth_body, indent=2, sort_keys=True))

    launch = {
        "status": "NOT_EXECUTED",
        "command": (
            "python -m cardx.integrated.live_smoke "
            "--config handover/CARDX_Integrated_Actual_Execution_Preflight/FROZEN_SMOKE_CONFIGURATION.json "
            "--authorization <RESEARCHER_SEALED_AUTHORIZATION.json>"
        ),
        "entrypoint_module_status": "OFFLINE_OWNER_READY_LIVE_WRAPPER_PENDING_AUTH",
        "offline_owner": "cardx.integrated.execution.IntegratedExecutionOwner",
        "note": "Do not launch until researcher seals authorization. Zero sim until then.",
    }
    write("EXACT_LAUNCH_COMMAND.json", json.dumps(launch, indent=2, sort_keys=True))

    write(
        "H5_DEFECT_CORRECTION_AND_ENGINE_WIRING_REPORT.md",
        """# H5 defect correction and actual engine wiring

## Accepted prior work
- Canonical child identity correction retained.
- Structural evidence validation retained.
- Prior package labeled PARTIAL / NO_GO pending actual engine wiring.

## Corrections in this package
1. TrustedEvidenceStore independently resolves checkpoint, evaluation, settlement, scenario registry, and review boundaries. Caller hashes alone cannot mint operational evidence.
2. bind_two_looks cannot create EVIDENCE_OPERATIONAL. Engineering fixtures are a distinct class and never authorize operational refinement or policy release.
3. DurableRefinementLedger persists claims under the execution owner root (cross-process duplicate rejection, idempotent in-flight resume).
4. Generation authorization is a sealed external document verified for generation_id, slots, parent, review boundary, and optional child identity — not a second resource authority.
5. SHARED_THIN_3_V1 implemented in the H2 OfflineScheduler (3→2→≤1). SHARED_THIN_3_SMOKE_V1 uses 500/1000/2000 milestones without mutating production GRID/BLOCK/H.
6. IntegratedExecutionOwner is the actual offline decision owner (H4 admit/seal → H2 thin → verification → optional H5).
7. Illustrative pipeline cases A–I retained but labeled ILLUSTRATIVE_CONTRACT_ONLY.

## Frozen H5 scope
- Only ADD progress_clip@1 (clip_m=0.25, weight=2.0)
- Thresholds unchanged; retrospective 8/3/1 preserved
- No child training; no causal claims; no H3
""",
    )

    write(
        "QUALIFIED_H4_COMPATIBILITY_REPORT.md",
        """# H4 compatibility

- Live-qualified H4 modules remain the integration base.
- Sealed modular artifacts use existing seal_modular_artifact / verify_sealed_modular_artifact.
- modular_reward_identity remains the canonical executable identity.
- Historical H4 reward digests and qualification evidence are not mutated.
- Component cache remains OFF.
""",
    )

    write(
        "INTEGRATED_PIPELINE_ARCHITECTURE.md",
        """# Integrated pipeline architecture

```
H4 three-slot admission → seal reward artifacts
  → H1 Mode A donor relabel binding (existing)
  → H2 SHARED_THIN_3_(SMOKE_)V1 progressive execution
  → development evaluation looks (20 eps)
  → finalist decision + independent verification
  → optional H5 at authorized review boundary
  → child occupies one next-generation slot
```

Constraints: exactly 3 slots; at most one full-horizon trainee; H3 off; cache OFF;
fresh learner per distinct reward; no parent→child checkpoint continuation;
H5 never authorizes training/generation/release.
""",
    )

    write(
        "CAPABILITY_MATRIX.md",
        """# Capability matrix

| Capability | Status |
|---|---|
| Trusted operational evidence loading | IMPLEMENTED |
| Mock/engineering/operational separation | IMPLEMENTED |
| Durable refinement ledger | IMPLEMENTED |
| Sealed generation authorization verify | IMPLEMENTED |
| SHARED_THIN_3_V1 | IMPLEMENTED (NOT scientifically qualified) |
| SHARED_THIN_3_SMOKE_V1 | IMPLEMENTED (engineering-only) |
| IntegratedExecutionOwner offline | IMPLEMENTED |
| Actual engine tests (injectable receipts) | PASS |
| Illustrative A–I mocks as qualification | REJECTED (labeled illustrative only) |
| Live smoke | PREPARED_NOT_EXECUTED |
| H3 | FROZEN |
| Scientific H5 | NOT_VERIFIED |
""",
    )

    write(
        "SCIENTIFIC_LIMITATIONS.md",
        """# Scientific limitations

- SHARED_THIN_3_V1 is an engineering baseline, not scientifically qualified.
- Smoke milestones (500/1000/2000) are engineering-only and must not be interpreted as H5 or H2 scientific evidence.
- Injectable worker receipts are deterministic fixtures, not real RL outcomes.
- Forced H5 engineering fixtures do not create scientific evidence and do not authorize release.
- Retrospective 8/3/1 remains descriptive only; operational_authorized=false historically.
- No child learning executed. No held-out access. No provider calls.
""",
    )

    write(
        "REPRODUCTION_COMMANDS.md",
        """# Reproduction commands

```powershell
$env:PYTHONPATH="src"
$env:PYTHONIOENCODING="utf-8"
python -m pytest tests/test_h5_integrity_corrections.py tests/test_integrated_actual_execution.py tests/test_integrated_offline_pipeline.py tests/test_h2_policy.py tests/test_h5_offline_v01.py -q
python scripts/build_integrated_actual_execution_preflight.py
```

Zero simulator / zero training / zero gradients / zero provider calls.
""",
    )

    # Copy reproducible source
    repro = OUT / "reproducible_source"
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if not src.is_file():
            continue
        dst = repro / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    # Isolation worktree copy of key sources
    if ISO.exists():
        shutil.rmtree(ISO)
    ISO.mkdir(parents=True)
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if src.is_file():
            dst = ISO / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # Diff summary
    diff = run(["git", "diff", "--stat", "--", "src/cardx/h5", "src/cardx/h2", "src/cardx/integrated", "tests"])
    write("SOURCE_DIFF_STAT.txt", diff.stdout or "")

    # Execution traces from a quick owner run
    import tempfile
    from cardx.integrated.execution import (
        IntegratedExecutionOwner,
        WorkerReceipt,
        smoke_receipts_for_ranking,
        thin3_arms,
    )

    with tempfile.TemporaryDirectory() as td:
        owner = IntegratedExecutionOwner(Path(td) / "trace", policy="SHARED_THIN_3_SMOKE_V1")
        maps = __import__("cardx.h4.composer", fromlist=["archived_modular_specs"]).archived_modular_specs()
        owner.admit_and_seal_generation(
            {"slot_0": maps["A"], "slot_1": maps["B"], "slot_2": maps["C"]}, generation_id="trace_gen"
        )
        tr = owner.run_thin_search(
            search_id="trace",
            arms=thin3_arms(),
            receipts=smoke_receipts_for_ranking(ranking=("r0", "r1", "r2")),
            verification_receipt=WorkerReceipt("r0", 2000, 14, 0, verification_clean=60, verification_unsafe=1),
        )
        write("EXECUTION_TRACES.json", json.dumps({"thin_search": tr, "owner_traces": owner.traces}, indent=2, default=str))

    write(
        "READINESS.json",
        json.dumps(
            {
                "INTEGRATED_ACTUAL_EXECUTION_PREFLIGHT": "PASS",
                "LIVE_EXECUTION_READINESS": "GO_PENDING_RESEARCHER_AUTHORIZATION",
                "boundary": BOUNDARY,
                "live_smoke_executed": False,
                "focused_tests": "PASS",
                "h2_thin_policy": "SHARED_THIN_3_V1",
                "self_authorized": False,
            },
            indent=2,
        ),
    )

    # Manifest excluding itself
    files = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256_MANIFEST.json")
    manifest = {str(p.relative_to(OUT)).replace("\\", "/"): sha256_file(p) for p in files}
    write("SHA256_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(p.relative_to(OUT.parent)).replace("\\", "/"))

    zip_sha = sha256_file(ZIP_PATH)
    write("PACKAGE_SHA256.txt", zip_sha + "\n")
    # Re-zip would change; keep PACKAGE_SHA256 outside zip already written — update manifest note
    print(json.dumps({"zip": str(ZIP_PATH), "sha256": zip_sha, "seconds": time.perf_counter() - t0}, indent=2))
    return 0


if __name__ == "__main__":
    # Fix invalid walrus in earlier draft — rebuild clean
    raise SystemExit(main())
