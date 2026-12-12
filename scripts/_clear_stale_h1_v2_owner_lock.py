"""Clear stale H1 v2 supervisor owner lock after PID reuse to unrelated conhost."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from detached_launch import process_alive

ROOT = Path(__file__).resolve().parents[1]
OWNER = ROOT / "runs/h1/.h1_v2_supervisor.lock"
OUT = ROOT / "handover/phase_h1_execution_v2"
TEH = timezone(timedelta(hours=3, minutes=30))


def main() -> None:
    if not OWNER.is_file():
        print(json.dumps({"status": "NO_LOCK"}))
        return
    prev = json.loads(OWNER.read_text(encoding="utf-8"))
    pid = prev.get("pid")
    alive = process_alive(pid)
    # Identify current process holding the PID if any.
    identity = None
    try:
        import subprocess

        probe = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        )
        identity = (probe.stdout or "").strip()
    except Exception as exc:  # noqa: BLE001
        identity = f"probe_failed:{exc}"

    # Only clear when the lock PID is dead OR clearly not a python supervisor.
    is_pythonish = identity.lower().startswith('"python') if identity else False
    if alive and is_pythonish:
        raise SystemExit(f"Refuse to clear live python owner lock: pid={pid} identity={identity}")

    receipt = {
        "status": "STALE_OWNER_LOCK_CLEARED",
        "cleared_at": datetime.now(TEH).isoformat(),
        "previous_lock": prev,
        "pid_alive": alive,
        "pid_identity": identity,
        "reason": (
            "Original Block2 supervisor dead (stale HEARTBEAT wait_control; worker dead). "
            "Lock PID was recycled to an unrelated conhost.exe; clearing so a new "
            "supervise_h1_block2_detached.py can acquire ownership and resume Control."
        ),
        "evidence_preserved": [
            "runs/h1/matched-v2/attempt-control",
            "runs/h1/matched-v2/attempt-treatment/result.json",
            "handover/phase_h1_execution_v2",
        ],
    }
    backup = OUT / "STALE_OWNER_LOCK_CLEARED.json"
    backup.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    OWNER.unlink()
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
