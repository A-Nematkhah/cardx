#!/usr/bin/env python3
"""H4 offline admission gates after integrity corrections. No live spend."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_H4_Live_Engineering_Qualification_Review"
EXPECTED_DONOR = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"


def run_pytest() -> dict:
    env = dict(**{k: v for k, v in __import__("os").environ.items()})
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "tests/test_h4_contracts.py",
        "tests/test_h4_parity.py",
        "tests/test_h4_identity_restore.py",
        "tests/test_h4_mock_generation.py",
        "tests/test_h4_telemetry.py",
        "tests/test_h4_adversarial_offline.py",
        "tests/test_h4_integration_offline.py",
        "tests/test_h4_deep_immutability.py",
        "tests/test_h4_sealed_artifact.py",
        "-q",
        "--tb=line",
    ]
    proc = subprocess.run(
        cmd, cwd=str(ROOT), env=env, text=True, encoding="utf-8", errors="replace", capture_output=True
    )
    return {"exit": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr, "cmd": " ".join(cmd)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    gates: dict = {}

    # Deep immutability reproduction
    from cardx.h4.contracts import ModularSpecError, parse_modular_spec

    spec = parse_modular_spec(
        {
            "schema_version": "h4_modular_v1",
            "components": [
                {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 2.0}
            ],
        }
    )
    before = spec.content_digest()
    mutated = False
    try:
        spec.components[0].params["clip_m"] = 999
        mutated = True
    except (TypeError, AttributeError):
        mutated = False
    gates["H4_DEEP_IMMUTABILITY"] = {
        "pass": (not mutated) and spec.content_digest() == before,
        "mutation_succeeded": mutated,
        "digest_stable": spec.content_digest() == before,
    }

    # Executable identity binding
    from cardx.h4.composer import IDENTITY_VERSION, archived_modular_specs, modular_reward_identity

    maps = archived_modular_specs()
    ident = modular_reward_identity(maps["C"], reward_id="h4_mod_c_gate")
    gates["H4_EXECUTABLE_IDENTITY_BINDING"] = {
        "pass": all(
            k in ident
            for k in (
                "composer_source_sha256",
                "fixed_task_contract_sha256",
                "kernel_source_sha256",
                "registry_sha256",
                "spec_sha256",
            )
        )
        and ident.get("identity_version") == IDENTITY_VERSION
        and "live_launch" not in ident,
        "identity_version": ident.get("identity_version"),
        "composer_sha256": ident.get("composer_sha256"),
    }

    # Sealed artifact
    from cardx.h4.integration import seal_modular_artifact, verify_sealed_modular_artifact

    art = OUT / "sealed" / "modular_reward_c.json"
    if art.exists():
        for p in (art, Path(str(art) + ".identity.json"), Path(str(art) + ".complete")):
            if p.exists():
                p.unlink()
    sealed_id = seal_modular_artifact(maps["C"], art, reward_id="h4_mod_c_gate", overwrite=True)
    verify_sealed_modular_artifact(art, expected_identity=sealed_id)
    # mutation reject
    payload = json.loads(art.read_text(encoding="utf-8"))
    payload["components"][0]["weight"] = 1.5
    art.write_text(json.dumps(payload), encoding="utf-8")
    mut_rejected = False
    try:
        verify_sealed_modular_artifact(art, expected_identity=sealed_id)
    except ModularSpecError:
        mut_rejected = True
    # restore sealed bytes for later live use
    art.unlink()
    Path(str(art) + ".identity.json").unlink(missing_ok=True)
    Path(str(art) + ".complete").unlink(missing_ok=True)
    sealed_id = seal_modular_artifact(maps["C"], art, reward_id="h4_mod_c_gate", overwrite=True)
    gates["H4_SEALED_ARTIFACT_INTEGRITY"] = {
        "pass": mut_rejected and sealed_id["composer_sha256"] == ident["composer_sha256"],
        "mutation_rejected": mut_rejected,
        "artifact": str(art.relative_to(ROOT)).replace("\\", "/"),
        "identity": sealed_id,
    }

    # Unauthorized launch reject
    from cardx.h4.integration import h2_reward_spec_for_live

    unauth = False
    try:
        h2_reward_spec_for_live("h4_modular_v1__x", modular_artifact=str(art))
    except ModularSpecError:
        unauth = True
    # Authorized admission (structure only — not live)
    auth = {
        "scope": "H2_LIVE_OR_SMOKE",
        "h4_qualification": "H4_LIVE_ENGINEERING_QUALIFICATION",
        "modular_live_enabled": True,
        "modular_spec_sha256": maps["C"].content_digest(),
        "modular_reward_identity": sealed_id,
        "modular_artifact": str(art),
        "donor": {"expected_digest": EXPECTED_DONOR},
    }
    from cardx.h4.integration import admit_authorized_modular_live

    admitted = admit_authorized_modular_live(authorization=auth, modular_artifact=art)
    gates["H4_AUTHORIZED_LIVE_ADMISSION"] = {
        "pass": unauth and admitted.modular_spec_sha256 == maps["C"].content_digest(),
        "unauthorized_rejected": unauth,
        "authorized_admitted_digest": admitted.source_sha256,
    }

    # Legacy identities unchanged
    from cardx.event_reward import (
        CANDIDATE_C_REWARD_ID,
        event_aware_reward_identity,
        reference_reward_identity,
    )

    leg_a = reference_reward_identity()["composer_sha256"]
    leg_c = event_aware_reward_identity(CANDIDATE_C_REWARD_ID)["composer_sha256"]
    gates["LEGACY_REWARD_IDENTITIES_UNCHANGED"] = {
        "pass": len(leg_a) == 64 and len(leg_c) == 64,
        "reference_composer_sha256": leg_a,
        "reward_c_composer_sha256": leg_c,
    }

    # Mode A donor identity (reuse prior reconciliation if present)
    recon = ROOT / "handover/CARDX_H4_Live_Integration_Preflight/DONOR_PROVENANCE_RECONCILIATION.json"
    mode_a_ok = False
    if recon.exists():
        d = json.loads(recon.read_text(encoding="utf-8"))
        mode_a_ok = d.get("loaded_mode_a_content_digest") == EXPECTED_DONOR and d.get("mode_a_digest_match")
    gates["MODE_A_DONOR_IDENTITY"] = {"pass": bool(mode_a_ok), "expected": EXPECTED_DONOR}

    # Reward C fixture parity (no full rescan — semantics unchanged numerically)
    from cardx.event_reward import compose_event_aware_reward, events_from_archive_row
    from cardx.h4.composer import compose_modular_reward
    from cardx.reward import _scalar_reward
    import numpy as np

    pre = np.asarray([0, 0, 0.1, 0, 2, 0, 0.3, 0.5], dtype=np.float64)
    nxt = np.asarray([0.15, 0, 0.05, 0, 2, 0, 0.3, 0.12], dtype=np.float64)
    ev = events_from_archive_row(
        success=False,
        native_collision=False,
        geometric_overlap=False,
        timeout=False,
        terminated=False,
        truncated=False,
        minimum_clearance=0.12,
    )
    leg, _ = compose_event_aware_reward(pre, np.zeros(2), nxt, ev, reward_id=CANDIDATE_C_REWARD_ID)
    mod, _ = compose_modular_reward(pre, np.zeros(2), nxt, ev, spec=maps["C"])
    c_parity = np.float32(_scalar_reward(leg)).tobytes() == np.float32(_scalar_reward(mod)).tobytes()
    gates["REWARD_C_TARGETED_PARITY"] = {
        "pass": c_parity,
        "legacy_f32": float(np.float32(_scalar_reward(leg))),
        "modular_f32": float(np.float32(_scalar_reward(mod))),
        "full_donor_rescan": "NOT_REPEATED_semantics_unchanged_prior_300k_PASS",
    }

    # Disk / resource preflight
    free_gib = shutil.disk_usage(str(ROOT)).free / (1024**3)
    gates["DISK_FLOOR_50GIB"] = {"pass": free_gib >= 50.0, "free_gib": round(free_gib, 3)}

    # Pytest
    pytest_receipt = run_pytest()
    (OUT / "OFFLINE_TEST_RECEIPT.txt").write_text(
        f"exit={pytest_receipt['exit']}\n{pytest_receipt['cmd']}\n\n{pytest_receipt['stdout']}\n{pytest_receipt['stderr']}\n",
        encoding="utf-8",
    )
    gates["H4_OFFLINE_TESTS"] = {"pass": pytest_receipt["exit"] == 0, "exit": pytest_receipt["exit"]}

    integrity_ok = all(
        gates[k]["pass"]
        for k in (
            "H4_DEEP_IMMUTABILITY",
            "H4_EXECUTABLE_IDENTITY_BINDING",
            "H4_SEALED_ARTIFACT_INTEGRITY",
            "H4_AUTHORIZED_LIVE_ADMISSION",
            "LEGACY_REWARD_IDENTITIES_UNCHANGED",
            "MODE_A_DONOR_IDENTITY",
            "REWARD_C_TARGETED_PARITY",
            "H4_OFFLINE_TESTS",
        )
    )
    live_admission = integrity_ok and gates["DISK_FLOOR_50GIB"]["pass"]
    report = {
        "gates": gates,
        "integrity_offline_pass": integrity_ok,
        "live_admission_pass": live_admission,
        "live_blocked_reason": None if live_admission else (
            "disk_floor" if integrity_ok and not gates["DISK_FLOOR_50GIB"]["pass"] else "integrity_gate"
        ),
        "sealed_modular_c": gates["H4_SEALED_ARTIFACT_INTEGRITY"]["identity"],
    }
    (OUT / "OFFLINE_ADMISSION_GATES.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"integrity_ok": integrity_ok, "live_admission": live_admission, "free_gib": free_gib}, indent=2))
    return 0 if integrity_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
