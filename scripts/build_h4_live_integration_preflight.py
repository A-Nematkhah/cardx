#!/usr/bin/env python3
"""Build CARDX_H4_Live_Integration_Preflight.zip with reproducible source evidence."""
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
OUT = ROOT / "handover" / "CARDX_H4_Live_Integration_Preflight"
ZIP_PATH = ROOT / "handover" / "CARDX_H4_Live_Integration_Preflight.zip"
BOUNDARY = "WAIT_AT_H4_LIVE_ENGINEERING_QUALIFICATION_AUTHORIZATION"
SRC_BUNDLE = OUT / "reproducible_source"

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
    "tests/test_h4_contracts.py",
    "tests/test_h4_parity.py",
    "tests/test_h4_identity_restore.py",
    "tests/test_h4_mock_generation.py",
    "tests/test_h4_telemetry.py",
    "tests/test_h4_adversarial_offline.py",
    "tests/test_h4_integration_offline.py",
    "scripts/h4_offline_parity_and_cache.py",
    "scripts/h4_donor_provenance_and_mode_a_parity.py",
    "scripts/h4_telemetry_and_mock_evidence.py",
    "scripts/build_h4_v01_offline_package.py",
    "scripts/build_h4_live_integration_preflight.py",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write(name: str, text: str) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        **kwargs,
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    head = run(["git", "rev-parse", "HEAD"]).stdout.strip()
    branch = run(["git", "branch", "--show-current"]).stdout.strip()
    status = run(["git", "status", "--porcelain"]).stdout
    # Diff of H4-touched paths vs HEAD (uncommitted worktree)
    diff = run(["git", "diff", "--", *SOURCE_FILES, "research/master_plan", "research/agent_context"])
    # Also include untracked new files content listing
    write("BASE_COMMIT.txt", f"{head}\nbranch={branch}\n")
    write("WORKTREE_STATUS.txt", status)
    write("SOURCE_DIFF_VS_HEAD.patch", diff.stdout or "(no tracked diff for listed paths)\n")

    # Bundle actual sources
    if SRC_BUNDLE.exists():
        shutil.rmtree(SRC_BUNDLE)
    file_map = []
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if not src.exists():
            file_map.append({"path": rel, "exists": False})
            continue
        dst = SRC_BUNDLE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        file_map.append(
            {
                "path": rel.replace("\\", "/"),
                "exists": True,
                "sha256": sha256_file(src),
                "bytes": src.stat().st_size,
                "bundled_as": str((Path("reproducible_source") / rel).as_posix()),
            }
        )
    write("SOURCE_FILE_MAP.json", json.dumps(file_map, indent=2, sort_keys=True))

    # Dependency versions
    deps = run(
        [
            sys.executable,
            "-c",
            "import sys,numpy,torch; import importlib.metadata as m;\n"
            "pkgs=['numpy','torch','stable-baselines3','pytest','gymnasium'];\n"
            "print('python', sys.version);\n"
            "[print(p, m.version(p) if p!='torch' else torch.__version__) for p in pkgs]",
        ]
    )
    write("DEPENDENCY_VERSIONS.txt", deps.stdout + deps.stderr)

    # Tests
    test_cmd = [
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
        "-q",
        "--tb=short",
    ]
    proc = run(test_cmd)
    write(
        "OFFLINE_TEST_RECEIPT.txt",
        "CMD: " + " ".join(test_cmd) + f"\nexit={proc.returncode}\n\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}\n",
    )

    # Frozen schema/registry
    reg = run(
        [
            sys.executable,
            "-c",
            "import json; from cardx.h4.composer import frozen_registry_manifest, registry_digest;\n"
            "print(json.dumps({'registry_digest': registry_digest(), 'registry': frozen_registry_manifest()}, indent=2, sort_keys=True))",
        ]
    )
    write("FROZEN_SCHEMA_AND_REGISTRY.json", reg.stdout)

    # Integration contract
    ic = run(
        [
            sys.executable,
            "-c",
            "import json; from cardx.h4.integration import integration_contract_receipt; print(json.dumps(integration_contract_receipt(), indent=2, sort_keys=True))",
        ]
    )
    write("H1_H2_INTEGRATION_CONTRACT_RECEIPT.json", ic.stdout)

    # Cache decision
    write(
        "CACHE_DECISION.md",
        """# Component cache decision

**OFF.** Do not spend further research time optimizing component caching.

Existing warm recombine microbenchmarks do not establish a meaningful advantage over the
actual warm total `RelabelCache` path for same-spec offline / single-candidate use.
Default remains total label cache only.
""",
    )

    # Point to preserved prior matched-v1 evidence
    write(
        "PRIOR_MATCHED_V1_SCAN_LABEL.md",
        """# Prior H4-v0.1 scan (preserved, separate)

Label: `SEPARATE_TRAINING_ONLY_EVIDENCE_NOT_MODE_A_DONOR`

Archive: `runs/h1/matched-v1/attempt-control/transitions`

Evidence retained at:
`handover/CARDX_H4_v01_Offline_Modular_Reward_Implementation/PARITY_AND_CACHE_REPORT.json`

Not byte-identical to frozen Mode A donor. Do not treat as Mode A qualification.
""",
    )

    # Executive summary
    mode_a = {}
    parity = {}
    if (OUT / "DONOR_PROVENANCE_RECONCILIATION.json").exists():
        mode_a = json.loads((OUT / "DONOR_PROVENANCE_RECONCILIATION.json").read_text(encoding="utf-8"))
    if (OUT / "MODE_A_DONOR_PARITY_REPORT.json").exists():
        parity = json.loads((OUT / "MODE_A_DONOR_PARITY_REPORT.json").read_text(encoding="utf-8"))

    write(
        "EXECUTIVE_SUMMARY.md",
        f"""# CARDX H4 Live Integration Preflight — Executive Summary

**Boundary:** `{BOUNDARY}`

## Research decision response
H4-v0.1 offline engineering conditionally accepted. This package supplies reproducible source,
independent-style adversarial tests, Mode A donor provenance reconciliation, and a **proposed**
(not sealed) live 3-arm engineering smoke. **No live training executed.**

## Donor provenance
- Prior H4 scan used matched-v1 → labeled **SEPARATE_TRAINING_ONLY_EVIDENCE**
- Mode A donor digest verified: `{mode_a.get('loaded_mode_a_content_digest')}`
- Mode A parity: rows={parity.get('rows_compared')} float32_mismatches={parity.get('float32_mismatches')} ok={parity.get('parity_ok')}

## Tests
See `OFFLINE_TEST_RECEIPT.txt` (pytest exit={proc.returncode}).

## Live experiment
Proposed only — see `PROPOSED_LIVE_ENGINEERING_PROTOCOL.md` and `PROPOSED_AUTHORIZATION.json`.
Do not execute without explicit researcher seal.

## Restrictions respected
Zero new simulator / SAC / eval / LLM / paid. H3 frozen. No remote push.
""",
    )

    write(
        "SCIENTIFIC_LIMITATIONS.md",
        """# Limitations
- Live modular launch still forbidden
- No scientific policy comparison in proposed smoke
- Component cache remains OFF
- Matched-v1 prior scan is not Mode A evidence
- Exact online/offline equivalence under live restore is not yet demonstrated (proposed Arm C)
""",
    )

    write("WAIT_BOUNDARY.txt", f"{BOUNDARY}\npackaged_at={datetime.now(timezone.utc).isoformat()}\n")

    # Manifest excluding itself
    artifacts = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256_MANIFEST.json")
    manifest = {
        str(p.relative_to(OUT)).replace("\\", "/"): sha256_file(p) for p in artifacts
    }
    write("SHA256_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(Path("CARDX_H4_Live_Integration_Preflight") / p.relative_to(OUT)))
    print(
        json.dumps(
            {
                "zip": str(ZIP_PATH),
                "sha256": sha256_file(ZIP_PATH),
                "boundary": BOUNDARY,
                "pytest_exit": proc.returncode,
                "mode_a_parity_ok": parity.get("parity_ok"),
            },
            indent=2,
        )
    )
    return 0 if proc.returncode == 0 and parity.get("parity_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
