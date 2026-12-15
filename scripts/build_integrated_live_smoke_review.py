#!/usr/bin/env python3
"""Build handover/CARDX_Integrated_Live_Smoke_Review.zip after live smoke."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_Integrated_Live_Smoke_Review"
ZIP_PATH = ROOT / "handover" / "CARDX_Integrated_Live_Smoke_Review.zip"
RUN = ROOT / "runs" / "integrated" / "live_smoke_v1"
BOUNDARY = "WAIT_AT_CARDX_INTEGRATED_LIVE_SMOKE_REVIEW"

SOURCE_FILES = [
    "src/cardx/integrated/live_smoke.py",
    "src/cardx/integrated/live_driver.py",
    "src/cardx/integrated/verification.py",
    "src/cardx/integrated/execution.py",
    "src/cardx/integrated/pipeline.py",
    "src/cardx/integrated/__init__.py",
    "src/cardx/h5/feedback.py",
    "src/cardx/h5/transaction.py",
    "src/cardx/h5/evidence_store.py",
    "src/cardx/h5/durable_ledger.py",
    "src/cardx/h4/integration.py",
    "src/cardx/h2/adapter.py",
    "src/cardx/h2/policy.py",
    "src/cardx/h2/contracts.py",
    "src/cardx/h2/live_train.py",
    "scripts/_integrated_live_segment_worker.py",
    "scripts/_integrated_live_eval_worker.py",
    "scripts/build_integrated_live_smoke_review.py",
    "tests/test_integrated_live_gates.py",
    "tests/test_integrated_actual_execution.py",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    repro = OUT / "reproducible_source"
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if src.is_file():
            dst = repro / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # Copy compact run receipts (not donor banks / model zips)
    receipts_dst = OUT / "run_receipts"
    if (RUN / "receipts").exists():
        if receipts_dst.exists():
            shutil.rmtree(receipts_dst)
        shutil.copytree(RUN / "receipts", receipts_dst)
    for name in (
        "EXECUTION_AUTHORIZATION.json",
        "COMPLETE.json",
    ):
        p = RUN / name
        if p.is_file():
            shutil.copy2(p, OUT / name)

    # Strip large row payloads from eval receipts in package copy
    if receipts_dst.exists():
        for p in receipts_dst.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if "rows" in data and isinstance(data["rows"], list) and len(data["rows"]) > 5:
                data["rows_count"] = len(data["rows"])
                data["rows_sample"] = data["rows"][:2]
                del data["rows"]
                p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    (OUT / "BOUNDARY.txt").write_text(BOUNDARY + "\n", encoding="utf-8")
    files = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256_MANIFEST.json")
    manifest = {str(p.relative_to(OUT)).replace("\\", "/"): sha256_file(p) for p in files}
    (OUT / "SHA256_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(p.relative_to(OUT.parent)).replace("\\", "/"))
    print(json.dumps({"zip": str(ZIP_PATH), "sha256": sha256_file(ZIP_PATH)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
