"""Detached Reward C supervisor: randomized O/F order → package review."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from cardx.transitions import read_json, write_json  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from detached_launch import claim_owner, now_iso, process_alive  # noqa: E402

OUT = ROOT / "handover" / "phase_reward_c_execution"
CONTROL_AUTH = OUT / "AUTHORIZATION_CONTROL.json"
TREATMENT_AUTH = OUT / "AUTHORIZATION_TREATMENT.json"
RUNNER = ROOT / "scripts" / "run_h1_matched_arm.py"
CONTROL = ROOT / "runs" / "h1" / "reward-c-v0" / "attempt-control"
TREATMENT = ROOT / "runs" / "h1" / "reward-c-v0" / "attempt-treatment"
OWNER = ROOT / "runs" / "h1" / ".h1_reward_c_supervisor.lock"
HEARTBEAT = OUT / "HEARTBEAT.json"
POLL_S = 30


def beat(**extra):
    payload = {"pid": os.getpid(), "ppid": os.getppid(), "updated_at": now_iso(), **extra}
    write_json(HEARTBEAT, payload)
    write_json(OUT / "SUPERVISOR_STATUS.json", payload)
    # Live project discoverability
    state_path = ROOT / "research" / "master_plan" / "PROJECT_STATE.json"
    try:
        state = read_json(state_path)
        active = state.get("active_h1_execution") or {}
        active["heartbeat"] = payload
        state["active_h1_execution"] = active
        state["updated_at"] = now_iso()
        write_json(state_path, state)
    except Exception as exc:  # noqa: BLE001 — never kill science for heartbeat mirror
        beat_err = OUT / "HEARTBEAT_STATE_MIRROR_ERROR.txt"
        beat_err.write_text(f"{now_iso()} {exc}\n", encoding="utf-8")


def wait_ram(auth: Path):
    min_ram = int((read_json(auth).get("resources") or {}).get("min_available_ram_bytes") or (2 << 30))
    target = min_ram + (1 << 30)
    stable = None
    while True:
        avail, _, _ = memory_bytes()
        beat(phase="wait_ram", available_ram_bytes=avail, target_ram_bytes=target)
        if avail is not None and avail >= target:
            stable = time.time() if stable is None else stable
            if time.time() - stable >= 30:
                return avail
        else:
            stable = None
        time.sleep(10)


def run_arm(auth: Path, label: str, root: Path, *, resume: bool = False) -> dict:
    wait_ram(auth)
    log = OUT / f"{label}_run.log"
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "CARDX_H1_EVIDENCE": str(OUT),
    }
    stream = log.open("a" if resume else "w", encoding="utf-8")
    cmd = [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(auth)]
    if resume:
        cmd.append("--resume")
        stream.write(f"\n--- resume {now_iso()} ---\n")
        stream.flush()
    beat(phase=f"launch_{label}", resume=resume)
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(ROOT), env=env, stdout=stream, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        )
    except Exception:
        stream.close()
        raise
    write_json(OUT / f"{label.upper()}_LAUNCH.json", {
        "pid": proc.pid,
        "started_at": now_iso(),
        "log": str(log.relative_to(ROOT)).replace("\\", "/"),
        "authorization": str(auth.relative_to(ROOT)).replace("\\", "/"),
    })
    try:
        while True:
            beat(phase=f"wait_{label}", worker_pid=proc.pid, worker_alive=process_alive(proc.pid))
            if (root / "result.json").is_file():
                if proc.wait(timeout=120) != 0:
                    raise RuntimeError(f"{label} exited unsuccessfully after result publication")
                return read_json(root / "result.json")
            rc = proc.poll()
            if rc is not None:
                time.sleep(5)
                if rc == 0 and (root / "result.json").is_file():
                    return read_json(root / "result.json")
                raise RuntimeError(
                    f"{label} exited rc={rc}\n{log.read_text(encoding='utf-8', errors='replace')[-8000:]}"
                )
            idx = root / "recovery_index"
            latest = sorted(idx.glob("*.json"))[-1].name if idx.is_dir() and any(idx.glob("*.json")) else None
            beat(phase=f"wait_{label}", worker_pid=proc.pid, latest_recovery=latest)
            time.sleep(POLL_S)
    finally:
        stream.close()


def set_current_arm(arm: str):
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    active = state.get("active_h1_execution") or {}
    active["current_arm"] = arm
    state["active_h1_execution"] = active
    state["updated_at"] = now_iso()
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    claim_owner(OWNER)
    order = read_json(OUT / "ARM_EXECUTION_ORDER.json")["execution_order"]
    beat(phase="supervisor_start", execution_order=order)
    write_json(OUT / "BLOCK_LAUNCH.json", {"started_at": now_iso(), "execution_order": order})

    results = {}
    for arm in order:
        set_current_arm(arm)
        auth = TREATMENT_AUTH if arm == "treatment" else CONTROL_AUTH
        root = TREATMENT if arm == "treatment" else CONTROL
        label = "treatment" if arm == "treatment" else "control"
        beat(phase=f"start_{label}")
        result = run_arm(auth, label, root)
        results[arm] = result
        write_json(OUT / f"{label.upper()}_COMPLETE.json", {
            "completed_at": now_iso(),
            "result": result,
        })
        beat(phase=f"complete_{label}")

    write_json(OUT / "BLOCK_COMPLETE.json", {
        "completed_at": now_iso(),
        "execution_order": order,
        "arms": {k: {"quality_target": (v or {}).get("quality_target")} for k, v in results.items()},
    })
    beat(phase="packaging")
    pkg = subprocess.run(
        [sys.executable, "-B", "-u", str(ROOT / "scripts" / "package_reward_c_review.py")],
        cwd=str(ROOT),
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
    )
    write_json(OUT / "PACKAGE_RECEIPT.json", {
        "completed_at": now_iso(),
        "returncode": pkg.returncode,
        "stdout_tail": (pkg.stdout or "")[-4000:],
        "stderr_tail": (pkg.stderr or "")[-4000:],
    })
    if pkg.returncode != 0:
        beat(phase="package_failed", returncode=pkg.returncode)
        raise SystemExit(f"packaging failed rc={pkg.returncode}")
    beat(phase="supervisor_complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        beat(phase="supervisor_failed", error=str(exc))
        raise
