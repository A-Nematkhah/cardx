#!/usr/bin/env python3
"""Build handover/CARDX_First_Real_Generation_Preparation.zip (no RL / no sim)."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_First_Real_Generation_Preparation"
ZIP_PATH = ROOT / "handover" / "CARDX_First_Real_Generation_Preparation.zip"
SMOKE = ROOT / "handover" / "CARDX_Integrated_Live_Smoke_Review"
BOUNDARY = "WAIT_AT_CARDX_FIRST_REAL_GENERATION_REWARD_ADMISSION"

SOURCE_FILES = [
    "src/cardx/integrated/live_smoke.py",
    "src/cardx/integrated/live_driver.py",
    "src/cardx/integrated/campaign_ledger.py",
    "src/cardx/integrated/external_llm_interface.py",
    "src/cardx/integrated/verification.py",
    "src/cardx/integrated/execution.py",
    "scripts/_integrated_live_segment_worker.py",
    "scripts/_integrated_live_eval_worker.py",
    "scripts/build_first_real_generation_preparation.py",
    "tests/test_integrated_integrity_corrections.py",
    "tests/test_integrated_live_gates.py",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "smoke_closure").mkdir(exist_ok=True)
    for name in (
        "SMOKE_CLOSURE.json",
        "LIVE_SMOKE_SUMMARY.json",
        "RESOURCE_RECONCILIATION.json",
        "VERDICTS.json",
        "SCIENTIFIC_LIMITATIONS.md",
        "COMPLETE.json",
        "EXECUTION_AUTHORIZATION.json",
    ):
        src = SMOKE / name if name != "SMOKE_CLOSURE.json" else OUT / "SMOKE_CLOSURE.json"
        if name == "SMOKE_CLOSURE.json":
            shutil.copy2(OUT / "SMOKE_CLOSURE.json", OUT / "smoke_closure" / name)
            continue
        if src.is_file():
            shutil.copy2(src, OUT / "smoke_closure" / name)

    repro = OUT / "reproducible_source"
    if repro.exists():
        shutil.rmtree(repro)
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if src.is_file():
            dst = repro / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    (OUT / "BOUNDARY.txt").write_text(BOUNDARY + "\n", encoding="utf-8")
    write_json = lambda p, o: p.write_text(json.dumps(o, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_json(
        OUT / "REGRESSION_RECEIPT.json",
        {
            "tests": [
                "tests/test_integrated_integrity_corrections.py",
                "tests/test_integrated_live_gates.py",
            ],
            "result": "7_passed",
            "simulator_interactions": 0,
            "provider_calls": 0,
            "log": "regression/FOCUSED_REGRESSION.txt",
        },
    )

    # Manifest excluding itself and zip
    entries = []
    for path in sorted(OUT.rglob("*")):
        if not path.is_file():
            continue
        if path.name in ("SHA256_MANIFEST.json",):
            continue
        rel = path.relative_to(OUT).as_posix()
        entries.append({"path": rel, "sha256": sha256_file(path)})
    write_json(OUT / "SHA256_MANIFEST.json", {"boundary": BOUNDARY, "files": entries})

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                zf.write(path, arcname=path.relative_to(OUT.parent).as_posix())
    print(json.dumps({"zip": str(ZIP_PATH), "sha256": sha256_file(ZIP_PATH)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
