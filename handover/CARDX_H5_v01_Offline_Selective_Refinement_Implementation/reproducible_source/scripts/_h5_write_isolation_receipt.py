#!/usr/bin/env python3
"""Record isolated H5 snapshot of current H4 sources (no H4 live mutation)."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISO = Path(r"D:\Thesis\Implementation\cardx_h5_v01_isolated")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    if ISO.exists():
        shutil.rmtree(ISO)
    ISO.mkdir(parents=True)
    # Snapshot H4 + package markers only (not live runs/).
    for rel in (
        "src/cardx/h4",
        "src/cardx/__init__.py",
        "handover/CARDX_H4_Deep_Research_and_Modular_Reward_Architecture/ARCHIVED_REWARD_MAPPING.json",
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

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip()
    files = []
    for p in sorted((ROOT / "src" / "cardx" / "h4").rglob("*.py")):
        files.append(
            {
                "path": str(p.relative_to(ROOT)).replace("\\", "/"),
                "sha256": sha256_file(p),
                "bytes": p.stat().st_size,
            }
        )
    receipt = {
        "isolation": "sibling_directory_snapshot",
        "isolated_root": str(ISO),
        "base_repo": str(ROOT),
        "branch": branch,
        "head": head,
        "h4_live_qualification_preserved": True,
        "h4_live_package": "handover/CARDX_H4_Live_Engineering_Qualification_Review.zip",
        "h4_live_assumed_complete": False,
        "h3_frozen": True,
        "no_merge": True,
        "no_remote_push": True,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "h4_source_files": files,
    }
    (ISO / "ISOLATION_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"isolated_root": str(ISO), "h4_files": len(files), "head": head}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
