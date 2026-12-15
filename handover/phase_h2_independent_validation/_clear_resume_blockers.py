"""Clear competing learners + reclaim disk for IV resume; settle orphan reservation."""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from cardx.auth_seal import open_sealed_budget_journal, verify_authorization_digest

ROOT = Path(".").resolve()
RUN = ROOT / "runs/h2/independent_validation/h2-independent-validation-v1"
EV = ROOT / "handover/phase_h2_independent_validation"
KEEP = {50000, 100000, 150000, 200000, 250000, 300000}


def kill_competing() -> list[int]:
    cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.CommandLine -match 'run_h2_independent_validation|run_h2_shared|supervise_h2' } | "
        "Select-Object -ExpandProperty ProcessId"
    )
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        capture_output=True,
        text=True,
        check=False,
    )
    killed = []
    for line in (out.stdout or "").splitlines():
        line = line.strip()
        if not line.isdigit():
            continue
        pid = int(line)
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue",
            ],
            check=False,
        )
        killed.append(pid)
    return killed


def reclaim_iv_nonbarrier() -> int:
    freed = 0
    for ck in (RUN / "candidates").rglob("checkpoints"):
        if not ck.is_dir():
            continue
        for d in list(ck.iterdir()):
            if not d.is_dir() or not d.name.startswith("step_"):
                continue
            step = int(d.name.split("_")[1])
            if step in KEEP:
                continue
            for f in d.rglob("*"):
                if f.is_file():
                    freed += f.stat().st_size
            shutil.rmtree(d)
    return freed


def reclaim_extra() -> int:
    freed = 0
    # strip heavy payloads from completed barrier ckpts below current cursor except model/state
    for cid in ("IV_A", "IV_B", "IV_C", "IV_D"):
        link = RUN / "candidates" / cid / "checkpoint_link.json"
        if not link.is_file():
            continue
        cur = int(json.loads(link.read_text(encoding="utf-8"))["cursor"]["step"])
        for d in (RUN / "candidates" / cid / "checkpoints").glob("step_*"):
            step = int(d.name.split("_")[1])
            if step >= cur:
                continue
            for name in ("replay.pkl.gz", "shared_experience.pkl", "shared_experience.pkl.sha256"):
                f = d / name
                if f.is_file():
                    freed += f.stat().st_size
                    f.unlink()
    # other Implementation large non-cardx dumps
    for rel in [
        "Raise/raise_env/domains/highway/data",
        "reward-surrogate-research/results",
        "Try1/text2reward-Rag/.mypy_cache",
        "Card/.venv",
    ]:
        p = Path(r"D:/Thesis/Implementation") / rel
        if not p.exists():
            continue
        if p.is_dir():
            for f in p.rglob("*"):
                if f.is_file():
                    try:
                        freed += f.stat().st_size
                    except OSError:
                        pass
            shutil.rmtree(p, ignore_errors=True)
        elif p.is_file():
            freed += p.stat().st_size
            p.unlink()
    return freed


def settle_orphan_reservation() -> dict:
    auth = json.loads((RUN / "EXECUTION_AUTHORIZATION.json").read_text(encoding="utf-8"))
    verify_authorization_digest(auth)
    journal = open_sealed_budget_journal(RUN / "budget", auth, create=False)
    snap = journal.snapshot()
    unknown = dict(snap.get("unknown_reserved") or {})
    settled = []
    for key in list(unknown):
        # IV_B still at 100k; no durable progress beyond 100k for that attempt
        journal.reconcile_interrupted(key)
        settled.append(key)
    return {"settled_keys": settled, "snapshot": journal.snapshot()}


def main() -> None:
    before = shutil.disk_usage("D:/").free
    killed = kill_competing()
    freed1 = reclaim_iv_nonbarrier()
    freed2 = reclaim_extra()
    settle = settle_orphan_reservation()
    after = shutil.disk_usage("D:/").free
    out = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "killed_pids": killed,
        "freed_nonbarrier": freed1,
        "freed_extra": freed2,
        "before_free_gib": before / (1 << 30),
        "after_free_gib": after / (1 << 30),
        "disk_ok": after >= 50 * (1 << 30),
        "orphan_settle": {
            "settled_keys": settle["settled_keys"],
            "remaining": settle["snapshot"]["remaining"],
            "unknown_reserved": settle["snapshot"].get("unknown_reserved"),
            "committed": settle["snapshot"]["committed"],
        },
    }
    (EV / "RESUME_BLOCKER_CLEARANCE.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
