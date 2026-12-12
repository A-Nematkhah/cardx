"""Settle H1 Block 2 Control segment left unknown after supervisor/worker death.

Charges only durable physical spend already present on disk at the verified
240k checkpoint_link. Does not reset authorization seals or start a fresh attempt.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cardx.resources import BudgetJournal
from cardx.transitions import load_manifest

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/h1/matched-v2/attempt-control"
OUT = ROOT / "handover/phase_h1_execution_v2"
ATTEMPT_ID = "attempt-control-0001"
LIMITS = {"train_probe": 302000, "development": 24000, "reconstruction": 2000}
EXPECTED_STEP = 240000
TEH = timezone(timedelta(hours=3, minutes=30))


def main() -> None:
    link = json.loads((RUN / "checkpoint_link.json").read_text(encoding="utf-8"))
    step = int(link["cursor"]["step"])
    if step != EXPECTED_STEP:
        raise SystemExit(f"Unexpected cursor step for this settlement recipe: {step}")
    if (RUN / "checkpoint_pending.json").exists():
        raise SystemExit("Refuse settle while checkpoint_pending.json exists")
    if (RUN / "result.json").exists():
        raise SystemExit("Run already complete")

    manifest, _ = load_manifest(RUN / "transitions")
    last = max(int(s["last"]) for s in manifest["shards"] if s["active"])
    if last != step:
        raise SystemExit(f"Transition archive head {last} != checkpoint cursor {step}")

    recovery = json.loads((RUN / "recovery_index" / f"{step:012}.json").read_text(encoding="utf-8"))
    if int(recovery.get("step") or -1) != step or recovery.get("state") != "full":
        raise SystemExit(f"Recovery index not full at {step}: {recovery}")

    development = 0
    eval_receipts = []
    for path in sorted((RUN / "evaluation").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        rows = doc.get("episodes") or doc
        steps = sum(int(row.get("steps") or 0) for row in rows)
        development += steps
        eval_receipts.append({"file": path.name, "episodes": len(rows), "steps": steps})
    expected_evals = {
        "000000050000.json",
        "000000100000.json",
        "000000150000.json",
        "000000200000.json",
    }
    present = {row["file"] for row in eval_receipts}
    if present != expected_evals:
        raise SystemExit(f"Unexpected evaluation set: {sorted(present)}")

    journal = BudgetJournal(RUN / "budget", LIMITS, create=False)
    snap = journal.snapshot()
    if ATTEMPT_ID not in snap["unknown_reserved"]:
        raise SystemExit("Interrupted segment is not unknown_reserved; nothing to settle")
    if snap["settlements"]:
        raise SystemExit("Unexpected prior settlements present")

    launch = json.loads((OUT / "CONTROL_LAUNCH.json").read_text(encoding="utf-8"))
    hb = json.loads((OUT / "HEARTBEAT.json").read_text(encoding="utf-8"))
    t0 = datetime.fromisoformat(launch["started_at"])
    t1 = datetime.fromisoformat(hb["updated_at"])
    wall_seconds = max(0.0, (t1 - t0).total_seconds())
    updates = int(recovery.get("updates") or max(0, step - 100))

    settle = {
        "kind": "settle",
        "attempt_id": ATTEMPT_ID,
        "status": "InterruptedBySupervisorDeath",
        "used": {
            "train_probe": step,
            "development": development,
            "reconstruction": 0,
        },
        "committed": {
            "train_probe": step,
            "development": development,
            "reconstruction": 0,
        },
        "reset_calls": 0,
        "updates_started": updates,
        "updates_completed": updates,
        "checkpoint_seconds": 0.0,
        "wall_seconds": wall_seconds,
        "cpu_seconds": wall_seconds,
        "peak_working_set_bytes": None,
        "scratch_bytes_at_end": None,
        "publication_retries": 0,
        "publication_retry_seconds_subset_of_wall": 0.0,
        "failure": "supervisor/worker died; durable spend settled for exact resume from 240k",
        "reconciliation": {
            "at": datetime.now(TEH).isoformat(),
            "cursor_step": step,
            "transition_head": last,
            "checkpoint_sha256": link.get("checkpoint_sha256"),
            "evaluation_receipts": eval_receipts,
            "note": (
                "Worker PID dead and supervisor heartbeat stale. Settlement charges only "
                "durable archive/eval spend so remaining dual-ceiling budget can finish "
                "300k scientific under --resume on the SAME attempt-control."
            ),
        },
    }
    with (RUN / "budget" / "attempts.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(settle, allow_nan=False, sort_keys=True) + "\n")
        stream.flush()

    after = journal.snapshot()
    if after["unknown_reserved"]:
        raise SystemExit(f"Settlement failed to clear unknown_reserved: {after['unknown_reserved']}")
    if after["attempted"]["train_probe"] != step or after["attempted"]["development"] != development:
        raise SystemExit(f"Unexpected attempted after settle: {after['attempted']}")
    if after["remaining"]["train_probe"] != LIMITS["train_probe"] - step:
        raise SystemExit(f"Unexpected remaining train_probe: {after['remaining']}")
    need = 300000 - step
    if after["remaining"]["train_probe"] < need:
        raise SystemExit("Remaining train cannot finish scientific horizon")

    receipt = {
        "status": "INTERRUPTED_SEGMENT_SETTLED",
        "settled_at": datetime.now(TEH).isoformat(),
        "attempt_id": ATTEMPT_ID,
        "used": settle["used"],
        "committed": settle["committed"],
        "remaining": after["remaining"],
        "wall_seconds_recorded": wall_seconds,
        "resume_from_step": step,
        "resume_command": (
            "python -B -u scripts/run_h1_matched_arm.py "
            "--authorization handover/phase_h1_execution_v2/AUTHORIZATION_CONTROL.json --resume"
        ),
        "preferred_production_path": "scripts/supervise_h1_block2_detached.py (skips Treatment; resumes Control)",
    }
    out = OUT / "CONTROL_INTERRUPTED_SEGMENT_SETTLEMENT.json"
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
