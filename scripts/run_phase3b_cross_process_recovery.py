"""Orchestrate real cross-process SharedReplayBuffer checkpoint recovery."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

EVIDENCE = ROOT / "handover" / "phase_03b" / "evidence" / "cross_process"
BUDGET = ROOT / "handover" / "phase_03b" / "evidence" / "budget"
WORKER = ROOT / "scripts" / "_phase3b_cross_process_worker.py"
LIMITS = {"train_probe": 2048, "development": 0, "reconstruction": 1000}
PY = sys.executable


def main():
    from cardx.resources import BudgetJournal
    from cardx.transitions import write_json

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    journal = BudgetJournal(BUDGET, LIMITS)
    remaining = journal.snapshot()["remaining"]
    write_json(EVIDENCE / "remaining_before.json", remaining)
    if remaining["train_probe"] < 112 or remaining["reconstruction"] < 32:
        write_json(EVIDENCE / "BUDGET_INSUFFICIENT.json", {"remaining": remaining})
        print(json.dumps({"status": "budget_insufficient", "remaining": remaining}))
        raise SystemExit(4)

    for role in ("publish", "continue", "continuous"):
        proc = subprocess.run([PY, "-B", str(WORKER), role, str(EVIDENCE)], cwd=str(ROOT), capture_output=True, text=True)
        (EVIDENCE / f"{role}_stdout.txt").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
        if proc.returncode != 0:
            print(proc.stderr[-3000:])
            raise SystemExit(f"{role} failed rc={proc.returncode}")

    cont = json.loads((EVIDENCE / "continue_meta.json").read_text(encoding="utf-8"))
    ctrl = json.loads((EVIDENCE / "continuous_meta.json").read_text(encoding="utf-8"))
    equal = cont["final"] == ctrl["final"]
    snap = journal.snapshot()
    result = {
        "status": "PASS" if equal and cont.get("post_resume_shared") else "FAIL",
        "cross_process": True,
        "final_equal_to_continuous_worker": equal,
        "post_resume_shared": cont.get("post_resume_shared"),
        "budget_attempted": snap["attempted"],
        "budget_remaining": snap["remaining"],
        "description": "publish/continue/continuous each executed in separate OS processes",
    }
    write_json(EVIDENCE / "CROSS_PROCESS_RESULT.json", result)
    # Canonical verification receipt for phase_03c1 / 03b handover
    write_json(ROOT / "handover" / "phase_03b" / "CROSS_PROCESS_RECOVERY_VERIFICATION.json", result)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "PASS" else 5)


if __name__ == "__main__":
    main()
