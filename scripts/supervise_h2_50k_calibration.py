"""Detached supervisor for H2 shared 50k→300k calibration pilot."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from cardx.transitions import read_json, write_json  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from detached_launch import claim_owner, launch_detached, now_iso, process_alive  # noqa: E402

EVIDENCE = ROOT / "handover" / "phase_h2_shared_50k_calibration"
RUN_ROOT = ROOT / "runs" / "h2" / "calibration" / "h2-shared-50k-cal-v1"
RUNNER = ROOT / "scripts" / "run_h2_shared_50k_calibration.py"
OWNER = RUN_ROOT / ".h2_shared_50k_calibration_supervisor.lock"
HEARTBEAT = EVIDENCE / "HEARTBEAT.json"
LOG = EVIDENCE / "supervisor.log"
POLL_S = 45
MAX_RESTARTS = 30
RESTART_DELAY_S = 20


def beat(**extra):
    payload = {"pid": os.getpid(), "ppid": os.getppid(), "updated_at": now_iso(), **extra}
    write_json(HEARTBEAT, payload)
    write_json(EVIDENCE / "SUPERVISOR_STATUS.json", payload)


def wait_ram(min_gib: float = 2.0) -> None:
    target = int(min_gib * (1 << 30)) + (1 << 30)
    stable = None
    while True:
        avail, _, _ = memory_bytes()
        beat(phase="wait_ram", available_ram_bytes=avail, target_ram_bytes=target)
        if avail is not None and avail >= target:
            stable = time.time() if stable is None else stable
            if time.time() - stable >= 30:
                return
        else:
            stable = None
        time.sleep(10)


def runner_argv(base_argv: list[str]) -> list[str]:
    argv = list(base_argv)
    has_progress = any(
        (RUN_ROOT / "candidates" / cid / "checkpoint_link.json").is_file()
        for cid in ("R_A", "R_B", "R_C", "R_E")
    )
    if has_progress and "--continue" not in argv and "--preflight-only" not in argv:
        argv = ["--continue", *argv]
    return argv


def launch_runner(argv: list[str], *, restart: int) -> int:
    cmd = [sys.executable, "-B", "-u", str(RUNNER), *argv]
    beat(phase="launch_runner", cmd=cmd, restart=restart)
    receipt = EVIDENCE / ("SUPERVISOR_LAUNCH.json" if restart == 0 else f"SUPERVISOR_RELAUNCH_{restart:02d}.json")
    launch = launch_detached(
        cmd,
        cwd=ROOT,
        log_path=LOG,
        receipt_path=receipt,
        task_name="CARDX_H2_Shared50kCalibration",
    )
    if not launch.get("ok"):
        beat(phase="launch_failed", launch=launch, restart=restart)
        raise SystemExit(f"Detached launch failed: {launch}")
    worker_pid = int(launch["pid"])
    beat(phase="wait_runner", worker_pid=worker_pid, restart=restart, log=str(LOG.relative_to(ROOT)))
    return worker_pid


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    claim_owner(OWNER)
    wait_ram()

    base_argv = [a for a in sys.argv[1:] if a != "--"]
    restart = 0
    worker_pid = launch_runner(runner_argv(base_argv), restart=restart)

    while True:
        if (RUN_ROOT / "CALIBRATION_COMPLETE.json").is_file():
            beat(phase="runner_complete", restart=restart)
            write_json(EVIDENCE / "SUPERVISOR_COMPLETE.json", {
                "completed_at": now_iso(),
                "result": read_json(RUN_ROOT / "CALIBRATION_COMPLETE.json"),
                "restarts": restart,
            })
            return

        alive = process_alive(worker_pid) if worker_pid else None
        beat(phase="poll_runner", worker_pid=worker_pid, worker_alive=alive, restart=restart)
        if worker_pid and alive is False:
            tail = LOG.read_text(encoding="utf-8", errors="replace")[-12_000:] if LOG.is_file() else ""
            if (RUN_ROOT / "CALIBRATION_COMPLETE.json").is_file():
                continue
            # Permanent budget/config faults: do not spin the restart loop.
            permanent = (
                "Insufficient train_probe",
                "Insufficient development",
                "Insufficient reconstruction",
                "Attempt journal identity or limits differ",
            )
            if any(p in tail for p in permanent):
                beat(phase="runner_permanent_fault", restart=restart, tail=tail[-2000:])
                raise RuntimeError(
                    f"Calibration runner hit a permanent fault (no auto-restart)\n{tail[-4000:]}"
                )
            restart += 1
            beat(phase="runner_exited_early", restart=restart, tail=tail[-4000:])
            if restart > MAX_RESTARTS:
                raise RuntimeError(
                    f"Calibration runner exited {restart - 1} times before CALIBRATION_COMPLETE.json\n{tail}"
                )
            time.sleep(RESTART_DELAY_S)
            wait_ram()
            worker_pid = launch_runner(runner_argv(base_argv), restart=restart)
            continue
        time.sleep(POLL_S)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        beat(phase="supervisor_failed", error=str(exc))
        raise
