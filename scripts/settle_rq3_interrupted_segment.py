"""Settle the RQ-3 segment left unknown after a user-requested hard stop.

Charges only durable physical spend already present on disk. Does not reset
authorization seals or invent a second fresh attempt.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cardx.resources import BudgetJournal
from cardx.scout import LIMITS
from cardx.transitions import load_manifest

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/rq3/scout/attempt-reward-b-unpaired"
ATTEMPT_ID = "attempt-reward-b-unpaired-0001"
TEH = timezone(timedelta(hours=3, minutes=30))


def main() -> None:
    link = json.loads((RUN / "checkpoint_link.json").read_text(encoding="utf-8"))
    step = int(link["cursor"]["step"])
    if step != 150000:
        raise SystemExit(f"Unexpected cursor step for this settlement recipe: {step}")
    if (RUN / "checkpoint_pending.json").exists():
        raise SystemExit("Refuse settle while checkpoint_pending.json exists")
    if (RUN / "result.json").exists():
        raise SystemExit("Run already complete")

    manifest, _ = load_manifest(RUN / "transitions")
    last = max(int(s["last"]) for s in manifest["shards"] if s["active"])
    if last != step:
        raise SystemExit(f"Transition archive head {last} != checkpoint cursor {step}")

    development = 0
    eval_receipts = []
    for path in sorted((RUN / "evaluation").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        rows = doc.get("episodes") or doc
        steps = sum(int(row.get("steps") or 0) for row in rows)
        development += steps
        eval_receipts.append({"file": path.name, "episodes": len(rows), "steps": steps})
    expected_evals = {"000000050000.json", "000000100000.json", "000000150000.json"}
    present = {row["file"] for row in eval_receipts}
    if present != expected_evals:
        raise SystemExit(f"Unexpected evaluation set: {sorted(present)}")

    journal = BudgetJournal(RUN / "budget", LIMITS, create=False)
    snap = journal.snapshot()
    if ATTEMPT_ID not in snap["unknown_reserved"]:
        raise SystemExit("Interrupted segment is not unknown_reserved; nothing to settle")
    if snap["settlements"]:
        raise SystemExit("Unexpected prior settlements present")

    # Conservative wall for the interrupted first segment (start ~20:38, stop ~21:28).
    wall_seconds = 3000.0
    settle = {
        "kind": "settle",
        "attempt_id": ATTEMPT_ID,
        "status": "InterruptedByUserStop",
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
        "updates_started": max(0, step - 100),
        "updates_completed": max(0, step - 100),
        "checkpoint_seconds": 0.0,
        "wall_seconds": wall_seconds,
        "cpu_seconds": wall_seconds,
        "peak_working_set_bytes": None,
        "scratch_bytes_at_end": None,
        "publication_retries": 0,
        "publication_retry_seconds_subset_of_wall": 0.0,
        "failure": "user requested stop; durable spend settled for exact resume",
        "reconciliation": {
            "at": datetime.now(TEH).isoformat(),
            "cursor_step": step,
            "transition_head": last,
            "evaluation_receipts": eval_receipts,
            "note": (
                "Hard kill left reserve unsettled. Settlement charges only durable "
                "archive/eval spend so remaining budget can finish 300k under --resume."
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

    receipt = {
        "status": "INTERRUPTED_SEGMENT_SETTLED",
        "settled_at": datetime.now(TEH).isoformat(),
        "attempt_id": ATTEMPT_ID,
        "used": settle["used"],
        "committed": settle["committed"],
        "remaining": after["remaining"],
        "wall_seconds_recorded": wall_seconds,
    }
    out = ROOT / "handover/phase_rq3_execution/INTERRUPTED_SEGMENT_SETTLEMENT.json"
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
