"""Build RQ-2 scientific handover package from completed scout evidence."""
from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "phase_rq2"
EVIDENCE = OUT / "evidence"
RAW_PATH = EVIDENCE / "RQ2_RAW.json"
TEH = timezone(timedelta(hours=3, minutes=30))
NOW = datetime.now(TEH).isoformat()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def jwrite(path: Path, doc) -> None:
    write(path, json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_raw():
    return json.loads(RAW_PATH.read_text(encoding="utf-8"))


def figures(curves: list[dict]):
    if not curves:
        return []
    steps = [c["checkpoint_step"] for c in curves]
    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    def save(name, ys, ylabel, title):
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(steps, ys, marker="o")
        ax.set_xlabel("Training interactions")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, alpha=0.3)
        p = fig_dir / name
        fig.tight_layout()
        fig.savefig(p, dpi=120)
        plt.close(fig)
        paths.append(p)
        return p

    save("success_rate.png", [c["success_rate"] for c in curves], "Success rate", "RQ-2 Success")
    save("clean_success_rate.png", [c["episode_clean_success_rate"] for c in curves], "EpisodeCleanSuccess", "RQ-2 Clean Success")
    save("unsafe_rate.png", [c["episode_unsafe_rate"] for c in curves], "EpisodeUnsafe rate", "RQ-2 Unsafe")
    save("goal_progress.png", [c["mean_goal_progress"] for c in curves], "Mean goal progress", "RQ-2 Goal Progress")
    save("cumulative_wall.png", [c["cumulative_wall_s"] for c in curves], "Cumulative wall seconds", "RQ-2 Compute Cost")
    return paths


def behavior_md(raw: dict) -> str:
    curves = raw.get("learning_curves") or []
    arch = raw.get("archive_analysis") or {}
    final = curves[-1] if curves else {}
    mid = {c["checkpoint_step"]: c for c in curves}

    def g(step, key):
        return (mid.get(step) or {}).get(key)

    improving = None
    if all(s in mid for s in (200000, 250000, 300000)):
        improving = (
            g(300000, "episode_clean_success_rate") >= g(250000, "episode_clean_success_rate")
            and g(250000, "episode_clean_success_rate") >= g(200000, "episode_clean_success_rate") - 1e-9
        )
    return f"""# RQ-2 Behavior Analysis

Generated: {NOW}

## Learning trajectory

| Step | Success | CleanSuccess | Unsafe | Goal progress |
| ---: | ---: | ---: | ---: | ---: |
""" + "\n".join(
        f"| {c['checkpoint_step']} | {c['success_rate']:.3f} | {c['episode_clean_success_rate']:.3f} | "
        f"{c['episode_unsafe_rate']:.3f} | {c['mean_goal_progress']:.3f} |"
        for c in curves
    ) + f"""

## Archive-derived reward components

- Transitions: {arch.get('n_transitions')}
- Fixed-task mean / sum: {arch.get('fixed_task_mean')} / {arch.get('fixed_task_sum')}
- Progress-shaping mean / sum: {arch.get('progress_shaping_mean')} / {arch.get('progress_shaping_sum')}
- Total reward mean±std: {arch.get('total_reward_mean')} ± {arch.get('total_reward_std')}
- Fraction negative total: {arch.get('frac_negative_total')}
- Fraction away-from-goal steps: {arch.get('frac_away_from_goal')}
- Max consecutive unsafe: {arch.get('max_consecutive_unsafe')}

## Interpretive notes (exploratory)

- Improving 200k→250k→300k (non-decreasing clean success): {improving}
- Final clean successes /20: {(final.get('episode_clean_success_rate') or 0)*20:.2f}
- Final unsafe /20: {(final.get('episode_unsafe_rate') or 1)*20:.2f}
- PROMISING screen: {(raw.get('promising_screen') or {}).get('pass')}
- Context only: Native Phase 2A and Phase 3C.1 near-zero success at ≤100k/25k are historical negatives, not controlled causal comparisons.
- H1 / compute savings: NOT_VERIFIED
"""


def main():
    raw = load_raw()
    curves = raw.get("learning_curves") or []
    arch = raw.get("archive_analysis") or {}
    promising = raw.get("promising_screen") or {}
    budget = raw.get("budget_snapshot") or {}
    figs = figures(curves)

    # Reward component CSV
    with (OUT / "REWARD_COMPONENT_ANALYSIS.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(arch.keys()) if arch else ["n_transitions"])
        w.writeheader()
        if arch:
            w.writerow(arch)

    # Resource profile CSV
    row = raw.get("resource_profile") or {}
    with (OUT / "RESOURCE_PROFILE.csv").open("w", newline="", encoding="utf-8") as f:
        if row:
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            w.writeheader()
            w.writerow(row)

    write(OUT / "BEHAVIOR_ANALYSIS.md", behavior_md(raw))
    write(OUT / "RESOURCE_LEDGER_RECONCILIATION.md", f"""# RQ-2 Resource Ledger Reconciliation

Generated: {NOW}

## Physical (BudgetJournal attempted)

```json
{json.dumps(budget.get('attempted'), indent=2)}
```

## Remaining

```json
{json.dumps(budget.get('remaining'), indent=2)}
```

## Distinctions

- Physical train/probe/development/reconstruction come from `account_step` during simulator calls.
- Logical learner counters (`n_updates`, checkpoint steps) are separate and must not be treated as additive cost categories with overlapping wall timers.
- `env_interaction_s` in the profile may include nested learner update time within `advance`; do not sum with other wall slices as independent totals.
- Missing measurements are `UNAVAILABLE`, never silent zero.

## Child/shared accounting

Standalone RQ-2 path. SharedReplayBuffer child-accounting H1 blockers remain unresolved and untouched.
""")

    final = curves[-1] if curves else {}
    jwrite(OUT / "RQ2_VERIFICATION.json", {
        "schema_version": 1,
        "generated_at": NOW,
        "status": raw.get("status"),
        "acceptance_boundary": "WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY",
        "reward_sha256_verified": raw.get("preflight", {}).get("reward_sha256"),
        "seed": 13,
        "checkpoints_completed": [c["checkpoint_step"] for c in curves],
        "promising_screen": promising,
        "final_metrics": {
            "success_rate": final.get("success_rate"),
            "episode_clean_success_rate": final.get("episode_clean_success_rate"),
            "episode_unsafe_rate": final.get("episode_unsafe_rate"),
        },
        "scientific_claims": {
            "reward_superiority": "NOT_CLAIMED",
            "h1": "NOT_VERIFIED",
            "computational_savings": "NOT_VERIFIED",
            "convergence_at_300k": "NOT_ASSUMED",
        },
        "budget": budget,
        "resource_profile": row,
    })

    write(OUT / "NEXT_EXPERIMENT_PROPOSAL.md", f"""# Next Experiment Proposal (post RQ-2)

Generated: {NOW}

## Immediate

Stop at scientific review. Do **not** auto-start RQ-3, H1, transfer, or Phase 4.

## If PROMISING screen failed

- Inspect reward hacking / unsafe streaks / away-from-goal fraction in `BEHAVIOR_ANALYSIS.md`.
- Consider a second balanced reward coefficient investigation only with new explicit authorization.
- Do not silently retune after seeing results without a new protocol freeze.

## If PROMISING screen passed

- Still exploratory only — one seed is not confirmatory.
- Any Shared Experience / H1 path must first clear unresolved shared checkpoint & accounting blockers.
- Optional: multi-seed replication of the same frozen reward under a new authorization.

## Preserved negatives

Historical Native and Phase 3C.1 negatives remain part of the scientific record.
""")

    write(OUT / "RQ2_REPORT_FA.md", f"""# گزارش علمی RQ-2 — اسکات پاداش ۳۰۰هزار

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{NOW}</code>  
**وضعیت اجرا:** <code dir="ltr">{raw.get('status')}</code>  
**صفحهٔ PROMISING:** <code dir="ltr">{promising.get('pass')}</code>  
**مرز:** <code dir="ltr">WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY</code>

## قرارداد منجمد

- پاداش: <code dir="ltr">event_aware_v1</code> / <code dir="ltr">fixed_task_v0__progress_clip025_v0</code>
- SHA: <code dir="ltr">{raw.get('preflight',{{}}).get('reward_sha256')}</code>
- بذر آموزش: ۱۳ · CPU · بدون SharedReplay / اهدا / انتقال / LLM

## منحنی یادگیری (خلاصه)

| گام | موفقیت | CleanSuccess | Unsafe |
| ---: | ---: | ---: | ---: |
""" + "\n".join(
        f"| {c['checkpoint_step']} | {c['success_rate']:.3f} | {c['episode_clean_success_rate']:.3f} | {c['episode_unsafe_rate']:.3f} |"
        for c in curves
    ) + f"""

## بودجه فیزیکی

آموزش/کاوش: {(budget.get('attempted') or {}).get('train_probe')} / ۳۰۰۰۰۰ ·  
توسعه: {(budget.get('attempted') or {}).get('development')} / ۲۴۰۰۰ ·  
بازسازی: {(budget.get('attempted') or {}).get('reconstruction')} / ۲۰۰۰ ·  
دیوار: {(row or {}).get('active_wall_s')} ثانیه

## ادعاها

برتری پاداش / H1 / صرفه‌جویی محاسباتی: ادعا نشده / تأیید نشده.  
همگرایی در ۳۰۰هزار فرض نشده است. نتایج منفی تاریخی حفظ شده‌اند.

جزئیات رفتار: <code dir="ltr">BEHAVIOR_ANALYSIS.md</code>

</div>
""")

    # ZIP
    manifest = {}
    zip_path = OUT / "CARDX_RQ2_300K_Review.zip"
    if zip_path.exists():
        zip_path.unlink()
    include = [
        OUT / "RQ2_REPORT_FA.md",
        OUT / "RQ2_PROTOCOL_FREEZE.json",
        OUT / "RQ2_VERIFICATION.json",
        OUT / "LEARNING_CURVES.csv",
        OUT / "EPISODE_RESULTS.csv",
        OUT / "REWARD_COMPONENT_ANALYSIS.csv",
        OUT / "BEHAVIOR_ANALYSIS.md",
        OUT / "CHECKPOINT_INDEX.json",
        OUT / "RESOURCE_PROFILE.csv",
        OUT / "RESOURCE_LEDGER_RECONCILIATION.md",
        OUT / "NEXT_EXPERIMENT_PROPOSAL.md",
        EVIDENCE / "RQ2_RAW.json",
        EVIDENCE / "PREFLIGHT.json",
        EVIDENCE / "budget" / "attempts.jsonl",
        ROOT / "configs" / "rq2-300k.json",
        ROOT / "scripts" / "run_rq2_300k_scout.py",
        ROOT / "src" / "cardx" / "event_reward.py",
        ROOT / "src" / "cardx" / "run.py",
    ] + figs
    for ev in sorted(EVIDENCE.glob("eval_*.json")):
        include.append(ev)
    # representative transitions shard
    shards = list((EVIDENCE / "run_seed13" / "transitions").glob("shard-*.npz"))
    if shards:
        include.append(shards[0])
        include.append(EVIDENCE / "run_seed13" / "run.json")
        include.append(EVIDENCE / "run_seed13" / "reward_event_aware.json")

    excluded = []
    for ckpt in (EVIDENCE / "run_seed13" / "checkpoints").glob("step_*") if (EVIDENCE / "run_seed13" / "checkpoints").is_dir() else []:
        for f in ckpt.glob("*"):
            if f.is_file() and f.stat().st_size > 1_000_000:
                excluded.append({
                    "path": f.relative_to(ROOT).as_posix(),
                    "sha256": sha_file(f),
                    "bytes": f.stat().st_size,
                    "reason": "large checkpoint artifact retained on disk",
                })

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in include:
            if not path.is_file():
                continue
            arc = path.relative_to(ROOT).as_posix()
            zf.write(path, arcname=arc)
            manifest[arc] = sha_file(path)
        man_path = OUT / "SHA256_MANIFEST.json"
        jwrite(man_path, {"generated_at": NOW, "files": manifest, "excluded_large_artifacts": excluded})
        zf.write(man_path, arcname=man_path.relative_to(ROOT).as_posix())

    jwrite(OUT / "SHA256_MANIFEST.json", {
        "generated_at": NOW,
        "zip": zip_path.relative_to(ROOT).as_posix(),
        "zip_sha256": sha_file(zip_path),
        "files": manifest,
        "excluded_large_artifacts": excluded,
    })
    print(json.dumps({"zip": str(zip_path), "sha": sha_file(zip_path), "promising": promising.get("pass")}, indent=2))


if __name__ == "__main__":
    main()
