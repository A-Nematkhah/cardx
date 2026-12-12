"""Read-only diagnostic for the retired Block 2 lock repair.

The one-time clearance receipt is historical evidence. New supervisors perform
their own serialized claim. A reused PID requires manual ownership review.
"""
import json
from pathlib import Path

from detached_launch import process_alive

OWNER = Path(__file__).resolve().parents[1] / "runs/h1/.h1_v2_supervisor.lock"


def main() -> None:
    if not OWNER.is_file():
        print(json.dumps({"status": "NO_LOCK"}))
        return
    pid = json.loads(OWNER.read_text(encoding="utf-8"))["pid"]
    if not pid or process_alive(pid):
        raise SystemExit(f"Unresolved or live owner pid={pid}. Lock retained.")
    print(json.dumps({"status": "DEAD_PID_LOCK_RETAINED", "pid": pid}))


if __name__ == "__main__":
    main()
