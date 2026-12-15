"""Supervise IV --continue until complete or hard blocker. No ceiling changes."""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psutil

ROOT = Path(".").resolve()
RUN = ROOT / "runs/h2/independent_validation/h2-independent-validation-v1"
EV = ROOT / "handover/phase_h2_independent_validation"
LOG = EV / "iv_supervise_resume.log"
MIN_RAM = 3221225472
MIN_DISK = 50 * (1 << 30)
MAX_OUTER = 40


def log(msg: str) -> None:
    line = f"{datetime.now().astimezone().isoformat()} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def progress() -> dict:
    return json.loads((RUN / "VALIDATION_PROGRESS.json").read_text(encoding="utf-8"))


def wait_resources(timeout_s: float = 1800) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        avail = psutil.virtual_memory().available
        free = shutil.disk_usage("D:/").free
        if avail >= MIN_RAM and free >= MIN_DISK:
            return True
        log(f"waiting_resources avail_gib={avail/(1<<30):.2f} free_disk_gib={free/(1<<30):.2f}")
        time.sleep(30)
    return False


def main() -> int:
    for outer in range(1, MAX_OUTER + 1):
        if (RUN / "VALIDATION_COMPLETE.json").is_file():
            log("already_complete")
            return 0
        prog = progress()
        failed = int(prog.get("failed_train_attempts") or 0)
        n = len(prog.get("completed") or [])
        log(f"outer={outer} completed={n}/24 failed={failed}")
        if failed >= 24:
            log("MAX_FAILED_TRAIN_ATTEMPTS")
            return 2
        if not wait_resources():
            log("RESOURCE_WAIT_TIMEOUT")
            return 3
        log_path = EV / f"iv_run_resume_sup_{outer}.log"
        with log_path.open("w", encoding="utf-8") as fh:
            proc = subprocess.run(
                ["python", "scripts/run_h2_independent_validation.py", "--execute", "--continue"],
                cwd=str(ROOT),
                stdout=fh,
                stderr=subprocess.STDOUT,
                env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": "src"},
            )
        log(f"exit={proc.returncode} log={log_path.name}")
        if (RUN / "VALIDATION_COMPLETE.json").is_file():
            log("VALIDATION_COMPLETE")
            return 0
        # inspect tail for reason
        text = log_path.read_text(encoding="utf-8", errors="replace")
        if "Available RAM below authorized minimum" in text:
            log("ram_stop_will_retry")
            time.sleep(60)
            continue
        if "Free disk below authorized minimum" in text:
            log("disk_stop_will_retry_after_wait")
            time.sleep(60)
            continue
        if proc.returncode == 0:
            log("zero_exit_without_complete")
            return 4
        # transient path errors after reclaim/repair should not exhaust outer loop silently
        if "FileNotFoundError" in text or "Latest recovery index" in text:
            log("recovery_integrity_failure_stop_for_repair")
            return 6
        log("hard_failure_stop")
        return proc.returncode or 1
    log("MAX_OUTER_REACHED")
    return 5


if __name__ == "__main__":
    raise SystemExit(main())
