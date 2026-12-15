"""Reclaim IV disk safely and repair recovery_index in one pass."""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from cardx.auth_seal import open_sealed_budget_journal, verify_authorization_digest

RUN = Path("runs/h2/independent_validation/h2-independent-validation-v1")
EV = Path("handover/phase_h2_independent_validation")
KEEP = {50000, 100000, 150000, 200000, 250000, 300000}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def reclaim() -> dict:
    freed = 0
    removed_dirs = []
    stripped = []
    for cid in ("IV_A", "IV_B", "IV_C", "IV_D"):
        cand = RUN / "candidates" / cid
        cur = int(read_json(cand / "checkpoint_link.json")["cursor"]["step"])
        for d in list((cand / "checkpoints").glob("step_*")):
            step = int(d.name.split("_")[1])
            if step not in KEEP:
                for f in d.rglob("*"):
                    if f.is_file():
                        freed += f.stat().st_size
                shutil.rmtree(d)
                removed_dirs.append(f"{cid}:{d.name}")
                continue
            if step < cur:
                for name in ("replay.pkl.gz", "shared_experience.pkl", "shared_experience.pkl.sha256"):
                    f = d / name
                    if f.is_file():
                        freed += f.stat().st_size
                        f.unlink()
                        stripped.append(f"{cid}:{step}:{name}")
    return {"freed_bytes": freed, "removed_dirs": removed_dirs, "stripped": stripped}


def repair_index(cid: str) -> dict:
    cand = RUN / "candidates" / cid
    idx = cand / "recovery_index"
    intact = {}
    for d in (cand / "checkpoints").glob("step_*"):
        if (d / "model.zip").is_file() and (d / "state.pkl").is_file() and (d / "checkpoint.json").is_file():
            intact[int(d.name.split("_")[1])] = d
    removed = []
    if not idx.is_dir():
        return {"candidate": cid, "intact": sorted(intact), "removed": []}
    for path in list(idx.glob("*.json")):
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
            if entry.get("state") != "full":
                write_json(path, {**entry, "state": "full"})
            continue
        path.unlink()
        removed.append(step)
    # if trailing invariant broken, keep only intact
    paths = sorted(idx.glob("*.json"))
    trailing_ok = True
    for p in paths[-2:]:
        e = read_json(p)
        d = cand / e["directory"]
        if not (
            e.get("state") == "full"
            and (d / "model.zip").is_file()
            and (d / "checkpoint.json").is_file()
        ):
            trailing_ok = False
    if not trailing_ok:
        for path in list(idx.glob("*.json")):
            e = read_json(path)
            if int(e["step"]) not in intact:
                path.unlink()
                removed.append(int(e["step"]))
    return {
        "candidate": cid,
        "intact": sorted(intact),
        "kept": sorted(int(p.stem) for p in idx.glob("*.json")),
        "removed": sorted(set(removed)),
        "link_step": int(read_json(cand / "checkpoint_link.json")["cursor"]["step"]),
    }


def settle_unknown() -> dict:
    auth = read_json(RUN / "EXECUTION_AUTHORIZATION.json")
    verify_authorization_digest(auth)
    journal = open_sealed_budget_journal(RUN / "budget", auth, create=False)
    settled = []
    for key in list(journal.snapshot().get("unknown_reserved") or {}):
        journal.reconcile_interrupted(key)
        settled.append(key)
    snap = journal.snapshot()
    return {
        "settled": settled,
        "unknown_reserved": snap.get("unknown_reserved"),
        "remaining": snap["remaining"],
        "committed": snap["committed"],
    }


def main() -> None:
    before = shutil.disk_usage("D:/").free
    rec = reclaim()
    repairs = [repair_index(cid) for cid in ("IV_A", "IV_B", "IV_C", "IV_D")]
    settle = settle_unknown()
    after = shutil.disk_usage("D:/").free
    out = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "before_free_gib": before / (1 << 30),
        "after_free_gib": after / (1 << 30),
        "disk_ok": after >= 50 * (1 << 30),
        "reclaim": rec,
        "repairs": repairs,
        "budget": settle,
        "progress": read_json(RUN / "VALIDATION_PROGRESS.json").get("completed"),
    }
    (EV / "DISK_RECLAIM_FINAL_SEGMENTS.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("before_free_gib", "after_free_gib", "disk_ok", "budget")}, indent=2))
    print("intact", {r["candidate"]: r["intact"] for r in repairs})


if __name__ == "__main__":
    main()
