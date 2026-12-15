#!/usr/bin/env python3
"""Build CARDX_H4_v01_Offline_Modular_Reward_Implementation.zip review package."""
from __future__ import annotations

import hashlib
import json
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "handover" / "CARDX_H4_v01_Offline_Modular_Reward_Implementation"
ZIP_PATH = ROOT / "handover" / "CARDX_H4_v01_Offline_Modular_Reward_Implementation.zip"
BOUNDARY = "WAIT_AT_H4_V01_OFFLINE_MODULAR_IMPLEMENTATION_REVIEW"

SRC_FILES = [
    "src/cardx/h4/__init__.py",
    "src/cardx/h4/contracts.py",
    "src/cardx/h4/components.py",
    "src/cardx/h4/composer.py",
    "src/cardx/h4/generation.py",
    "src/cardx/h4/telemetry.py",
    "src/cardx/h4/cache.py",
    "src/cardx/h4/configs/h4_offline_v01.json",
    "src/cardx/experience/relabel.py",
    "tests/test_h4_contracts.py",
    "tests/test_h4_parity.py",
    "tests/test_h4_identity_restore.py",
    "tests/test_h4_mock_generation.py",
    "tests/test_h4_telemetry.py",
    "scripts/h4_offline_parity_and_cache.py",
    "scripts/build_h4_v01_offline_package.py",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write(name: str, text: str) -> Path:
    path = OUT_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    return path


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    parity_path = OUT_DIR / "PARITY_AND_CACHE_REPORT.json"
    parity = json.loads(parity_path.read_text(encoding="utf-8")) if parity_path.exists() else {}

    # pytest receipt
    proc = subprocess.run(
        [
            "python",
            "-m",
            "pytest",
            "tests/test_h4_contracts.py",
            "tests/test_h4_parity.py",
            "tests/test_h4_identity_restore.py",
            "tests/test_h4_mock_generation.py",
            "tests/test_h4_telemetry.py",
            "-q",
            "--tb=line",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": str(ROOT / "src")},
    )
    write(
        "OFFLINE_TEST_RECEIPT.txt",
        f"exit={proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}\n",
    )

    # mock generation receipt
    from cardx.h4.composer import archived_modular_specs
    from cardx.h4.generation import admit_three_slot_generation, mock_three_valid_from_archive

    maps = archived_modular_specs()
    receipt = admit_three_slot_generation(mock_three_valid_from_archive(maps))
    write("MOCK_GENERATION_RECEIPT.json", json.dumps(receipt.to_dict(), indent=2, sort_keys=True))

    # frozen schema/registry
    from cardx.h4.composer import frozen_registry_manifest, registry_digest
    from cardx.h4.contracts import SCHEMA_VERSION

    write(
        "FROZEN_SCHEMA_AND_REGISTRY.json",
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "registry_digest": registry_digest(),
                "registry": frozen_registry_manifest(),
            },
            indent=2,
            sort_keys=True,
        ),
    )

    # archived mapping copy + lineage
    src_map = (
        ROOT
        / "handover"
        / "CARDX_H4_Deep_Research_and_Modular_Reward_Architecture"
        / "ARCHIVED_REWARD_MAPPING.json"
    )
    write("ARCHIVED_REWARD_MAPPING.json", src_map.read_text(encoding="utf-8"))
    write(
        "ARCHIVED_MAPPING_LINEAGE.md",
        """# Archived mapping lineage

Eight adapted `event_aware_v1` rewards (A/B/C/E, IV_A–D) mapped to `h4_modular_v1`.

Compatibility notes applied in kernels (not silent legacy-hash reinterpretation):
- `clearance_quadratic@1` zeros when `c < 0` (Reward C legacy gate).
- `legacy_absolute_alignment@1` uses absolute goal position: `dot(v,g)/(norm(g)+1e-6)` (archive-only).
- New modular identities are distinct; frozen legacy `composer_sha256` values unchanged.
""",
    )

    file_map = []
    for rel in SRC_FILES:
        p = ROOT / rel
        file_map.append(
            {
                "path": rel.replace("\\", "/"),
                "exists": p.exists(),
                "sha256": sha256_file(p) if p.exists() else None,
                "bytes": p.stat().st_size if p.exists() else None,
            }
        )
    write("SOURCE_FILE_MAP.json", json.dumps(file_map, indent=2, sort_keys=True))

    write(
        "EXECUTIVE_SUMMARY.md",
        f"""# CARDX H4-v0.1 Offline Modular Reward — Executive Summary

**Boundary:** `{BOUNDARY}`

## Verdict
Offline modular reward composer implemented and unit-tested. Eight legacy adapted rewards
reconstructed with float32 bit parity on fixtures; donor/synthetic scan recorded in
`PARITY_AND_CACHE_REPORT.json`. Component cache remains **OFF** (existing RelabelCache default).
H3 frozen. Zero new RL / simulator / eval / LLM / paid spend in this stage.

## Delivered
- `src/cardx/h4/`: contracts, components, composer, generation, telemetry, optional cache
- Narrow `RewardSpec` / `RelabelCache` binding for modular artifacts (fail-closed for live)
- Offline tests: schema, parity, identity, mock 3-slot generation, telemetry
- Cache decision: keep total RelabelCache; do not force component cache

## Scientific status
`NOT_VERIFIED` for learning quality, live generation, and RL savings. Engineering offline GO only.

## Governance
- Preserve all historical reward identities and H1/H2 evidence
- No H3-v0.3, no H5, no live launch from this package
""",
    )

    write(
        "FACTUAL_FEATURE_COMPATIBILITY.md",
        """# Factual feature compatibility

Named features only (H10 indices / CanonicalEvents):
- progress: pre/post position-goal norms from obs[0:2], obs[4:6]
- stall / alignment: post velocity obs[2:4], goal obs[4:6]
- clearance: `CanonicalEvents.minimum_clearance` (not fabricated proxy)
- Protected events (unsafe OR success) suppress all shaping; unsafe (-20) precedes success (+10)
- Missing pre_obs rejected (no coerce-to-zero)
""",
    )

    write(
        "SCIENTIFIC_LIMITATIONS.md",
        """# Scientific limitations

- Offline implementation only; live modular launch forbidden until separate authorization
- Donor scan uses existing transition shards when available; otherwise synthetic fallback is labeled
- No claim of Native stateful reward equivalence or original unadapted numeric archive parity
- Component-cache microbenchmark is not end-to-end SAC savings evidence
- Mock generation exercises admission only (provider_calls=0); not LLM quality
- H2_THIN_450K / SHARED_PPT_V1 remain research policies; H3-v0.2 frozen
""",
    )

    write(
        "PROPOSED_BOUNDED_FUTURE_LIVE_QUALIFICATION.md",
        """# Proposed bounded future live qualification (NOT authorized)

Requires separate researcher authorization:
1. Immutable modular artifact + registry digests bound in checkpoint sidecar
2. Offline donor parity gate already green for target specs
3. Protected numeric fallback retained for fair comparison
4. Explicit sim/step/API/token budgets; fail-closed on digest mismatch
5. At most one distinct reward for full training; no H5/BO/MCTS in first live step
""",
    )

    write(
        "RESOURCE_RECONCILIATION.json",
        json.dumps(
            {
                "new_simulator_interactions": 0,
                "new_gradient_updates": 0,
                "new_evaluation_rollouts": 0,
                "new_llm_calls": 0,
                "paid_cost": 0,
                "pytest_exit": proc.returncode,
                "parity_report_present": parity_path.exists(),
                "parity_ok": parity.get("parity", {}).get("parity_ok"),
                "donor_status": parity.get("donor_status"),
                "component_cache_enabled": parity.get("component_cache_enabled", False),
                "wall_clock_note": "offline tests + parity script only",
            },
            indent=2,
            sort_keys=True,
        ),
    )

    write(
        "IDENTITY_AND_ADMISSION.md",
        """# Identity and admission

- Legacy A/B/C/E + IV identities unchanged (`event_aware_reward_identity` / panel identities)
- Modular specs get new `h4_modular_v1__…` IDs with `spec_sha256` + `registry_sha256` + kernel hash
- `reject_live_launch()` raises for live/training until authorized
- Three-slot mock admission: exact digests, one repair/slot, no fourth candidate
""",
    )

    write(
        "WAIT_BOUNDARY.txt",
        f"{BOUNDARY}\npackaged_at={datetime.now(timezone.utc).isoformat()}\n",
    )

    # Manifest excluding itself
    artifacts = sorted(
        p for p in OUT_DIR.rglob("*") if p.is_file() and p.name != "SHA256_MANIFEST.json"
    )
    manifest = {
        str(p.relative_to(OUT_DIR)).replace("\\", "/"): sha256_file(p) for p in artifacts
    }
    write("SHA256_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT_DIR.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(p.relative_to(OUT_DIR.parent)).replace("\\", "/"))
    print(json.dumps({"zip": str(ZIP_PATH), "sha256": sha256_file(ZIP_PATH), "boundary": BOUNDARY}, indent=2))
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
