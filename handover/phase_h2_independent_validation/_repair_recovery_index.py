"""Repair IV recovery_index after disk reclaim deleted non-barrier checkpoint dirs."""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from cardx.auth_seal import open_sealed_budget_journal, verify_authorization_digest

RUN = Path("runs/h2/independent_validation/h2-independent-validation-v1")
EV = Path("handover/phase_h2_independent_validation")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def intact_checkpoints(cand: Path) -> dict[int, Path]:
    out = {}
    for d in (cand / "checkpoints").glob("step_*"):
        if (d / "model.zip").is_file() and (d / "state.pkl").is_file() and (d / "checkpoint.json").is_file():
            step = int(d.name.split("_")[1])
            out[step] = d
    return out


def repair_candidate(cid: str) -> dict:
    cand = RUN / "candidates" / cid
    idx_dir = cand / "recovery_index"
    intact = intact_checkpoints(cand)
    kept = []
    removed = []
    marked_pruned = []
    if not idx_dir.is_dir():
        return {"candidate": cid, "intact": sorted(intact), "kept": [], "removed": [], "marked_pruned": []}

    # Keep pruned historical stubs only if their step is strictly below the oldest intact
    # and never among the trailing two required by prune_recovery.
    oldest_intact = min(intact) if intact else None
    for path in sorted(idx_dir.glob("*.json")):
        entry = read_json(path)
        step = int(entry["step"])
        directory = cand / entry["directory"]
        has_full = (
            directory.is_dir()
            and (directory / "model.zip").is_file()
            and (directory / "state.pkl").is_file()
            and (directory / "checkpoint.json").is_file()
        )
        if has_full and step in intact:
            # ensure state full
            if entry.get("state") != "full":
                entry = {**entry, "state": "full"}
                write_json(path, entry)
            kept.append(step)
            continue
        # Not an intact full checkpoint: keep only as pruned stub if safely before intact set
        if oldest_intact is not None and step < oldest_intact and entry.get("state") == "pruned":
            kept.append(step)
            continue
        if oldest_intact is not None and step < oldest_intact:
            write_json(path, {**entry, "state": "pruned"})
            marked_pruned.append(step)
            kept.append(step)
            continue
        # Remove index rows that would break prune_recovery last-2 invariant
        path.unlink()
        removed.append(step)

    # Ensure trailing index entries are exactly the intact checkpoints (sorted)
    # If pruned stubs remain before them, last-2 must still be intact — verify.
    paths = sorted(idx_dir.glob("*.json"))
    trailing = paths[-2:] if paths else []
    trailing_ok = True
    for p in trailing:
        e = read_json(p)
        d = cand / e["directory"]
        if not (
            e.get("state") == "full"
            and d.is_dir()
            and (d / "model.zip").is_file()
            and (d / "checkpoint.json").is_file()
        ):
            trailing_ok = False
    if not trailing_ok:
        # Aggressive: drop all non-intact index files
        for path in list(idx_dir.glob("*.json")):
            entry = read_json(path)
            step = int(entry["step"])
            if step not in intact:
                path.unlink()
                if step not in removed:
                    removed.append(step)

    return {
        "candidate": cid,
        "intact": sorted(intact),
        "kept_after": sorted(int(p.stem) for p in idx_dir.glob("*.json")),
        "removed": sorted(removed),
        "marked_pruned": sorted(marked_pruned),
        "link_step": int(read_json(cand / "checkpoint_link.json")["cursor"]["step"]),
    }


def settle_unknown() -> dict:
    auth = json.loads((RUN / "EXECUTION_AUTHORIZATION.json").read_text(encoding="utf-8"))
    verify_authorization_digest(auth)
    journal = open_sealed_budget_journal(RUN / "budget", auth, create=False)
    snap = journal.snapshot()
    settled = []
    for key in list(snap.get("unknown_reserved") or {}):
        journal.reconcile_interrupted(key)
        settled.append(key)
    snap2 = journal.snapshot()
    return {
        "settled": settled,
        "unknown_reserved": snap2.get("unknown_reserved"),
        "remaining": snap2["remaining"],
        "committed": snap2["committed"],
    }


def main() -> None:
    reports = [repair_candidate(cid) for cid in ("IV_A", "IV_B", "IV_C", "IV_D")]
    settle = settle_unknown()
    prog = json.loads((RUN / "VALIDATION_PROGRESS.json").read_text(encoding="utf-8"))
    out = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "reason": "REPAIR_RECOVERY_INDEX_AFTER_DISK_RECLAIM",
        "candidates": reports,
        "budget": settle,
        "progress_completed": prog.get("completed"),
        "failed_train_attempts": prog.get("failed_train_attempts"),
        "free_disk_gib": shutil.disk_usage("D:/").free / (1 << 30),
    }
    (EV / "RECOVERY_INDEX_REPAIR.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
