"""Independent H1 matched_v1 supervisor: Control → Treatment → package.

Designed to run under a Job-breakaway / schtasks launch so it survives Cursor exit.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from cardx.files import file_sha256  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402
from detached_launch import now_iso, process_alive  # noqa: E402

OUT = ROOT / "handover" / "phase_h1_execution_v1"
CONTROL_AUTH = OUT / "AUTHORIZATION_CONTROL.json"
TREATMENT_AUTH = OUT / "AUTHORIZATION_TREATMENT.json"
RUNNER = ROOT / "scripts" / "run_h1_matched_arm.py"
CONTROL = ROOT / "runs" / "h1" / "matched-v1" / "attempt-control"
TREATMENT = ROOT / "runs" / "h1" / "matched-v1" / "attempt-treatment"
OWNER = ROOT / "runs" / "h1" / ".h1_v1_supervisor.lock"
HEARTBEAT = OUT / "HEARTBEAT.json"
STATUS = OUT / "SUPERVISOR_STATUS.json"
POLL_S = 30
TEH = timezone(timedelta(hours=3, minutes=30))


def beat(**extra):
    payload = {
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "updated_at": now_iso(),
        **extra,
    }
    tmp = HEARTBEAT.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(HEARTBEAT)
    write_json(STATUS, payload)


def acquire_owner():
    OWNER.parent.mkdir(parents=True, exist_ok=True)
    if OWNER.is_file():
        prev = read_json(OWNER)
        prev_pid = prev.get("pid")
        if process_alive(prev_pid):
            raise SystemExit(f"Another H1 v1 supervisor owns the block: pid={prev_pid}")
    write_json(OWNER, {"pid": os.getpid(), "started_at": now_iso(), "host": os.environ.get("COMPUTERNAME")})


def wait_for_ram_headroom(*, min_bytes: int, headroom_bytes: int, stable_s: float = 45.0) -> int:
    """Wait until available RAM stays above the sealed floor + headroom.

    Does not change authorized limits; only delays launch so donor restore does
    not immediately trip the existing ScoutGuard floor.
    """
    from cardx.resources import memory_bytes

    target = min_bytes + headroom_bytes
    stable_since = None
    while True:
        avail, _, _ = memory_bytes()
        beat(
            phase="wait_ram",
            available_ram_bytes=avail,
            target_ram_bytes=target,
            sealed_min_ram_bytes=min_bytes,
        )
        if avail is not None and avail >= target:
            if stable_since is None:
                stable_since = time.time()
            elif time.time() - stable_since >= stable_s:
                return int(avail)
        else:
            stable_since = None
        time.sleep(10)


def run_arm(auth: Path, label: str, *, resume: bool = False) -> dict:
    log = OUT / f"{label}_run.log"
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "CARDX_H1_EVIDENCE": str(OUT),
    }
    if resume and label == "treatment":
        approval = read_json(auth)
        min_ram = int((approval.get("resources") or {}).get("min_available_ram_bytes") or (2 * (1 << 30)))
        # Donor bank + Shared restore needs headroom above the sealed 2 GiB floor.
        avail = wait_for_ram_headroom(min_bytes=min_ram, headroom_bytes=2 * (1 << 30), stable_s=45.0)
        beat(phase="ram_ready", available_ram_bytes=avail)
    beat(phase=f"launch_{label}", auth=str(auth), resume=resume)
    # Keep the log handle open for the worker lifetime (Windows closes inherited
    # writes if the parent drops its only handle too early).
    log.parent.mkdir(parents=True, exist_ok=True)
    # Append on resume so prior pause logs remain durable evidence.
    stream = log.open("a" if resume else "w", encoding="utf-8")
    cmd = [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(auth)]
    if resume:
        cmd.append("--resume")
        stream.write(f"\n--- resume {now_iso()} ---\n")
        stream.flush()
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT),
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
    except Exception:
        stream.close()
        raise
    write_json(OUT / f"{label.upper()}_LAUNCH.json", {
        "pid": proc.pid, "started_at": now_iso(), "log": str(log.relative_to(ROOT)).replace("\\", "/"),
    })
    root = CONTROL if label == "control" else TREATMENT
    try:
        while True:
            beat(phase=f"wait_{label}", worker_pid=proc.pid, worker_alive=process_alive(proc.pid))
            if (root / "result.json").is_file():
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
                return read_json(root / "result.json")
            rc = proc.poll()
            if rc is not None:
                time.sleep(5)
                if (root / "result.json").is_file():
                    return read_json(root / "result.json")
                tail = log.read_text(encoding="utf-8", errors="replace")[-6000:] if log.is_file() else ""
                raise RuntimeError(f"{label} exited rc={rc} without result.json\n{tail}")
            idx = root / "recovery_index"
            latest = None
            if idx.is_dir():
                files = sorted(idx.glob("*.json"))
                if files:
                    latest = files[-1].name
            beat(phase=f"wait_{label}", worker_pid=proc.pid, latest_recovery=latest)
            time.sleep(POLL_S)
    finally:
        stream.close()


def curves_csv(result: dict, path: Path):
    rows = result.get("curves") or []
    if not rows:
        path.write_text("checkpoint_step\n", encoding="utf-8")
        return
    keys = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def scientific_decisions(control: dict, treatment: dict) -> dict:
    c_qt = control.get("quality_target") or {}
    t_qt = treatment.get("quality_target") or {}
    c_first = c_qt.get("first_observed_checkpoint")
    t_first = t_qt.get("first_observed_checkpoint")
    if c_first and t_first:
        sample_eff = (
            "GO_EXPLORATORY" if t_first < c_first
            else ("NO_GO" if t_first > c_first else "NEUTRAL_SAME_BOUNDARY")
        )
    elif t_first and not c_first:
        sample_eff = "GO_EXPLORATORY"
    elif c_first and not t_first:
        sample_eff = "NO_GO"
    else:
        sample_eff = "TARGET_NOT_REACHED_BOTH"
    c_curves = {r["checkpoint_step"]: r for r in control.get("curves") or []}
    t_curves = {r["checkpoint_step"]: r for r in treatment.get("curves") or []}
    c300 = c_curves.get(300000) or {}
    t300 = t_curves.get(300000) or {}

    def preserve(a, b, higher_better=True):
        if a is None or b is None:
            return "INCOMPLETE"
        if higher_better:
            return "PRESERVED_OR_BETTER" if b >= a else "DEGRADED"
        return "PRESERVED_OR_BETTER" if b <= a else "DEGRADED"

    nav = preserve(c300.get("clean_successes"), t300.get("clean_successes"), True)
    safety = preserve(c300.get("unsafe_episodes"), t300.get("unsafe_episodes"), False)
    c_cost = c_qt.get("earliest_confirmed_consecutive_checkpoint") or c_first
    t_cost = t_qt.get("earliest_confirmed_consecutive_checkpoint") or t_first
    if c_cost and t_cost:
        if t_cost < c_cost:
            comp = "GO_EXPLORATORY_FEWER_FRESH_STEPS"
        elif t_cost > c_cost:
            comp = "NO_GO_MORE_FRESH_STEPS"
        else:
            comp = "SAME_BOUNDARY_COMPARE_FULL_COST"
    else:
        comp = "INCONCLUSIVE"
    overall = "EXPLORATORY_NEGATIVE_OR_INCONCLUSIVE"
    if sample_eff.startswith("GO") and nav.startswith("PRESERVED") and safety.startswith("PRESERVED"):
        overall = "GO_EXPLORATORY_PROMISING"
    elif sample_eff == "NO_GO" or nav == "DEGRADED" or safety == "DEGRADED":
        overall = "NO_GO_EXPLORATORY"
    return {
        "sample_efficiency_improvement": sample_eff,
        "computational_efficiency_improvement": comp,
        "navigation_quality_preservation": nav,
        "safety_preservation": safety,
        "overall_exploratory_h1_evidence": overall,
        "control_first_target": c_first,
        "treatment_first_target": t_first,
        "control_wall_seconds": (control.get("resources") or {}).get("wall_seconds"),
        "treatment_wall_seconds": (treatment.get("resources") or {}).get("wall_seconds"),
        "h1_scientific": "NOT_VERIFIED_SINGLE_BLOCK",
        "computational_savings": "NOT_VERIFIED",
    }


def write_figures(control, treatment):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:
        write_json(OUT / "FIGURES_SKIPPED.json", {"error": str(exc)})
        return
    fig_dir = OUT / "figures"
    fig_dir.mkdir(exist_ok=True)

    def series(result, key):
        xs = [r["checkpoint_step"] for r in result.get("curves") or []]
        ys = [r.get(key) for r in result.get("curves") or []]
        return xs, ys

    for name, key, ylabel in (
        ("clean_vs_interactions.png", "clean_successes", "Clean successes / 20"),
        ("unsafe_vs_interactions.png", "unsafe_episodes", "Unsafe episodes / 20"),
    ):
        plt.figure(figsize=(7, 4))
        for arm, result, style in (("Control", control, "-o"), ("Treatment", treatment, "-s")):
            x, y = series(result, key)
            plt.plot(x, y, style, label=arm)
        plt.xlabel("Fresh interactions")
        plt.ylabel(ylabel)
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(fig_dir / name, dpi=120)
        plt.close()

    plt.figure(figsize=(7, 4))
    for arm, result, color in (("Control", control, "C0"), ("Treatment", treatment, "C1")):
        x, y = series(result, "clean_successes")
        plt.plot(x, y, "-o", color=color, label=arm)
        first = (result.get("quality_target") or {}).get("first_observed_checkpoint")
        if first is not None:
            plt.axvline(first, color=color, linestyle="--", alpha=0.5)
    plt.axhline(9, color="gray", linestyle=":")
    plt.xlabel("Fresh interactions")
    plt.ylabel("Clean successes")
    plt.legend()
    plt.tight_layout()
    plt.savefig(fig_dir / "cost_to_quality.png", dpi=120)
    plt.close()

    # Wall scatter at 300k
    plt.figure(figsize=(6, 4))
    walls = [
        float((control.get("resources") or {}).get("wall_seconds") or 0) / 60,
        float((treatment.get("resources") or {}).get("wall_seconds") or 0) / 60,
    ]
    cleans = [
        (series(control, "clean_successes")[1] or [None])[-1],
        (series(treatment, "clean_successes")[1] or [None])[-1],
    ]
    plt.scatter(walls, cleans)
    for a, x, y in zip(("Control", "Treatment"), walls, cleans):
        plt.annotate(a, (x, y))
    plt.xlabel("Cumulative wall minutes")
    plt.ylabel("Clean at final boundary")
    plt.tight_layout()
    plt.savefig(fig_dir / "clean_vs_wall.png", dpi=120)
    plt.close()


def package(control: dict, treatment: dict, decisions: dict):
    curves_csv(control, OUT / "CONTROL_LEARNING_CURVES.csv")
    curves_csv(treatment, OUT / "TREATMENT_LEARNING_CURVES.csv")
    with (OUT / "EPISODE_RESULTS.csv").open("w", encoding="utf-8", newline="") as fh:
        w = None
        for arm, result in (("control", control), ("treatment", treatment)):
            for row in result.get("episodes") or []:
                payload = {"arm": arm, **row}
                if w is None:
                    w = csv.DictWriter(fh, fieldnames=list(payload.keys()))
                    w.writeheader()
                w.writerow(payload)
    shared = TREATMENT / "shared_sampling_diagnostics.json"
    if shared.is_file():
        rows = read_json(shared)
        with (OUT / "SHARED_SAMPLING_DIAGNOSTICS.csv").open("w", encoding="utf-8", newline="") as fh:
            if rows:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
    else:
        (OUT / "SHARED_SAMPLING_DIAGNOSTICS.csv").write_text("note\nnone\n", encoding="utf-8")

    ctq = []
    for arm, result in (("control", control), ("treatment", treatment)):
        qt = result.get("quality_target") or {}
        res = result.get("resources") or {}
        ctq.append({
            "arm": arm,
            "first_observed_checkpoint": qt.get("first_observed_checkpoint"),
            "confirmed_consecutive_checkpoint": qt.get("earliest_confirmed_consecutive_checkpoint"),
            "status": qt.get("status"),
            "train_probe_attempted": (res.get("attempted") or {}).get("train_probe"),
            "development_attempted": (res.get("attempted") or {}).get("development"),
            "reconstruction_attempted": (res.get("attempted") or {}).get("reconstruction"),
            "wall_seconds": res.get("wall_seconds"),
        })
    with (OUT / "COST_TO_QUALITY.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ctq[0].keys()))
        w.writeheader()
        w.writerows(ctq)

    c = {r["checkpoint_step"]: r for r in control.get("curves") or []}
    t = {r["checkpoint_step"]: r for r in treatment.get("curves") or []}
    fb = []
    for step in sorted(set(c) | set(t)):
        fb.append({
            "checkpoint_step": step,
            "control_clean": (c.get(step) or {}).get("clean_successes"),
            "control_unsafe": (c.get(step) or {}).get("unsafe_episodes"),
            "treatment_clean": (t.get(step) or {}).get("clean_successes"),
            "treatment_unsafe": (t.get(step) or {}).get("unsafe_episodes"),
        })
    with (OUT / "FIXED_BUDGET_COMPARISON.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(fb[0].keys()) if fb else ["checkpoint_step"])
        w.writeheader()
        w.writerows(fb)

    with (OUT / "RESOURCE_PROFILE.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["arm", "train_probe", "development", "reconstruction", "wall_seconds"])
        w.writeheader()
        for arm, result in (("control", control), ("treatment", treatment)):
            res = result.get("resources") or {}
            att = res.get("attempted") or {}
            w.writerow({
                "arm": arm,
                "train_probe": att.get("train_probe"),
                "development": att.get("development"),
                "reconstruction": att.get("reconstruction"),
                "wall_seconds": res.get("wall_seconds"),
            })

    donor = read_json(TREATMENT / "donor_bank_receipt.json") if (TREATMENT / "donor_bank_receipt.json").is_file() else {}
    (OUT / "END_TO_END_COST_ANALYSIS.md").write_text(
        f"""# End-to-end cost analysis (H1 v1)

Generated: {now_iso()}

## Incremental reuse (donor already exists)
- Control resources: {json.dumps(control.get('resources'))}
- Treatment resources: {json.dumps(treatment.get('resources'))}
- Donor prep this block: {json.dumps(donor)}

## Sequential discovery
- Independent ≈ cost(A historical) + Control(B)
- Reuse ≈ cost(A historical) + donor_prep + Treatment(B)
- Prior failed Control upper-bound charge 14200 is separate historical overhead (not double-counted as scientific success spend).
- RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED preserved.
""",
        encoding="utf-8",
    )
    write_json(OUT / "H1_VERIFICATION.json", {
        "generated_at": now_iso(),
        "control_quality": control.get("quality_target"),
        "treatment_quality": treatment.get("quality_target"),
        "init_equality": read_json(TREATMENT / "init_equality.json") if (TREATMENT / "init_equality.json").is_file() else None,
        "decisions": decisions,
        "launcher_preflight": "handover/phase_h1_execution_v1/launcher_preflight/DETACHED_LAUNCH_VERIFICATION.json",
    })
    write_json(OUT / "CHECKPOINT_INDEX.json", {
        "control": sorted(p.name for p in (CONTROL / "recovery_index").glob("*.json")) if (CONTROL / "recovery_index").is_dir() else [],
        "treatment": sorted(p.name for p in (TREATMENT / "recovery_index").glob("*.json")) if (TREATMENT / "recovery_index").is_dir() else [],
    })
    write_figures(control, treatment)

    d = decisions
    (OUT / "H1_REPORT_FA.md").write_text(
        f"""# گزارش علمی H1 v1 — Shared Experience در برابر SAC مستقل

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{now_iso()}</code>  
**مرز توقف:** <code dir="ltr">WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY</code>  
**بلوک:** <code dir="ltr">h1-matched-block-v1</code>

بلوک شکست‌خورده قبلی در <code dir="ltr">handover/phase_h1_execution/</code> حفظ شده است.

## هدف کیفیت منجمد
حداقل ۹ از ۲۰ موفقیت پاک و حداکثر ۳ از ۲۰ ناایمن.

## نتایج هدف
- Control: <code dir="ltr">{json.dumps(control.get('quality_target'), ensure_ascii=False)}</code>
- Treatment: <code dir="ltr">{json.dumps(treatment.get('quality_target'), ensure_ascii=False)}</code>

## تصمیم‌ها
- کارایی نمونه: **{d['sample_efficiency_improvement']}**
- کارایی محاسباتی: **{d['computational_efficiency_improvement']}**
- حفظ کیفیت ناوبری: **{d['navigation_quality_preservation']}**
- حفظ ایمنی: **{d['safety_preservation']}**
- شواهد اکتشافی کلی H1: **{d['overall_exploratory_h1_evidence']}**

## محدودیت‌ها
- یک بلوک جفت‌شده اکتشافی است؛ تعمیم آماری ادعا نمی‌شود.
- H1 علمی و صرفه‌جویی محاسباتی برای ادعای قطعی NOT_VERIFIED می‌مانند مگر در چارچوب همین شواهد اکتشافی.
- <code dir="ltr">RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED</code> حفظ شده است.

</div>
""",
        encoding="utf-8",
    )
    (OUT / "H1_SCIENTIFIC_DECISION.md").write_text(
        f"# H1 Scientific Decision (v1)\n\n```json\n{json.dumps(decisions, indent=2)}\n```\n",
        encoding="utf-8",
    )
    (OUT / "NEXT_EXPERIMENT_PROPOSAL.md").write_text(
        "# Next experiment proposal\n\n"
        "Status: UNAPPROVED\n\n"
        "Do not execute automatically. Candidates: outer-block replication; "
        "not Reward C / transfer / Phase 4 from this file.\n",
        encoding="utf-8",
    )

    deliverables = [
        OUT / "H1_REPORT_FA.md", OUT / "H1_PROTOCOL_FREEZE.json", OUT / "H1_VERIFICATION.json",
        OUT / "CONTROL_LEARNING_CURVES.csv", OUT / "TREATMENT_LEARNING_CURVES.csv",
        OUT / "EPISODE_RESULTS.csv", OUT / "SHARED_SAMPLING_DIAGNOSTICS.csv",
        OUT / "COST_TO_QUALITY.csv", OUT / "FIXED_BUDGET_COMPARISON.csv", OUT / "RESOURCE_PROFILE.csv",
        OUT / "END_TO_END_COST_ANALYSIS.md", OUT / "AUTHORIZATION_RECEIPTS.json",
        OUT / "CHECKPOINT_INDEX.json", OUT / "H1_SCIENTIFIC_DECISION.md", OUT / "NEXT_EXPERIMENT_PROPOSAL.md",
        OUT / "AUTHORIZATION_CONTROL.json", OUT / "AUTHORIZATION_TREATMENT.json",
        OUT / "launcher_preflight" / "DETACHED_LAUNCH_VERIFICATION.json",
    ]
    manifest = {"generated_at": now_iso(), "files": [], "excluded_large_artifacts": []}
    for path in deliverables:
        if path.is_file():
            manifest["files"].append({
                "path": str(path.relative_to(OUT)).replace("\\", "/"),
                "sha256": file_sha256(path),
            })
    for arm_root in (CONTROL, TREATMENT):
        man = arm_root / "transitions" / "manifest.json"
        if man.is_file():
            manifest["excluded_large_artifacts"].append({
                "path": str(man.relative_to(ROOT)).replace("\\", "/"),
                "sha256": file_sha256(man),
                "note": "full transition archive retained on disk; omitted from review zip",
            })
    write_json(OUT / "SHA256_MANIFEST.json", manifest)
    zpath = OUT / "CARDX_H1_Scientific_Review.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in deliverables + [OUT / "SHA256_MANIFEST.json"]:
            if path.is_file():
                zf.write(path, arcname=str(path.relative_to(OUT)).replace("\\", "/"))
        for fig in (OUT / "figures").glob("*.png") if (OUT / "figures").is_dir() else []:
            zf.write(fig, arcname=str(fig.relative_to(OUT)).replace("\\", "/"))
        for arm_root in (CONTROL, TREATMENT):
            for rel in ("result.json", "run.json", "init_fingerprint.json", "init_equality.json",
                        "donor_bank_receipt.json", "shared_sampling_diagnostics.json"):
                p = arm_root / rel
                if p.is_file():
                    zf.write(p, arcname=f"runs/{arm_root.name}/{rel}")
            for ev in sorted((arm_root / "evaluation").glob("*.json")) if (arm_root / "evaluation").is_dir() else []:
                zf.write(ev, arcname=f"runs/{arm_root.name}/evaluation/{ev.name}")
    return zpath


def finalize(control, treatment):
    decisions = scientific_decisions(control, treatment)
    zpath = package(control, treatment, decisions)
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    state["updated_at"] = now_iso()
    state["phase_status"] = "WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY"
    state["next_action"] = "WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY"
    state["report"] = "handover/phase_h1_execution_v1/H1_REPORT_FA.md"
    state["review_zip"] = str(zpath.relative_to(ROOT)).replace("\\", "/")
    if "active_h1_execution" in state:
        state["active_h1_execution"]["status"] = "completed"
        state["active_h1_execution"]["decisions"] = decisions
        state["active_h1_execution"]["completed_at"] = now_iso()
    acc = state.setdefault("acceptance", {})
    acc["scientific_h1"] = decisions["overall_exploratory_h1_evidence"]
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY</code>\n\n"
        "بلوک علمی H1 v1 کامل شد. Reward C / انتقال / Phase 4 / تکرار خودکار را شروع نکنید.\n\n"
        "- گزارش: <code dir=\"ltr\">handover/phase_h1_execution_v1/H1_REPORT_FA.md</code>\n"
        "</div>\n",
        encoding="utf-8",
    )
    write_json(OUT / "BLOCK_COMPLETE.json", {"completed_at": now_iso(), "decisions": decisions, "zip": str(zpath)})
    beat(phase="complete", decisions=decisions["overall_exploratory_h1_evidence"])
    return decisions, zpath


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    acquire_owner()
    beat(phase="start", status="running")
    try:
        if (CONTROL / "result.json").is_file():
            control = read_json(CONTROL / "result.json")
        else:
            control = run_arm(CONTROL_AUTH, "control")
        write_json(OUT / "CONTROL_COMPLETE.json", {
            "completed_at": now_iso(), "quality": control.get("quality_target"),
        })
        state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
        if "active_h1_execution" in state:
            state["active_h1_execution"]["current_arm"] = "treatment"
            state["updated_at"] = now_iso()
            write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)

        if (TREATMENT / "result.json").is_file():
            treatment = read_json(TREATMENT / "result.json")
        else:
            resume_treatment = (
                TREATMENT.is_dir()
                and (TREATMENT / "checkpoint_link.json").is_file()
                and not (TREATMENT / "checkpoint_pending.json").is_file()
            )
            treatment = run_arm(TREATMENT_AUTH, "treatment", resume=resume_treatment)
        write_json(OUT / "TREATMENT_COMPLETE.json", {
            "completed_at": now_iso(), "quality": treatment.get("quality_target"),
        })
        decisions, zpath = finalize(control, treatment)
        print(json.dumps({"ok": True, "decisions": decisions, "zip": str(zpath)}, indent=2))
        return 0
    except Exception as exc:
        beat(phase="failed", error=f"{type(exc).__name__}: {exc}")
        write_json(OUT / "SUPERVISOR_FAILURE.json", {
            "error": f"{type(exc).__name__}: {exc}",
            "at": now_iso(),
        })
        raise
    finally:
        if OWNER.is_file():
            try:
                cur = read_json(OWNER)
                if cur.get("pid") == os.getpid():
                    OWNER.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
