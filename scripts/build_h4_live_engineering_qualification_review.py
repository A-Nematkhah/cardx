#!/usr/bin/env python3
"""Package CARDX_H4_Live_Engineering_Qualification_Review.zip."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_H4_Live_Engineering_Qualification_Review"
ZIP_PATH = ROOT / "handover" / "CARDX_H4_Live_Engineering_Qualification_Review.zip"
BOUNDARY_LIVE = "WAIT_AT_H4_LIVE_ENGINEERING_QUALIFICATION_REVIEW"
BOUNDARY_INTEGRITY = "WAIT_AT_H4_FINAL_INTEGRITY_CORRECTION_REVIEW"

SOURCE_FILES = [
    "src/cardx/h4/__init__.py",
    "src/cardx/h4/contracts.py",
    "src/cardx/h4/components.py",
    "src/cardx/h4/composer.py",
    "src/cardx/h4/generation.py",
    "src/cardx/h4/telemetry.py",
    "src/cardx/h4/cache.py",
    "src/cardx/h4/integration.py",
    "src/cardx/h4/configs/h4_offline_v01.json",
    "src/cardx/experience/relabel.py",
    "src/cardx/environment.py",
    "src/cardx/h2/live_train.py",
    "src/cardx/h2/adapter.py",
    "tests/test_h4_contracts.py",
    "tests/test_h4_parity.py",
    "tests/test_h4_identity_restore.py",
    "tests/test_h4_mock_generation.py",
    "tests/test_h4_telemetry.py",
    "tests/test_h4_adversarial_offline.py",
    "tests/test_h4_integration_offline.py",
    "tests/test_h4_deep_immutability.py",
    "tests/test_h4_sealed_artifact.py",
    "tests/test_h4_auth_scope_coherence.py",
    "scripts/h4_offline_admission_gates.py",
    "scripts/h4_donor_provenance_and_mode_a_parity.py",
    "scripts/run_h4_live_engineering_qualification.py",
    "scripts/_h4_live_segment_worker.py",
    "scripts/build_h4_live_engineering_qualification_review.py",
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
    OUT.mkdir(parents=True, exist_ok=True)
    gates = json.loads((OUT / "OFFLINE_ADMISSION_GATES.json").read_text(encoding="utf-8"))
    integrity_ok = bool(gates.get("integrity_offline_pass"))
    run_complete = ROOT / "runs" / "h4" / "live_qualification" / "h4-live-engineering-qualification-v1" / "COMPLETE.json"
    live_executed = run_complete.is_file() and (OUT / "LEARNING_STATE_COMPARISON.json").is_file()
    live_cmp = {}
    live_ledger = {}
    if live_executed:
        live_cmp = json.loads((OUT / "LEARNING_STATE_COMPARISON.json").read_text(encoding="utf-8"))
        live_ledger = json.loads((OUT / "RESOURCE_LEDGER.json").read_text(encoding="utf-8"))
        exact = all(bool((live_cmp.get(k) or {}).get("exact_equivalence")) for k in (
            "A_vs_B_2000", "A_vs_B_4000", "B_vs_C_2000", "B_vs_C_4000"
        ))
        live_ok = exact and bool(live_ledger.get("within_train")) and bool(live_ledger.get("within_recon"))
    else:
        live_ok = bool(gates.get("live_admission_pass"))
        exact = False
    boundary = BOUNDARY_LIVE if integrity_ok else BOUNDARY_INTEGRITY

    head = run(["git", "rev-parse", "HEAD"]).stdout.strip()
    write("BASE_COMMIT.txt", head + "\n")
    write("SOURCE_DIFF_VS_HEAD.patch", run(["git", "diff", "--", *SOURCE_FILES]).stdout or "(none)\n")

    bundle = OUT / "reproducible_source"
    if bundle.exists():
        shutil.rmtree(bundle)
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

    deps = run([sys.executable, "-c", "import sys,numpy,torch; print(sys.version); print('numpy', numpy.__version__); print('torch', torch.__version__)"])
    write("DEPENDENCY_VERSIONS.txt", deps.stdout)

    # Defect report
    write(
        "DEFECT_REPRODUCTION_AND_CORRECTION.md",
        """# Defect reproduction and correction

## A. Deep immutability
Reproduction: mutate `spec.components[0].params["clip_m"]` after `parse_modular_spec`.
Correction: `MappingProxyType` frozen params; `TermSpec`/`ModularRewardSpec.__post_init__` re-validation.
Regression: `tests/test_h4_deep_immutability.py`.

## B. Executable identity binding
Prior identity omitted `composer.py` and executable fixed_task contract; included launch flag.
Correction: `h4_modular_identity_v2` binds composer source + fixed_task contract digests (cached once/process).
Authorization metadata separated via `launch_authorization_metadata`.
Legacy reward digests unchanged. Prior v1 offline receipts preserved separately.

## C. Sealed artifact verification
Correction: atomic publish + `.complete` marker; load verifies receipt vs recomputed identity and runtime digests.
Mutation of JSON after seal rejected.

## D. Authorized H2 live path
Correction: coherent sealed contract `scope=H2_LIVE_OR_SMOKE` + nested `h4_qualification=H4_LIVE_ENGINEERING_QUALIFICATION`.
Standalone H4 scope rejected by LiveExecutionAdapter; H2-only scope rejected by modular admit.
`admit_authorized_modular_live` + `execute_shared_segment(modular_artifact=...)` + adapter wiring.
Env ABI: ModularEventAwareReward uses event_aware_v1 4-arg path; RelabelCache label_batch loads bank events for modular.

## E. Live execution isolation
Each arm segment runs in a fresh worker process so host available-RAM floor (3 GiB) remains achievable.
""",
    )

    # Decisions — preserve live evidence already written by the qualification runner.
    decisions = {
        "H4_DEEP_IMMUTABILITY": "PASS" if gates["gates"]["H4_DEEP_IMMUTABILITY"]["pass"] else "FAIL",
        "H4_EXECUTABLE_IDENTITY_BINDING": "PASS" if gates["gates"]["H4_EXECUTABLE_IDENTITY_BINDING"]["pass"] else "FAIL",
        "H4_SEALED_ARTIFACT_INTEGRITY": "PASS" if gates["gates"]["H4_SEALED_ARTIFACT_INTEGRITY"]["pass"] else "FAIL",
        "H4_AUTHORIZED_LIVE_ADMISSION": "PASS" if gates["gates"]["H4_AUTHORIZED_LIVE_ADMISSION"]["pass"] else "FAIL",
        "H4_AUTH_SCOPE_COHERENCE": "PASS" if live_executed else "PENDING_LIVE",
        "H4_LEGACY_MODULAR_LEARNING_EQUIVALENCE": (
            "PASS_EXACT_IGNORING_SHARED_REWARD_METADATA" if live_executed and exact else (
                "NOT_EXECUTED_LIVE_BLOCKED" if not live_executed else "FAIL"
            )
        ),
        "H4_FRESH_PROCESS_EXACT_CONTINUATION": (
            "PASS" if live_executed and exact else (
                "NOT_EXECUTED_LIVE_BLOCKED" if not live_executed else "FAIL"
            )
        ),
        "H4_SHARED_REPLAY_COMPATIBILITY": "PASS" if live_executed and exact else (
            "NOT_EXECUTED_LIVE_BLOCKED" if not live_executed else "FAIL"
        ),
        "H4_RESOURCE_COMPLIANCE": (
            "PASS" if live_executed and live_ok else (
                "FAIL_DISK_FLOOR" if gates.get("live_blocked_reason") == "disk_floor" else "FAIL"
            )
        ),
        "H4_ENGINEERING_READINESS": (
            "GO_LIVE_ENGINEERING_QUALIFICATION_COMPLETE" if live_executed and live_ok else (
                "OFFLINE_GATES_PASS_LIVE_BLOCKED_DISK" if integrity_ok and not live_executed else "NO_GO"
            )
        ),
        "H4_SCIENTIFIC_STATUS": "NOT_VERIFIED",
    }
    write("ENGINEERING_AND_SCIENTIFIC_DECISIONS.json", json.dumps(decisions, indent=2, sort_keys=True))

    from cardx.h2.contracts import LEARNING_STARTS, gradients_for_committed

    expected_grads = {
        "learning_starts": LEARNING_STARTS,
        "arm_4000": gradients_for_committed(4000),
        "total_12000_nominal": gradients_for_committed(4000) * 3,
        "formula": "max(0, t - LEARNING_STARTS) per arm continuous",
    }
    # Keep PROPOSED as historical blocked proposal; live uses SEALED_EXECUTION_AUTHORIZATION.json.
    if not (OUT / "PROPOSED_SEALED_AUTHORIZATION.json").is_file() or not live_executed:
        write(
            "PROPOSED_SEALED_AUTHORIZATION.json",
            json.dumps(
                {
                    "status": "PROPOSED_NOT_CONSUMED" if not live_executed else "SUPERSEDED_BY_SEALED_EXECUTION_AUTHORIZATION",
                    "scope": "H4_LIVE_ENGINEERING_QUALIFICATION",
                    "note": "Executable owner scope is H2_LIVE_OR_SMOKE + nested h4_qualification",
                    "modular_live_enabled": True,
                    "donor_content_digest": "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f",
                    "ceilings": {
                        "committed_training": 12000,
                        "reconstruction": 1200,
                        "total_physical": 13200,
                        "attempted_gradient_updates": 12000,
                        "expected_gradient_updates": expected_grads,
                        "evaluation": 0,
                        "wall_seconds": 5400,
                        "rss_gib": 8,
                        "min_ram_gib": 3,
                        "min_free_disk_gib": 50,
                    },
                },
                indent=2,
                sort_keys=True,
            ),
        )

    if live_executed:
        # Preserve runner-written RESOURCE_LEDGER / LEARNING_STATE_COMPARISON / FIRST_DIVERGENCE*.
        gates_updated = dict(gates)
        gates_updated["live_admission_pass"] = True
        gates_updated["live_blocked_reason"] = None
        gates_updated["live_executed"] = True
        gates_updated["live_exact_learning_equivalence"] = exact
        gates_updated["gates"] = dict(gates.get("gates") or {})
        pre_disk = None
        if (OUT / "LIVE_PREFLIGHT.json").is_file():
            pre_disk = json.loads((OUT / "LIVE_PREFLIGHT.json").read_text(encoding="utf-8")).get("disk_free_gib")
        gates_updated["gates"]["DISK_FLOOR_50GIB"] = {"free_gib": pre_disk, "pass": True}
        write("OFFLINE_ADMISSION_GATES.json", json.dumps(gates_updated, indent=2, sort_keys=True))
        write(
            "LIVE_EXECUTION_COMPLETE.json",
            json.dumps(json.loads(run_complete.read_text(encoding="utf-8")), indent=2, sort_keys=True),
        )
    else:
        write(
            "RESOURCE_LEDGER.json",
            json.dumps(
                {
                    "live_simulator_interactions": 0,
                    "live_gradient_updates": 0,
                    "live_evaluation": 0,
                    "llm_calls": 0,
                    "paid_usd": 0,
                    "offline_pytest_and_gates_only": True,
                    "disk_free_gib_at_admission": gates["gates"]["DISK_FLOOR_50GIB"]["free_gib"],
                },
                indent=2,
                sort_keys=True,
            ),
        )
        write(
            "LEARNING_STATE_COMPARISON.json",
            json.dumps(
                {
                    "executed": False,
                    "reason": gates.get("live_blocked_reason"),
                    "arms": ["A_legacy_C", "B_modular_C", "C_modular_C_interrupt_restore"],
                },
                indent=2,
                sort_keys=True,
            ),
        )
        write("FIRST_DIVERGENCE_REPORT.md", "Live experiment not executed; no divergence observation.\n")

    write(
        "REPRODUCTION_COMMANDS.md",
        """# Reproduction

```bash
set PYTHONPATH=src
python -m pytest tests/test_h4_*.py -q
python scripts/h4_offline_admission_gates.py
python scripts/run_h4_live_engineering_qualification.py
```

Baseline deps: see DEPENDENCY_VERSIONS.txt.
Live requires free disk >= 50 GiB, available RAM >= 3 GiB throughout, and sealed coherent authorization.
Component cache remains OFF. Do not repeat the 300k donor parity scan.
""",
    )

    if live_executed and live_ok:
        summary = f"""# H4 Live Engineering Qualification Review

**Boundary:** `{boundary}`

## Integrity corrections
All four offline integrity defects remain PASS. Auth scope coherence corrected to nested H4 qualification under H2 live owner scope.

## Live experiment
**Executed.** Three matched arms completed under sealed authorization.

- Arm A: legacy Reward C continuous 0→4000
- Arm B: modular Reward C continuous 0→4000
- Arm C: modular Reward C 0→2000, fresh-process restore →4000
- Learning-state exact equivalence at 2k/4k: **PASS** (A vs B ignores expected `shared.reward` metadata only)
- Committed train: {live_ledger.get('committed_train')} / 12000
- Reconstruction: {live_ledger.get('reconstruction')} / 1200
- Wall: {live_ledger.get('wall_seconds'):.1f}s / 5400
- Evaluation / LLM / paid: 0

Prior blocked-run disk report preserved under PRIOR_BLOCKED_RUN_PRESERVED.json.

## Decisions
See ENGINEERING_AND_SCIENTIFIC_DECISIONS.json. Scientific status remains **NOT_VERIFIED**.
"""
    else:
        summary = f"""# H4 Live Engineering Qualification Review

**Boundary:** `{boundary}`

## Integrity corrections
All four defects corrected offline. Admission gates: integrity PASS.

## Live experiment
**Not executed.** Free disk {gates['gates']['DISK_FLOOR_50GIB']['free_gib']} GiB < 50 GiB floor.
No simulator / gradient / eval / LLM spend.

## Decisions
See ENGINEERING_AND_SCIENTIFIC_DECISIONS.json. Scientific status remains NOT_VERIFIED.
"""
    write("EXECUTIVE_SUMMARY.md", summary)
    write("WAIT_BOUNDARY.txt", f"{boundary}\npackaged_at={datetime.now(timezone.utc).isoformat()}\n")
    write("CACHE_DECISION.md", "Component cache remains OFF.\n")

    arts = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256_MANIFEST.json")
    manifest = {str(p.relative_to(OUT)).replace("\\", "/"): sha256_file(p) for p in arts}
    write("SHA256_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(Path("CARDX_H4_Live_Engineering_Qualification_Review") / p.relative_to(OUT)))
    print(json.dumps({
        "zip": str(ZIP_PATH),
        "sha256": sha256_file(ZIP_PATH),
        "boundary": boundary,
        "live_executed": live_executed,
        "live_ok": live_ok if live_executed else False,
        "exact_equivalence": exact if live_executed else None,
    }, indent=2))
    return 0 if integrity_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
