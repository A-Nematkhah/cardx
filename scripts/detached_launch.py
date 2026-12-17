"""Windows-aware detached process launch that survives parent/Cursor job exit.

Uses CREATE_BREAKAWAY_FROM_JOB when possible, with a scheduled-task fallback when
the current process is trapped in a non-breakaway Job Object.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

TEH = timezone(timedelta(hours=3, minutes=30))

# Win32 creation flags
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_CONSOLE = 0x00000010


def now_iso() -> str:
    return datetime.now(TEH).isoformat()


def _env_with_pythonpath(root: Path, extra: dict | None = None) -> dict:
    env = {**os.environ, "PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    if extra:
        env.update(extra)
    return env


def launch_breakaway(cmd: list[str], *, cwd: Path, log_path: Path, env: dict | None = None) -> dict:
    """Launch a child that should outlive this process and its Job Object."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    creationflags = (
        DETACHED_PROCESS
        | CREATE_NEW_PROCESS_GROUP
        | CREATE_BREAKAWAY_FROM_JOB
        | CREATE_NO_WINDOW
    )
    stdout = log_path.open("a", encoding="utf-8")
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env or _env_with_pythonpath(cwd),
            stdout=stdout,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            close_fds=True,
            creationflags=creationflags,
        )
    except OSError as exc:
        stdout.close()
        return {"ok": False, "method": "breakaway_popen", "error": str(exc)}
    # Do not keep handles that would couple lifetimes.
    stdout.close()
    return {
        "ok": True,
        "method": "breakaway_popen",
        "pid": proc.pid,
        "creationflags": creationflags,
        "log": str(log_path),
        "launched_at": now_iso(),
    }


def launch_schtasks(cmd: list[str], *, cwd: Path, log_path: Path, task_name: str) -> dict:
    """Fallback: register and immediately run a one-shot scheduled task."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    # Build a cmd.exe line that cds and runs python with redirection.
    exe = cmd[0]
    args = " ".join(f'"{a}"' if " " in a else a for a in cmd[1:])
    tr = (
        f'cmd.exe /c "cd /d "{cwd}" && "{exe}" {args} >> "{log_path}" 2>&1"'
    )
    # Delete stale task if present.
    subprocess.run(["schtasks", "/Delete", "/TN", task_name, "/F"], capture_output=True)
    create = subprocess.run(
        [
            "schtasks", "/Create", "/TN", task_name, "/SC", "ONCE",
            "/ST", "00:00", "/RL", "LIMITED", "/F", "/TR", tr,
        ],
        capture_output=True, text=True,
    )
    if create.returncode != 0:
        return {
            "ok": False,
            "method": "schtasks",
            "error": create.stderr or create.stdout,
            "returncode": create.returncode,
        }
    run = subprocess.run(
        ["schtasks", "/Run", "/TN", task_name],
        capture_output=True, text=True,
    )
    if run.returncode != 0:
        return {
            "ok": False,
            "method": "schtasks",
            "error": run.stderr or run.stdout,
            "returncode": run.returncode,
        }
    # Best-effort PID discovery via wmic/powershell is delayed; caller polls heartbeat.
    return {
        "ok": True,
        "method": "schtasks",
        "task_name": task_name,
        "log": str(log_path),
        "launched_at": now_iso(),
        "pid": None,
        "create_stdout": create.stdout[-500:],
        "run_stdout": run.stdout[-500:],
    }


def process_alive(pid: int | None) -> bool:
    if not pid:
        return False
    import ctypes
    from ctypes import wintypes

    if type(pid) is not int or not 0 < pid <= 0xffffffff:
        raise ValueError("Invalid supervisor PID")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        error = ctypes.get_last_error()
        if error == 87:  # no process with this ID
            return False
        raise ctypes.WinError(error)
    try:
        result = kernel.WaitForSingleObject(handle, 0)
        if result == 0:
            return False
        if result == 258:  # WAIT_TIMEOUT
            return True
        raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)


def claim_owner(path: Path):
    from cardx.transitions import read_json, write_json, writer_lock

    path.parent.mkdir(parents=True, exist_ok=True)
    with writer_lock(path.parent):
        if path.exists():
            pid = read_json(path)["pid"]
            if not pid or process_alive(pid):
                raise SystemExit(f"Cannot replace supervisor owner pid={pid}")
        write_json(path, {"pid": os.getpid(), "started_at": now_iso(),
                          "host": os.environ.get("COMPUTERNAME")})


def launch_detached(
    cmd: list[str],
    *,
    cwd: Path,
    log_path: Path,
    receipt_path: Path,
    task_name: str | None = None,
    prefer: str = "breakaway",
) -> dict:
    """Try breakaway Popen first; optionally fall back to schtasks."""
    methods = ["breakaway", "schtasks"] if prefer == "breakaway" else ["schtasks", "breakaway"]
    last = None
    for method in methods:
        if method == "breakaway":
            last = launch_breakaway(cmd, cwd=cwd, log_path=log_path)
        else:
            last = launch_schtasks(
                cmd, cwd=cwd, log_path=log_path,
                task_name=task_name or "CARDX_DetachedWorker",
            )
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(last, indent=2) + "\n", encoding="utf-8")
        if last.get("ok"):
            return last
    return last or {"ok": False, "error": "no launch method succeeded"}


def dummy_worker(heartbeat_path: Path, *, seconds: int = 90, interval: float = 2.0) -> None:
    """Non-RL heartbeat worker used only for launcher preflight."""
    heartbeat_path.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    n = 0
    while time.time() - start < seconds:
        n += 1
        payload = {
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "n": n,
            "elapsed_s": time.time() - start,
            "updated_at": now_iso(),
            "status": "running",
        }
        tmp = heartbeat_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        tmp.replace(heartbeat_path)
        time.sleep(interval)
    payload = {
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "n": n,
        "elapsed_s": time.time() - start,
        "updated_at": now_iso(),
        "status": "complete",
    }
    heartbeat_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def integrated(argv):
    import argparse
    from cardx.integrated.campaign_ledger import summarize_worker_journal
    from cardx.integrated.external_llm_interface import load_json_strict
    from cardx.integrated.live_driver import verify_campaign_grant
    from cardx.transitions import write_json, writer_lock

    parser = argparse.ArgumentParser(description="Detached CARD-X integrated campaign controller")
    parser.add_argument("action", choices=("start", "resume", "status", "stop"))
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args(argv)
    run_root = args.run_root.resolve()
    receipt = run_root / "launcher.json"
    if args.action == "status":
        payload = {}
        for name in ("launcher.json", "HEARTBEAT.json", "COMPLETE.json"):
            item = run_root / name
            if item.is_file():
                payload[name] = load_json_strict(item)
        if args.authorization is not None:
            auth = load_json_strict(args.authorization)
            if Path(auth["run_root"]).resolve() != run_root:
                parser.error("authorization is bound to another run root")
            payload["accounting"] = summarize_worker_journal(run_root, auth)
        print(json.dumps(payload, indent=2))
        return 0
    if args.action == "stop":
        if not receipt.is_file() and not (run_root / "HEARTBEAT.json").is_file():
            parser.error("run root has no controller evidence")
        write_json(run_root / "STOP", {"requested_at": now_iso()})
        return 0
    if args.evidence is None:
        parser.error("start and resume require --evidence")
    if args.fixture and (args.action != "start" or args.authorization is not None):
        parser.error("a fresh fixture start does not accept a live authorization")
    if not args.fixture:
        if args.authorization is None:
            parser.error("live execution requires --authorization")
        verify_campaign_grant(load_json_strict(args.authorization), run_root)

    root = Path(__file__).resolve().parents[1]
    cmd = [
        sys.executable, "-B", "-m", "cardx.integrated.live_smoke",
        "--run-root", str(run_root), "--evidence", str(args.evidence.resolve()),
    ]
    if args.fixture:
        cmd.append("--offline-gates-only")
    else:
        cmd.extend(["--execute", "--authorization", str(args.authorization.resolve())])
        if args.action == "resume":
            cmd.append("--resume")
    run_root.mkdir(parents=True, exist_ok=True)
    owner = run_root / ".launcher"
    owner.mkdir(exist_ok=True)
    with writer_lock(owner):
        if args.action == "start" and receipt.exists():
            parser.error("run root already has a launch receipt")
        if args.action == "resume" and receipt.exists():
            previous = load_json_strict(receipt)
            if previous.get("pid") and process_alive(previous["pid"]):
                parser.error("previous launch PID is still active")
        # A failed or ambiguous launch is recorded. Do not retry via Task Scheduler.
        write_json(receipt, {"state": "launch_requested", "action": args.action, "at": now_iso()})
        result = launch_breakaway(cmd, cwd=root, log_path=run_root / "controller.log")
        write_json(receipt, result)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        raise SystemExit("usage: detached_launch.py dummy <heartbeat.json> [seconds]")
    if argv[0] == "dummy":
        path = Path(argv[1])
        seconds = int(argv[2]) if len(argv) > 2 else 90
        dummy_worker(path, seconds=seconds)
        return 0
    if argv[0] == "integrated":
        return integrated(argv[1:])
    raise SystemExit(f"unknown role {argv[0]}")


if __name__ == "__main__":
    raise SystemExit(main())
