"""Detached H1 Block 2 supervisor: Treatment → Control → package."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time
import zipfile
from datetime import timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from cardx.files import file_sha256  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402
from detached_launch import now_iso, process_alive  # noqa: E402

OUT = ROOT / "handover" / "phase_h1_execution_v2"
B1 = ROOT / "handover" / "phase_h1_execution_v1"
CLOSURE = ROOT / "handover" / "phase_h1_review_closure"
CONTROL_AUTH = OUT / "AUTHORIZATION_CONTROL.json"
TREATMENT_AUTH = OUT / "AUTHORIZATION_TREATMENT.json"
RUNNER = ROOT / "scripts" / "run_h1_matched_arm.py"
CONTROL = ROOT / "runs" / "h1" / "matched-v2" / "attempt-control"
TREATMENT = ROOT / "runs" / "h1" / "matched-v2" / "attempt-treatment"
OWNER = ROOT / "runs" / "h1" / ".h1_v2_supervisor.lock"
HEARTBEAT = OUT / "HEARTBEAT.json"
POLL_S = 30
TEH = timezone(timedelta(hours=3, minutes=30))


def beat(**extra):
    payload = {"pid": os.getpid(), "ppid": os.getppid(), "updated_at": now_iso(), **extra}
    tmp = HEARTBEAT.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(HEARTBEAT)
    write_json(OUT / "SUPERVISOR_STATUS.json", payload)


def acquire_owner():
    OWNER.parent.mkdir(parents=True, exist_ok=True)
    if OWNER.is_file():
        prev = read_json(OWNER)
        if process_alive(prev.get("pid")):
            raise SystemExit(f"Another H1 v2 supervisor owns the block: pid={prev.get('pid')}")
    write_json(OWNER, {"pid": os.getpid(), "started_at": now_iso()})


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
    if label == "treatment" or resume:
        wait_ram(auth)
    log = OUT / f"{label}_run.log"
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
           "CARDX_H1_EVIDENCE": str(OUT)}
    stream = log.open("a" if resume else "w", encoding="utf-8")
    cmd = [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(auth)]
    if resume:
        cmd.append("--resume")
        stream.write(f"\n--- resume {now_iso()} ---\n")
        stream.flush()
    beat(phase=f"launch_{label}", resume=resume)
    try:
        proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=stream,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    except Exception:
        stream.close()
        raise
    write_json(OUT / f"{label.upper()}_LAUNCH.json", {
        "pid": proc.pid, "started_at": now_iso(), "log": str(log.relative_to(ROOT)).replace("\\", "/"),
    })
    try:
        while True:
            beat(phase=f"wait_{label}", worker_pid=proc.pid, worker_alive=process_alive(proc.pid))
            if (root / "result.json").is_file():
                try:
                    proc.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    pass
                return read_json(root / "result.json")
            rc = proc.poll()
            if rc is not None:
                time.sleep(5)
                if (root / "result.json").is_file():
                    return read_json(root / "result.json")
                raise RuntimeError(f"{label} exited rc={rc}\n{log.read_text(encoding='utf-8', errors='replace')[-8000:]}")
            idx = root / "recovery_index"
            latest = sorted(idx.glob("*.json"))[-1].name if idx.is_dir() and any(idx.glob("*.json")) else None
            beat(phase=f"wait_{label}", worker_pid=proc.pid, latest_recovery=latest)
            time.sleep(POLL_S)
    finally:
        stream.close()


def profile_csv(arm_root: Path, arm: str, path: Path):
    src = arm_root / "checkpoint_cost_profile.jsonl"
    rows = []
    if src.is_file():
        for line in src.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                row["arm"] = arm
                rows.append(row)
    if not rows:
        path.write_text("arm,committed_train,note\n", encoding="utf-8")
        return
    keys = sorted({k for r in rows for k in r})
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def learning_csv(control, treatment, path: Path):
    rows = []
    for arm, result in (("control", control), ("treatment", treatment)):
        for r in result.get("curves") or []:
            rows.append({"arm": arm, **r})
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["arm"])
        w.writeheader()
        w.writerows(rows)


def cost_to_quality(control, treatment, path: Path):
    rows = []
    for arm, result, root in (("control", control, CONTROL), ("treatment", treatment, TREATMENT)):
        qt = result.get("quality_target") or {}
        phys = read_json(root / "physical_accounting.json") if (root / "physical_accounting.json").is_file() else {}
        # Prefer measured after_eval snapshots at first/confirmed/final.
        prof = []
        pfile = root / "checkpoint_cost_profile.jsonl"
        if pfile.is_file():
            for line in pfile.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    prof.append(json.loads(line))
        def find(step, phase="after_eval"):
            hits = [r for r in prof if r.get("committed_train") == step and r.get("phase") == phase]
            return hits[-1] if hits else None
        for event, step in (
            ("first_observed", qt.get("first_observed_checkpoint")),
            ("confirmed_consecutive", qt.get("earliest_confirmed_consecutive_checkpoint")),
            ("final_300k", 300000),
        ):
            snap = find(step) if step else None
            rows.append({
                "arm": arm,
                "event": event,
                "checkpoint_step": step,
                "physical_attempted_train": None if not snap else snap.get("physical_attempted_train"),
                "committed_train": step,
                "active_wall_seconds": None if not snap else snap.get("active_wall_seconds"),
                "active_cpu_seconds": None if not snap else snap.get("active_cpu_seconds"),
                "wall_status": "NOT_AVAILABLE" if not snap else "measured_checkpoint_cost_profiler",
                "cpu_status": "NOT_AVAILABLE" if not snap else "measured_checkpoint_cost_profiler",
                "quality_status": qt.get("status"),
                "physical_accounting_wasted_train": phys.get("wasted_train"),
            })
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def two_block_comparison(control, treatment):
    b1_c = read_json(B1 / "CONTROL_COMPLETE.json") if (B1 / "CONTROL_COMPLETE.json").is_file() else {}
    b1_t = read_json(B1 / "TREATMENT_COMPLETE.json") if (B1 / "TREATMENT_COMPLETE.json").is_file() else {}
    text = f"""# H1 two-block comparison

Generated: {now_iso()}

## Timing quality distinction
- Block 1 checkpoint wall times are **reconstructed** (see closure package).
- Block 2 checkpoint wall/CPU times are **measured** via checkpoint_cost_profile.jsonl.
Do not pool these as equivalent-quality measurements without qualification.

## Target attainment
| Block | Arm | First observed | Confirmed consecutive | At 300k |
| --- | --- | --- | --- | --- |
| 1 | Control | {(b1_c.get('quality') or {}).get('first_observed_checkpoint')} | {(b1_c.get('quality') or {}).get('earliest_confirmed_consecutive_checkpoint')} | {(b1_c.get('quality') or {}).get('criteria_satisfied_at_300k')} |
| 1 | Treatment | {(b1_t.get('quality') or {}).get('first_observed_checkpoint')} | {(b1_t.get('quality') or {}).get('earliest_confirmed_consecutive_checkpoint')} | {(b1_t.get('quality') or {}).get('criteria_satisfied_at_300k')} |
| 2 | Control | {(control.get('quality_target') or {}).get('first_observed_checkpoint')} | {(control.get('quality_target') or {}).get('earliest_confirmed_consecutive_checkpoint')} | {(control.get('quality_target') or {}).get('criteria_satisfied_at_300k')} |
| 2 | Treatment | {(treatment.get('quality_target') or {}).get('first_observed_checkpoint')} | {(treatment.get('quality_target') or {}).get('earliest_confirmed_consecutive_checkpoint')} | {(treatment.get('quality_target') or {}).get('criteria_satisfied_at_300k')} |

## Limitations
- Two recipient blocks with a fixed donor remain exploratory.
- Do not claim donor-level generalization.
- Block 1 Treatment known minimum physical train 300617 with unauthorized excess 617 preserved.
"""
    (OUT / "H1_TWO_BLOCK_COMPARISON.md").write_text(text, encoding="utf-8")


def package(control, treatment):
    learning_csv(control, treatment, OUT / "H1_BLOCK2_LEARNING_CURVES.csv")
    profile_csv(CONTROL, "control", OUT / "H1_BLOCK2_CHECKPOINT_COST_PROFILE_CONTROL.csv")
    profile_csv(TREATMENT, "treatment", OUT / "H1_BLOCK2_CHECKPOINT_COST_PROFILE_TREATMENT.csv")
    # Combined profile
    rows = []
    for arm, root in (("control", CONTROL), ("treatment", TREATMENT)):
        src = root / "checkpoint_cost_profile.jsonl"
        if src.is_file():
            for line in src.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    row["arm"] = arm
                    rows.append(row)
    with (OUT / "H1_BLOCK2_CHECKPOINT_COST_PROFILE.csv").open("w", encoding="utf-8", newline="") as fh:
        if rows:
            w = csv.DictWriter(fh, fieldnames=sorted({k for r in rows for k in r}))
            w.writeheader()
            w.writerows(rows)
        else:
            fh.write("arm,note\n,,none\n")
    cost_to_quality(control, treatment, OUT / "H1_BLOCK2_COST_TO_QUALITY.csv")
    with (OUT / "H1_BLOCK2_EPISODE_RESULTS.csv").open("w", encoding="utf-8", newline="") as fh:
        w = None
        for arm, result in (("control", control), ("treatment", treatment)):
            for row in result.get("episodes") or []:
                payload = {"arm": arm, **row}
                if w is None:
                    w = csv.DictWriter(fh, fieldnames=list(payload.keys()))
                    w.writeheader()
                w.writerow(payload)
    phys = {
        "generated_at": now_iso(),
        "control": read_json(CONTROL / "physical_accounting.json") if (CONTROL / "physical_accounting.json").is_file() else {},
        "treatment": read_json(TREATMENT / "physical_accounting.json") if (TREATMENT / "physical_accounting.json").is_file() else {},
        "block1_known_minimum_treatment_physical_train": 300617,
        "block1_unauthorized_excess_preserved": 617,
    }
    write_json(OUT / "H1_BLOCK2_PHYSICAL_ACCOUNTING.json", phys)
    two_block_comparison(control, treatment)
    (OUT / "H1_DONOR_INCLUSIVE_COST_ANALYSIS.md").write_text(
        f"""# Donor-inclusive cost analysis (Block 2)

Generated: {now_iso()}

Donor digest frozen: 9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f

## Incremental reuse (donor exists)
- Treatment resources: {json.dumps(treatment.get('resources'))}
- Control resources: {json.dumps(control.get('resources'))}
- Donor receipt: see runs/h1/matched-v2/attempt-treatment/donor_bank_receipt.json

## Notes
- Shared ratio 0.5 is not a 50% compute saving.
- Include discarded/failed segment costs from physical_accounting and checkpoint profiles.
- Block 1 reconstructed timings are not pooled as measured equivalents.
""",
        encoding="utf-8",
    )
    decisions = {
        "control_quality": control.get("quality_target"),
        "treatment_quality": treatment.get("quality_target"),
        "overall": "SEE_REPORT",
        "h1_scientific": "NOT_VERIFIED_TWO_BLOCK_EXPLORATORY",
        "computational_savings": "NOT_VERIFIED",
    }
    write_json(OUT / "H1_BLOCK2_VERIFICATION.json", {
        "generated_at": now_iso(),
        "block": "h1-matched-block-v2",
        "execution_order": ["treatment", "control"],
        "decisions": decisions,
        "dual_ceiling": True,
    })
    (OUT / "H1_BLOCK2_REPORT_FA.md").write_text(
        f"""# گزارش علمی H1 Block 2

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{now_iso()}</code>  
**مرز توقف:** <code dir="ltr">WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY</code>  
**بلوک:** <code dir="ltr">h1-matched-block-v2</code>  
**ترتیب اجرا:** Treatment سپس Control

## هدف کیفیت
حداقل ۹ از ۲۰ پاک و حداکثر ۳ از ۲۰ ناایمن.

## نتایج
- Treatment: <code dir="ltr">{json.dumps(treatment.get('quality_target'), ensure_ascii=False)}</code>
- Control: <code dir="ltr">{json.dumps(control.get('quality_target'), ensure_ascii=False)}</code>

## حسابداری
سقف علمی ۳۰۰k + اجازه waste حداکثر ۲k (سقف فیزیکی ۳۰۲k). هزینهٔ مرزها اندازه‌گیری شده است (نه بازسازی mtime).

## محدودیت‌ها
- دو بلوک با donor ثابت همچنان اکتشافی است.
- تعمیم در سطح donor ادعا نمی‌شود.
- مازاد غیرمجاز Block 1 (۶۱۷) حفظ و مجوز پس‌نگر ندارد.

</div>
""",
        encoding="utf-8",
    )
    (OUT / "NEXT_RESEARCH_DECISION.md").write_text(
        "# Next research decision\n\n"
        "Status: UNAPPROVED\n\n"
        "Stop at WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY. "
        "Do not start Block 3, Reward C, transfer, or Phase 4 from this file.\n",
        encoding="utf-8",
    )
    # Checkpoint index
    idx = {"generated_at": now_iso(), "arms": {}}
    for arm, root in (("control", CONTROL), ("treatment", TREATMENT)):
        entries = []
        d = root / "recovery_index"
        if d.is_dir():
            for p in sorted(d.glob("*.json")):
                entries.append({"file": p.name, "sha256": file_sha256(p)})
        idx["arms"][arm] = entries
    write_json(OUT / "CHECKPOINT_INDEX.json", idx)

    deliverables = [
        OUT / "H1_BLOCK2_REPORT_FA.md",
        OUT / "H1_BLOCK2_PROTOCOL_FREEZE.json",
        OUT / "H1_BLOCK2_VERIFICATION.json",
        OUT / "H1_BLOCK2_EPISODE_RESULTS.csv",
        OUT / "H1_BLOCK2_LEARNING_CURVES.csv",
        OUT / "H1_BLOCK2_CHECKPOINT_COST_PROFILE.csv",
        OUT / "H1_BLOCK2_COST_TO_QUALITY.csv",
        OUT / "H1_BLOCK2_PHYSICAL_ACCOUNTING.json",
        OUT / "H1_TWO_BLOCK_COMPARISON.md",
        OUT / "H1_DONOR_INCLUSIVE_COST_ANALYSIS.md",
        OUT / "AUTHORIZATION_RECEIPTS.json",
        OUT / "AUTHORIZATION_CONTROL.json",
        OUT / "AUTHORIZATION_TREATMENT.json",
        OUT / "CHECKPOINT_INDEX.json",
        OUT / "NEXT_RESEARCH_DECISION.md",
        OUT / "HISTORICAL_PAUSE_PHYSICAL_UNCERTAINTY.json",
        OUT / "ACCOUNTING_PRODUCTION_PATH_VERIFICATION.json",
    ]
    for extra in (
        ROOT / "src/cardx/accounting_integrity.py",
        ROOT / "tests/test_h1_block2_production_accounting.py",
        ROOT / "tests/test_accounting_integrity.py",
    ):
        if extra.is_file():
            dest = OUT / "source" / extra.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(extra.read_bytes())
            deliverables.append(dest)
    for arm_root, name in ((CONTROL, "control"), (TREATMENT, "treatment")):
        for rel in ("result.json", "run.json", "physical_accounting.json", "donor_bank_receipt.json",
                    "checkpoint_cost_profile.jsonl", "init_fingerprint.json", "init_equality.json"):
            p = arm_root / rel
            if p.is_file():
                dest = OUT / "runs" / name / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(p.read_bytes())
                deliverables.append(dest)
        ev = arm_root / "evaluation"
        if ev.is_dir():
            for p in sorted(ev.glob("*.json")):
                dest = OUT / "runs" / name / "evaluation" / p.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(p.read_bytes())
                deliverables.append(dest)

    manifest = {"generated_at": now_iso(), "files": []}
    seen = set()
    for path in deliverables:
        if path.is_file():
            rel = str(path.relative_to(OUT)).replace("\\", "/")
            if rel in seen:
                continue
            seen.add(rel)
            manifest["files"].append({"path": rel, "sha256": file_sha256(path)})
    write_json(OUT / "SHA256_MANIFEST.json", manifest)
    zpath = OUT / "CARDX_H1_Block2_Scientific_Review.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in manifest["files"]:
            zf.write(OUT / item["path"], arcname=item["path"])
        zf.write(OUT / "SHA256_MANIFEST.json", arcname="SHA256_MANIFEST.json")
    return zpath, decisions


def finalize(control, treatment):
    zpath, decisions = package(control, treatment)
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    state["updated_at"] = now_iso()
    state["phase_status"] = "WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY"
    state["next_action"] = "WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY"
    state["report"] = "handover/phase_h1_execution_v2/H1_BLOCK2_REPORT_FA.md"
    state["review_zip"] = str(zpath.relative_to(ROOT)).replace("\\", "/")
    if "active_h1_execution" in state:
        state["active_h1_execution"]["status"] = "completed"
        state["active_h1_execution"]["completed_at"] = now_iso()
        state["active_h1_execution"]["decisions"] = decisions
    acc = state.setdefault("acceptance", {})
    acc["scientific_h1_block2"] = "COMPLETED_AWAITING_REVIEW"
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY</code>\n\n"
        "Block 2 کامل شد. Block 3 / Reward C / transfer / Phase 4 را شروع نکنید.\n\n"
        "- گزارش: <code dir=\"ltr\">handover/phase_h1_execution_v2/H1_BLOCK2_REPORT_FA.md</code>\n"
        "</div>\n",
        encoding="utf-8",
    )
    write_json(OUT / "BLOCK_COMPLETE.json", {"completed_at": now_iso(), "decisions": decisions, "zip": str(zpath)})
    beat(phase="complete")
    return decisions, zpath


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    acquire_owner()
    beat(phase="start")
    try:
        # Treatment first.
        if (TREATMENT / "result.json").is_file():
            treatment = read_json(TREATMENT / "result.json")
        else:
            resume = TREATMENT.is_dir() and (TREATMENT / "checkpoint_link.json").is_file()
            treatment = run_arm(TREATMENT_AUTH, "treatment", TREATMENT, resume=resume)
        write_json(OUT / "TREATMENT_COMPLETE.json", {"completed_at": now_iso(), "quality": treatment.get("quality_target")})
        state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
        if "active_h1_execution" in state:
            state["active_h1_execution"]["current_arm"] = "control"
            state["updated_at"] = now_iso()
            write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)

        if (CONTROL / "result.json").is_file():
            control = read_json(CONTROL / "result.json")
        else:
            resume = CONTROL.is_dir() and (CONTROL / "checkpoint_link.json").is_file()
            control = run_arm(CONTROL_AUTH, "control", CONTROL, resume=resume)
        write_json(OUT / "CONTROL_COMPLETE.json", {"completed_at": now_iso(), "quality": control.get("quality_target")})
        decisions, zpath = finalize(control, treatment)
        print(json.dumps({"ok": True, "decisions": decisions, "zip": str(zpath)}, indent=2))
        return 0
    except Exception as exc:
        beat(phase="failed", error=f"{type(exc).__name__}: {exc}")
        write_json(OUT / "SUPERVISOR_FAILURE.json", {"error": f"{type(exc).__name__}: {exc}", "at": now_iso()})
        raise
    finally:
        if OWNER.is_file():
            try:
                if read_json(OWNER).get("pid") == os.getpid():
                    OWNER.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
