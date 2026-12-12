"""Non-RL preflight: prove detached worker survives parent launcher exit on Windows."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from detached_launch import launch_detached, now_iso, process_alive  # noqa: E402

OUT = ROOT / "handover" / "phase_h1_execution_v1" / "launcher_preflight"
TEH = timezone(timedelta(hours=3, minutes=30))


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def spawn_ephemeral_parent(method_prefer: str) -> dict:
    """Start a short-lived parent whose only job is to launch the dummy and exit."""
    OUT.mkdir(parents=True, exist_ok=True)
    heartbeat = OUT / "HEARTBEAT.json"
    launch_receipt = OUT / "launch_receipt.json"
    parent_log = OUT / "ephemeral_parent.log"
    dummy_log = OUT / "dummy_worker.log"
    if heartbeat.exists():
        heartbeat.unlink()

    parent_script = OUT / "_ephemeral_parent.py"
    parent_script.write_text(
        f"""
import json, sys
from pathlib import Path
ROOT = Path(r"{ROOT}")
sys.path.insert(0, str(ROOT / "scripts"))
from detached_launch import launch_detached, now_iso
hb = Path(r"{heartbeat}")
receipt = Path(r"{launch_receipt}")
log = Path(r"{dummy_log}")
cmd = [sys.executable, "-B", "-u", str(ROOT / "scripts" / "detached_launch.py"), "dummy", str(hb), "75"]
info = launch_detached(
    cmd, cwd=ROOT, log_path=log, receipt_path=receipt,
    task_name="CARDX_H1_PreflightDummy", prefer="{method_prefer}",
)
info["ephemeral_parent_pid"] = __import__("os").getpid()
info["ephemeral_parent_exit_at"] = now_iso()
receipt.write_text(json.dumps(info, indent=2) + "\\n", encoding="utf-8")
print(json.dumps({{"parent_done": True, "child": info}}, indent=2))
sys.exit(0 if info.get("ok") else 2)
""",
        encoding="utf-8",
    )

    # Ephemeral parent itself should be a normal (non-surviving) process we wait on.
    with parent_log.open("w", encoding="utf-8") as stream:
        proc = subprocess.Popen(
            [sys.executable, "-B", "-u", str(parent_script)],
            cwd=str(ROOT),
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
    rc = proc.wait(timeout=60)
    return {
        "ephemeral_parent_pid": proc.pid,
        "ephemeral_parent_rc": rc,
        "launch_receipt": launch_receipt if launch_receipt.is_file() else None,
        "heartbeat": heartbeat,
        "dummy_log": dummy_log,
        "prefer": method_prefer,
    }


def await_heartbeat(path: Path, *, min_beats: int = 3, timeout_s: float = 40.0) -> dict:
    deadline = time.time() + timeout_s
    last = None
    while time.time() < deadline:
        if path.is_file():
            try:
                last = json.loads(path.read_text(encoding="utf-8"))
                if int(last.get("n", 0)) >= min_beats:
                    return {"ok": True, "heartbeat": last}
            except json.JSONDecodeError:
                pass
        time.sleep(1.0)
    return {"ok": False, "heartbeat": last, "error": "heartbeat timeout"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    results = {"started_at": now_iso(), "trials": []}
    passed = False
    chosen = None

    for prefer in ("breakaway", "schtasks"):
        trial = {"prefer": prefer, "started_at": now_iso()}
        spawn = spawn_ephemeral_parent(prefer)
        trial["spawn"] = {
            "ephemeral_parent_pid": spawn["ephemeral_parent_pid"],
            "ephemeral_parent_rc": spawn["ephemeral_parent_rc"],
        }
        receipt = {}
        if spawn["launch_receipt"] and spawn["launch_receipt"].is_file():
            receipt = json.loads(spawn["launch_receipt"].read_text(encoding="utf-8"))
        trial["launch_receipt"] = receipt
        if spawn["ephemeral_parent_rc"] != 0 or not receipt.get("ok"):
            trial["pass"] = False
            trial["reason"] = "ephemeral parent failed to launch child"
            results["trials"].append(trial)
            continue

        # Parent is already dead here (wait returned). Prove child keeps beating.
        parent_dead = not process_alive(spawn["ephemeral_parent_pid"])
        trial["ephemeral_parent_dead_after_wait"] = parent_dead
        hb1 = await_heartbeat(spawn["heartbeat"], min_beats=2, timeout_s=25)
        trial["heartbeat_after_parent_exit"] = hb1
        if not hb1.get("ok"):
            trial["pass"] = False
            trial["reason"] = "no heartbeat after parent exit"
            results["trials"].append(trial)
            continue

        # Wait more and require beat counter to advance while parent remains dead.
        n0 = int(hb1["heartbeat"]["n"])
        time.sleep(8)
        hb2 = json.loads(spawn["heartbeat"].read_text(encoding="utf-8")) if spawn["heartbeat"].is_file() else {}
        n1 = int(hb2.get("n", 0))
        child_pid = hb2.get("pid") or receipt.get("pid")
        trial["heartbeat_continued"] = {"n0": n0, "n1": n1, "child_pid": child_pid}
        trial["child_alive"] = process_alive(child_pid) if child_pid else (n1 > n0)
        trial["pass"] = bool(parent_dead and n1 > n0)
        trial["reason"] = "ok" if trial["pass"] else "heartbeat did not advance after parent death"
        results["trials"].append(trial)
        if trial["pass"]:
            passed = True
            chosen = {
                "method": receipt.get("method"),
                "prefer": prefer,
                "child_pid": child_pid,
                "verified_at": now_iso(),
            }
            # Let dummy finish cleanly; do not kill mid-preflight if still running.
            break

    # Wait for chosen dummy to complete (clean shutdown).
    if chosen and chosen.get("child_pid"):
        deadline = time.time() + 90
        final_hb = None
        while time.time() < deadline:
            if (OUT / "HEARTBEAT.json").is_file():
                final_hb = json.loads((OUT / "HEARTBEAT.json").read_text(encoding="utf-8"))
                if final_hb.get("status") == "complete":
                    break
            if not process_alive(chosen["child_pid"]):
                break
            time.sleep(2)
        results["final_heartbeat"] = final_hb
        results["child_exited_cleanly"] = (final_hb or {}).get("status") == "complete"

    results["pass"] = passed
    results["chosen_launch"] = chosen
    results["finished_at"] = now_iso()
    write_json(OUT / "DETACHED_LAUNCH_VERIFICATION.json", results)
    print(json.dumps({"pass": passed, "chosen": chosen, "receipt": str(OUT / "DETACHED_LAUNCH_VERIFICATION.json")}, indent=2))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
