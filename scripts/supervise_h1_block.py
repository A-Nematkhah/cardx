"""Supervise H1 matched block: wait for Control, launch Treatment, then package deliverables."""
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
sys.path[:0] = [str(ROOT / "src")]

from cardx.files import file_sha256  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

OUT = ROOT / "handover/phase_h1_execution"
CONTROL = ROOT / "runs/h1/matched/attempt-control"
TREATMENT = ROOT / "runs/h1/matched/attempt-treatment"
CONTROL_AUTH = OUT / "AUTHORIZATION_CONTROL.json"
TREATMENT_AUTH = OUT / "AUTHORIZATION_TREATMENT.json"
RUNNER = ROOT / "scripts/run_h1_matched_arm.py"
TZ = timezone(timedelta(hours=3, minutes=30))
POLL_S = 60


def now_iso():
    return datetime.now(TZ).isoformat()


def wait_result(root: Path, launch_pid: int | None, log_path: Path, label: str) -> dict:
    write_json(OUT / f"{label.upper()}_SUPERVISOR.json", {
        "watching": str(root), "pid": launch_pid, "since": now_iso(),
    })
    while True:
        result = root / "result.json"
        if result.is_file():
            return read_json(result)
        alive = False
        if launch_pid:
            try:
                import ctypes
                SYNCHRONIZE = 0x00100000
                handle = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, int(launch_pid))
                if handle:
                    ctypes.windll.kernel32.CloseHandle(handle)
                    alive = True
            except Exception:
                # Fallback: tasklist probe
                try:
                    probe = subprocess.run(
                        ["tasklist", "/FI", f"PID eq {launch_pid}"],
                        capture_output=True, text=True, check=False,
                    )
                    alive = str(launch_pid) in (probe.stdout or "")
                except Exception:
                    alive = False
        if not alive and not result.is_file():
            # Brief grace: process may still be flushing result.json
            time.sleep(5)
            if result.is_file():
                return read_json(result)
            tail = ""
            if log_path.is_file():
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
            raise RuntimeError(f"{label} process ended without result.json\n{tail}")
        time.sleep(POLL_S)


def launch_treatment() -> tuple[int, Path]:
    log = OUT / "treatment_run.log"
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    with log.open("w", encoding="utf-8") as stream:
        proc = subprocess.Popen(
            [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(TREATMENT_AUTH)],
            cwd=str(ROOT), env=env, stdout=stream, stderr=subprocess.STDOUT,
        )
    write_json(OUT / "TREATMENT_LAUNCH.json", {
        "pid": proc.pid, "started_at": now_iso(),
        "log": str(log.relative_to(ROOT)).replace("\\", "/"),
    })
    # Flip current arm in PROJECT_STATE
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    if "active_h1_execution" in state:
        state["active_h1_execution"]["current_arm"] = "treatment"
        state["active_h1_execution"]["control_completed_at"] = now_iso()
        state["updated_at"] = now_iso()
        write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    return proc.pid, log


def curves_csv(result: dict, path: Path):
    rows = result.get("curves") or []
    if not rows:
        path.write_text("checkpoint_step\n", encoding="utf-8")
        return
    keys = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for row in rows:
            w.writerow(row)


def episodes_csv(control: dict, treatment: dict, path: Path):
    keys = None
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = None
        for arm, result in (("control", control), ("treatment", treatment)):
            for row in result.get("episodes") or []:
                payload = {"arm": arm, **row}
                if w is None:
                    keys = list(payload.keys())
                    w = csv.DictWriter(fh, fieldnames=keys)
                    w.writeheader()
                w.writerow(payload)


def cost_to_quality(control: dict, treatment: dict) -> list[dict]:
    rows = []
    for arm, result in (("control", control), ("treatment", treatment)):
        qt = result.get("quality_target") or {}
        res = result.get("resources") or {}
        runtime = result.get("runtime_measurements") or {}
        rows.append({
            "arm": arm,
            "first_observed_checkpoint": qt.get("first_observed_checkpoint"),
            "confirmed_consecutive_checkpoint": qt.get("earliest_confirmed_consecutive_checkpoint"),
            "status": qt.get("status"),
            "train_probe_attempted": (res.get("attempted") or {}).get("train_probe"),
            "development_attempted": (res.get("attempted") or {}).get("development"),
            "reconstruction_attempted": (res.get("attempted") or {}).get("reconstruction"),
            "wall_seconds": res.get("wall_seconds"),
            "peak_tree_rss": runtime.get("process_tree_sampled_peak_bytes"),
        })
    return rows


def fixed_budget(control: dict, treatment: dict) -> list[dict]:
    c = {r["checkpoint_step"]: r for r in control.get("curves") or []}
    t = {r["checkpoint_step"]: r for r in treatment.get("curves") or []}
    rows = []
    for step in sorted(set(c) | set(t)):
        rows.append({
            "checkpoint_step": step,
            "control_clean": (c.get(step) or {}).get("clean_successes"),
            "control_unsafe": (c.get(step) or {}).get("unsafe_episodes"),
            "treatment_clean": (t.get(step) or {}).get("clean_successes"),
            "treatment_unsafe": (t.get(step) or {}).get("unsafe_episodes"),
        })
    return rows


def scientific_decisions(control: dict, treatment: dict) -> dict:
    c_qt = control.get("quality_target") or {}
    t_qt = treatment.get("quality_target") or {}
    c_res = control.get("resources") or {}
    t_res = treatment.get("resources") or {}
    c_first = c_qt.get("first_observed_checkpoint")
    t_first = t_qt.get("first_observed_checkpoint")
    sample_eff = "INCONCLUSIVE"
    if c_first and t_first:
        sample_eff = "GO_EXPLORATORY" if t_first < c_first else (
            "NO_GO" if t_first > c_first else "NEUTRAL_SAME_BOUNDARY"
        )
    elif t_first and not c_first:
        sample_eff = "GO_EXPLORATORY"
    elif c_first and not t_first:
        sample_eff = "NO_GO"
    else:
        sample_eff = "TARGET_NOT_REACHED_BOTH"
    c_wall = float(c_res.get("wall_seconds") or 0)
    t_wall = float(t_res.get("wall_seconds") or 0)
    # Computational efficiency at first attainment if both reached
    comp_eff = "INCONCLUSIVE"
    if c_first and t_first:
        # compare wall at arm completion is not cost-to-quality; use first boundary as proxy recorded cost
        # Prefer confirmed consecutive if available
        c_cost_step = c_qt.get("earliest_confirmed_consecutive_checkpoint") or c_first
        t_cost_step = t_qt.get("earliest_confirmed_consecutive_checkpoint") or t_first
        if t_cost_step < c_cost_step:
            comp_eff = "GO_EXPLORATORY_FEWER_FRESH_STEPS"
        elif t_cost_step > c_cost_step:
            comp_eff = "NO_GO_MORE_FRESH_STEPS"
        else:
            # same step: compare wall totals is unfair; mark wall comparison separately
            comp_eff = "SAME_BOUNDARY_COMPARE_FULL_COST"
    # Quality/safety at 300k
    c_curves = {r["checkpoint_step"]: r for r in control.get("curves") or []}
    t_curves = {r["checkpoint_step"]: r for r in treatment.get("curves") or []}
    c300 = c_curves.get(300000) or {}
    t300 = t_curves.get(300000) or {}

    def preserve(metric_c, metric_t, higher_better=True):
        if metric_c is None or metric_t is None:
            return "INCOMPLETE"
        if higher_better:
            if metric_t >= metric_c:
                return "PRESERVED_OR_BETTER"
            return "DEGRADED"
        if metric_t <= metric_c:
            return "PRESERVED_OR_BETTER"
        return "DEGRADED"

    nav = preserve(c300.get("clean_successes"), t300.get("clean_successes"), True)
    safety = preserve(c300.get("unsafe_episodes"), t300.get("unsafe_episodes"), False)
    overall = "EXPLORATORY_NEGATIVE_OR_INCONCLUSIVE"
    if sample_eff.startswith("GO") and nav.startswith("PRESERVED") and safety.startswith("PRESERVED"):
        overall = "GO_EXPLORATORY_PROMISING"
    elif sample_eff == "NO_GO" or nav == "DEGRADED" or safety == "DEGRADED":
        overall = "NO_GO_EXPLORATORY"
    return {
        "sample_efficiency_improvement": sample_eff,
        "computational_efficiency_improvement": comp_eff,
        "navigation_quality_preservation": nav,
        "safety_preservation": safety,
        "overall_exploratory_h1_evidence": overall,
        "control_first_target": c_first,
        "treatment_first_target": t_first,
        "control_wall_seconds": c_wall,
        "treatment_wall_seconds": t_wall,
        "h1_scientific": "NOT_VERIFIED_SINGLE_BLOCK",
        "computational_savings": "NOT_VERIFIED",
        "limits": [
            "One matched block only",
            "Quality target exploratory not equivalence margin",
            "RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED preserved",
            "Do not claim generalized Shared Replay effectiveness",
        ],
    }


def write_figures(control: dict, treatment: dict):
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
        xs, ys = [], []
        for row in result.get("curves") or []:
            xs.append(row["checkpoint_step"])
            ys.append(row.get(key))
        return xs, ys

    pairs = [
        ("clean_vs_interactions.png", "clean_successes", "Clean successes / 20", "Fresh interactions"),
        ("unsafe_vs_interactions.png", "unsafe_episodes", "Unsafe episodes / 20", "Fresh interactions"),
    ]
    for name, key, ylabel, xlabel in pairs:
        plt.figure(figsize=(7, 4))
        for arm, result, style in (("Control", control, "-o"), ("Treatment", treatment, "-s")):
            x, y = series(result, key)
            plt.plot(x, y, style, label=arm)
        plt.xlabel(xlabel)
        plt.ylabel(ylabel)
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(fig_dir / name, dpi=120)
        plt.close()

    # Wall / CPU proxies from resources only at end — mark as cumulative arm totals not per-boundary
    plt.figure(figsize=(6, 4))
    arms = ["Control", "Treatment"]
    walls = [
        float((control.get("resources") or {}).get("wall_seconds") or 0) / 60,
        float((treatment.get("resources") or {}).get("wall_seconds") or 0) / 60,
    ]
    cleans = [
        (series(control, "clean_successes")[1] or [None])[-1],
        (series(treatment, "clean_successes")[1] or [None])[-1],
    ]
    plt.scatter(walls, cleans)
    for a, x, y in zip(arms, walls, cleans):
        plt.annotate(a, (x, y))
    plt.xlabel("Cumulative wall minutes (arm total)")
    plt.ylabel("Clean successes at 300k")
    plt.tight_layout()
    plt.savefig(fig_dir / "clean_vs_wall.png", dpi=120)
    plt.close()

    # Cost-to-quality markers
    plt.figure(figsize=(7, 4))
    for arm, result, color in (("Control", control, "C0"), ("Treatment", treatment, "C1")):
        x, y = series(result, "clean_successes")
        plt.plot(x, y, "-o", color=color, label=arm)
        first = (result.get("quality_target") or {}).get("first_observed_checkpoint")
        if first is not None:
            plt.axvline(first, color=color, linestyle="--", alpha=0.5)
    plt.axhline(9, color="gray", linestyle=":", label="target clean≥9")
    plt.xlabel("Fresh interactions")
    plt.ylabel("Clean successes")
    plt.legend()
    plt.tight_layout()
    plt.savefig(fig_dir / "cost_to_quality.png", dpi=120)
    plt.close()


def package(control: dict, treatment: dict, decisions: dict):
    curves_csv(control, OUT / "CONTROL_LEARNING_CURVES.csv")
    curves_csv(treatment, OUT / "TREATMENT_LEARNING_CURVES.csv")
    episodes_csv(control, treatment, OUT / "EPISODE_RESULTS.csv")
    # Shared diagnostics
    shared_path = TREATMENT / "shared_sampling_diagnostics.json"
    if shared_path.is_file():
        rows = read_json(shared_path)
        if rows:
            with (OUT / "SHARED_SAMPLING_DIAGNOSTICS.csv").open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
    else:
        (OUT / "SHARED_SAMPLING_DIAGNOSTICS.csv").write_text("step,note\n,no_shared_diagnostics\n", encoding="utf-8")

    ctq = cost_to_quality(control, treatment)
    with (OUT / "COST_TO_QUALITY.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ctq[0].keys()))
        w.writeheader()
        w.writerows(ctq)
    fb = fixed_budget(control, treatment)
    with (OUT / "FIXED_BUDGET_COMPARISON.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(fb[0].keys()) if fb else ["checkpoint_step"])
        w.writeheader()
        w.writerows(fb)

    # Resource profile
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

    write_json(OUT / "H1_VERIFICATION.json", {
        "generated_at": now_iso(),
        "control_quality": control.get("quality_target"),
        "treatment_quality": treatment.get("quality_target"),
        "init_equality": read_json(TREATMENT / "init_equality.json") if (TREATMENT / "init_equality.json").is_file() else None,
        "decisions": decisions,
    })
    write_json(OUT / "CHECKPOINT_INDEX.json", {
        "control": sorted(p.name for p in (CONTROL / "recovery_index").glob("*.json")) if (CONTROL / "recovery_index").is_dir() else [],
        "treatment": sorted(p.name for p in (TREATMENT / "recovery_index").glob("*.json")) if (TREATMENT / "recovery_index").is_dir() else [],
    })

    # End-to-end cost analysis (RQ-2 donor cost from historical; mark unverified pieces)
    rq2 = ROOT / "handover/phase_rq2_300k_fresh"
    rq2_wall = None
    if (rq2 / "evidence/RESULT.json").is_file():
        rq2_wall = (read_json(rq2 / "evidence/RESULT.json").get("resources") or {}).get("wall_seconds")
    donor_prep = read_json(TREATMENT / "donor_bank_receipt.json") if (TREATMENT / "donor_bank_receipt.json").is_file() else {}
    e2e = f"""# End-to-end cost analysis (H1)

Generated: {now_iso()}

## Incremental reuse (donor already exists)
- Control B: train={ (control.get('resources') or {}).get('attempted') }, wall={(control.get('resources') or {}).get('wall_seconds')}
- Treatment B: train={ (treatment.get('resources') or {}).get('attempted') }, wall={(treatment.get('resources') or {}).get('wall_seconds')}
- Donor bank build/relabel (this block): {json.dumps(donor_prep)}

## Sequential discovery
- Independent sequence ≈ cost(A) + Control(B)
- Reuse sequence ≈ cost(A) + donor_prep + Treatment(B)
- Historical RQ-2 wall_seconds (descriptive, not primary exact comparator): {rq2_wall}
- RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED preserved; do not treat reconstructed B timing as exact.

## Shared runtime qualification (prior engineering)
- train=256, recon=23 (not double-counted as scientific H1 spend)
"""
    (OUT / "END_TO_END_COST_ANALYSIS.md").write_text(e2e, encoding="utf-8")

    write_figures(control, treatment)

    # Persian report
    d = decisions
    report = f"""# گزارش علمی H1 — Shared Experience در برابر SAC مستقل

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{now_iso()}</code>  
**مرز توقف:** <code dir="ltr">WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY</code>  
**بلوک:** <code dir="ltr">h1-matched-block-v0</code>

## هدف کیفیت از پیش منجمد
حداقل ۹ از ۲۰ موفقیت پاک و حداکثر ۳ از ۲۰ ناایمن (مرجع اکتشافی RQ-۳؛ حاشیهٔ هم‌ارزی آماری نیست).

## نتایج هدف
- Control: <code dir="ltr">{json.dumps(control.get('quality_target'), ensure_ascii=False)}</code>
- Treatment: <code dir="ltr">{json.dumps(treatment.get('quality_target'), ensure_ascii=False)}</code>

## تصمیم‌های جداگانه
- بهبود کارایی نمونه: **{d['sample_efficiency_improvement']}**
- بهبود کارایی محاسباتی: **{d['computational_efficiency_improvement']}**
- حفظ کیفیت ناوبری: **{d['navigation_quality_preservation']}**
- حفظ ایمنی: **{d['safety_preservation']}**
- شواهد اکتشافی کلی H1: **{d['overall_exploratory_h1_evidence']}**

## محدودیت‌ها
- یک بلوک جفت‌شده با یک donor ثابت فقط شواهد اکتشافی است.
- H1 علمی و صرفه‌جویی محاسباتی همچنان NOT_VERIFIED برای ادعای تعمیم‌یافته‌اند.
- <code dir="ltr">RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED</code> حفظ شده است.
- Reward C، انتقال Actor/Critic، Phase 4 و تکرار جدید H1 شروع نشده‌اند.

</div>
"""
    (OUT / "H1_REPORT_FA.md").write_text(report, encoding="utf-8")
    (OUT / "H1_SCIENTIFIC_DECISION.md").write_text(
        f"# H1 Scientific Decision\n\n```json\n{json.dumps(decisions, indent=2)}\n```\n",
        encoding="utf-8",
    )
    (OUT / "NEXT_EXPERIMENT_PROPOSAL.md").write_text(
        """# Next experiment proposal

Status: UNAPPROVED

Do not execute automatically.

Candidates (require separate authorization):
1. Independent outer-block replication of the same matched H1 design.
2. Only if H1 exploratory GO: cautious progressive shared-ratio study (not adaptive online).
3. Do not start Reward C, Actor/Critic transfer, or Phase 4 from this file alone.
""",
        encoding="utf-8",
    )

    # Manifest + zip
    deliverables = [
        OUT / "H1_REPORT_FA.md",
        OUT / "H1_PROTOCOL_FREEZE.json",
        OUT / "H1_VERIFICATION.json",
        OUT / "CONTROL_LEARNING_CURVES.csv",
        OUT / "TREATMENT_LEARNING_CURVES.csv",
        OUT / "EPISODE_RESULTS.csv",
        OUT / "SHARED_SAMPLING_DIAGNOSTICS.csv",
        OUT / "COST_TO_QUALITY.csv",
        OUT / "FIXED_BUDGET_COMPARISON.csv",
        OUT / "RESOURCE_PROFILE.csv",
        OUT / "END_TO_END_COST_ANALYSIS.md",
        OUT / "AUTHORIZATION_RECEIPTS.json",
        OUT / "CHECKPOINT_INDEX.json",
        OUT / "H1_SCIENTIFIC_DECISION.md",
        OUT / "NEXT_EXPERIMENT_PROPOSAL.md",
        OUT / "AUTHORIZATION_CONTROL.json",
        OUT / "AUTHORIZATION_TREATMENT.json",
    ]
    manifest = {"generated_at": now_iso(), "files": [], "excluded_large_artifacts": []}
    for path in deliverables:
        if path.is_file():
            manifest["files"].append({"path": str(path.relative_to(OUT)).replace("\\", "/"),
                                      "sha256": file_sha256(path)})
    for arm_root, label in ((CONTROL, "control"), (TREATMENT, "treatment")):
        for rel in ("result.json", "run.json", "init_fingerprint.json", "donor_bank_receipt.json"):
            p = arm_root / rel
            if p.is_file():
                manifest["files"].append({
                    "path": f"../runs/h1/matched/{arm_root.name}/{rel}",
                    "sha256": file_sha256(p),
                })
        # Exclude large transition shards / replay from zip but record hashes of manifests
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


def finalize(control: dict, treatment: dict):
    decisions = scientific_decisions(control, treatment)
    zpath = package(control, treatment, decisions)
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    state["updated_at"] = now_iso()
    state["phase_status"] = "WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY"
    state["next_action"] = "WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY"
    state["report"] = "handover/phase_h1_execution/H1_REPORT_FA.md"
    state["review_zip"] = str(zpath.relative_to(ROOT)).replace("\\", "/")
    if "active_h1_execution" in state:
        state["active_h1_execution"]["status"] = "completed"
        state["active_h1_execution"]["decisions"] = decisions
        state["active_h1_execution"]["completed_at"] = now_iso()
    acc = state.setdefault("acceptance", {})
    acc["scientific_h1"] = decisions["overall_exploratory_h1_evidence"]
    acc["computational_savings_qualification"] = "NO_GO"
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY</code>\n\n"
        "بلوک علمی H1 کامل شد. Reward C / انتقال / Phase 4 / تکرار خودکار را شروع نکنید.\n\n"
        "- گزارش: <code dir=\"ltr\">handover/phase_h1_execution/H1_REPORT_FA.md</code>\n"
        "- تصمیم: <code dir=\"ltr\">handover/phase_h1_execution/H1_SCIENTIFIC_DECISION.md</code>\n"
        "</div>\n",
        encoding="utf-8",
    )
    write_json(OUT / "BLOCK_COMPLETE.json", {
        "completed_at": now_iso(), "decisions": decisions, "zip": str(zpath),
    })
    return decisions, zpath


def main():
    launch = read_json(OUT / "CONTROL_LAUNCH.json")
    control = wait_result(CONTROL, launch.get("pid"), OUT / "control_run.log", "control")
    write_json(OUT / "CONTROL_COMPLETE.json", {"completed_at": now_iso(), "quality": control.get("quality_target")})
    if TREATMENT.exists() and (TREATMENT / "result.json").is_file():
        treatment = read_json(TREATMENT / "result.json")
    else:
        pid, log = launch_treatment()
        treatment = wait_result(TREATMENT, pid, log, "treatment")
    write_json(OUT / "TREATMENT_COMPLETE.json", {
        "completed_at": now_iso(), "quality": treatment.get("quality_target"),
    })
    decisions, zpath = finalize(control, treatment)
    print(json.dumps({"ok": True, "decisions": decisions, "zip": str(zpath)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
