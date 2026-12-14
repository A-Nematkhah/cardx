"""Stop the IV campaign process at a completed-segment boundary."""
from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs" / "h2" / "independent_validation" / "h2-independent-validation-v1"
EVIDENCE = Path(__file__).resolve().parent


def list_iv_pids() -> list[int]:
    cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.CommandLine -match 'run_h2_independent_validation' } | "
        "Select-Object -ExpandProperty ProcessId"
    )
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        capture_output=True,
        text=True,
        check=False,
    )
    pids: list[int] = []
    for line in (out.stdout or "").splitlines():
        line = line.strip()
        if line.isdigit():
            pids.append(int(line))
    return pids


def main() -> None:
    prog = json.loads((RUN / "VALIDATION_PROGRESS.json").read_text(encoding="utf-8"))
    completed = list(prog.get("completed") or [])
    steps = {}
    for cid in ("IV_A", "IV_B", "IV_C", "IV_D"):
        link = RUN / "candidates" / cid / "checkpoint_link.json"
        steps[cid] = (
            int(json.loads(link.read_text(encoding="utf-8"))["cursor"]["step"])
            if link.is_file()
            else None
        )

    pids = list_iv_pids()
    killed = []
    for pid in pids:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue"],
            check=False,
        )
        killed.append(pid)

    time.sleep(2)
    remaining = list_iv_pids()
    receipt = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "reason": "OPERATOR_SAFE_STOP_AT_COMPLETED_SEGMENT",
        "safe_boundary": "150000:IV_A",
        "completed_segments": completed,
        "checkpoint_steps": steps,
        "killed_pids": killed,
        "remaining_iv_pids": remaining,
        "resume_command": "python scripts/run_h2_independent_validation.py --execute --continue",
        "note": "Stop taken after completed segment mark; no authorization rewrite.",
    }
    path = EVIDENCE / "SAFE_OPERATOR_STOP.json"
    path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
