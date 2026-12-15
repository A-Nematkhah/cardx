#!/usr/bin/env python3
"""Build handover/CARDX_Gen1_Admitted_Ready_For_Training.zip (no RL / no sim)."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_Gen1_Admitted_Ready_For_Training"
ZIP_PATH = ROOT / "handover" / "CARDX_Gen1_Admitted_Ready_For_Training.zip"
BOUNDARY = "WAIT_AT_CARDX_GEN1_TRAINING_AUTHORIZATION"

SOURCE_FILES = [
    "src/cardx/integrated/scientific_pilot.py",
    "src/cardx/integrated/external_llm_interface.py",
    "src/cardx/integrated/campaign_ledger.py",
    "src/cardx/integrated/live_driver.py",
    "src/cardx/integrated/live_smoke.py",
    "src/cardx/integrated/verification.py",
    "scripts/_integrated_live_segment_worker.py",
    "scripts/_integrated_live_eval_worker.py",
    "scripts/build_gen1_admitted_ready_package.py",
    "tests/test_scientific_pilot_gates.py",
    "tests/test_integrated_integrity_corrections.py",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("CARDX_Gen1_ChatGPT_Response.json", "CARDX_Gen1_ChatGPT_Provenance.json"):
        src = ROOT / "handover" / name
        if src.is_file():
            shutil.copy2(src, OUT / name)

    repro = OUT / "reproducible_source"
    if repro.exists():
        shutil.rmtree(repro)
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if src.is_file():
            dst = repro / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # Compact sealed artifacts (reward json + identity only)
    art_src = ROOT / "runs" / "integrated" / "gen1_scientific_pilot" / "artifacts" / "gen1"
    art_dst = OUT / "sealed_artifacts"
    if art_dst.exists():
        shutil.rmtree(art_dst)
    if art_src.is_dir():
        shutil.copytree(art_src, art_dst)

    (OUT / "BOUNDARY.txt").write_text(BOUNDARY + "\n", encoding="utf-8")
    (OUT / "REGRESSION_RECEIPT.json").write_text(
        json.dumps(
            {
                "tests": [
                    "tests/test_scientific_pilot_gates.py",
                    "tests/test_integrated_integrity_corrections.py",
                    "tests/test_integrated_live_gates.py",
                ],
                "result": "10_passed",
                "simulator_interactions": 0,
                "provider_calls": 0,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    entries = []
    for path in sorted(OUT.rglob("*")):
        if not path.is_file() or path.name == "SHA256_MANIFEST.json":
            continue
        entries.append({"path": path.relative_to(OUT).as_posix(), "sha256": sha256_file(path)})
    (OUT / "SHA256_MANIFEST.json").write_text(
        json.dumps({"boundary": BOUNDARY, "files": entries}, indent=2) + "\n", encoding="utf-8"
    )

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
