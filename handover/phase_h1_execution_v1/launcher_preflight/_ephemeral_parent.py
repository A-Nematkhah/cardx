
import json, sys
from pathlib import Path
ROOT = Path(r"D:\Thesis\Implementation\cardx")
sys.path.insert(0, str(ROOT / "scripts"))
from detached_launch import launch_detached, now_iso
hb = Path(r"D:\Thesis\Implementation\cardx\handover\phase_h1_execution_v1\launcher_preflight\HEARTBEAT.json")
receipt = Path(r"D:\Thesis\Implementation\cardx\handover\phase_h1_execution_v1\launcher_preflight\launch_receipt.json")
log = Path(r"D:\Thesis\Implementation\cardx\handover\phase_h1_execution_v1\launcher_preflight\dummy_worker.log")
cmd = [sys.executable, "-B", "-u", str(ROOT / "scripts" / "detached_launch.py"), "dummy", str(hb), "75"]
info = launch_detached(
    cmd, cwd=ROOT, log_path=log, receipt_path=receipt,
    task_name="CARDX_H1_PreflightDummy", prefer="breakaway",
)
info["ephemeral_parent_pid"] = __import__("os").getpid()
info["ephemeral_parent_exit_at"] = now_iso()
receipt.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"parent_done": True, "child": info}, indent=2))
sys.exit(0 if info.get("ok") else 2)
