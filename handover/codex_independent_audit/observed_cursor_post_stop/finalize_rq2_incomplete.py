"""Finalize RQ-2 handover after incomplete run (no recoverable checkpoint)."""
from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "phase_rq2"
EVIDENCE = OUT / "evidence"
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


def main():
    raw = json.loads((EVIDENCE / "RQ2_RAW.json").read_text(encoding="utf-8"))
    attempts = (EVIDENCE / "budget" / "attempts.jsonl").read_text(encoding="utf-8").strip().splitlines()
    settlements = [json.loads(line) for line in attempts if json.loads(line).get("kind") == "settle"]
    used = settlements[-1]["used"] if settlements else {}
    wall = settlements[-1].get("wall_seconds") if settlements else None

    # Archive partial stats
    from cardx.transitions import iter_shards, load_manifest
    root = EVIDENCE / "run_seed13" / "transitions"
    man, head = load_manifest(root)
    n = unsafe = success = geo = coll = 0
    rewards = []
    for _, b in iter_shards(root):
        n += len(b["training_step"])
        coll += int(np.sum(b["sim_collision"]))
        geo += int(np.sum(b["geometric_overlap"]))
        unsafe += int(np.sum(np.asarray(b["sim_collision"]) | np.asarray(b["geometric_overlap"])))
        success += int(np.sum(b["success"]))
        rewards.append(np.asarray(b["sac_reward"], dtype=np.float32))
    r = np.concatenate(rewards) if rewards else np.zeros(0, np.float32)

    partial = {
        "archive_head_step": head["step"],
        "n_transitions": n,
        "success_transitions": success,
        "unsafe_transitions": unsafe,
        "native_collision_transitions": coll,
        "geometric_overlap_transitions": geo,
        "sac_reward_mean": float(r.mean()) if len(r) else None,
        "sac_reward_sum": float(r.sum()) if len(r) else None,
    }

    # Empty learning curves (no eval completed)
    with (OUT / "LEARNING_CURVES.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "checkpoint_step", "success_rate", "episode_clean_success_rate", "episode_unsafe_rate", "status"
        ])
        w.writeheader()
        for step in [50000, 100000, 150000, 200000, 250000, 300000]:
            w.writerow({
                "checkpoint_step": step,
                "success_rate": "",
                "episode_clean_success_rate": "",
                "episode_unsafe_rate": "",
                "status": "NOT_REACHED",
            })
    with (OUT / "EPISODE_RESULTS.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("checkpoint_step,status\n")
        f.write("all,NO_EVALUATION_COMPLETED\n")
    with (OUT / "REWARD_COMPONENT_ANALYSIS.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(partial.keys()))
        w.writeheader()
        w.writerow(partial)
    with (OUT / "RESOURCE_PROFILE.csv").open("w", newline="", encoding="utf-8") as f:
        row = {
            "physical_train_probe": used.get("train_probe"),
            "physical_development": used.get("development"),
            "physical_reconstruction": used.get("reconstruction"),
            "active_wall_s": wall,
            "peak_working_set_bytes": settlements[-1].get("peak_working_set_bytes") if settlements else None,
            "status": "INCOMPLETE_WINERROR5_NO_CHECKPOINT",
            "env_interaction_s": "UNAVAILABLE",
            "checkpoint_publish_s": 0.0,
            "failed_attempts": 1,
        }
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        w.writeheader()
        w.writerow(row)

    jwrite(OUT / "CHECKPOINT_INDEX.json", {
        "generated_at": NOW,
        "checkpoints": [],
        "latest_verified_resumable": None,
        "partial_archive_head_step": head["step"],
        "note": "No scientific policy checkpoint was published before failure",
    })

    jwrite(OUT / "RQ2_VERIFICATION.json", {
        "schema_version": 1,
        "generated_at": NOW,
        "status": "INCOMPLETE_ENGINEERING_DEFECT",
        "acceptance_boundary": "WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY",
        "decision": "NO_GO_SCIENTIFIC_SCOUT_INCOMPLETE",
        "reason": (
            "Windows PermissionError (WinError 5) during atomic manifest replace at ~30k steps; "
            "no verified checkpoint published; cannot exact-resume; remaining train budget 270k "
            "< 300k required for authorized fresh restart; automatic budget increase forbidden"
        ),
        "reward_sha256_verified": True,
        "seed": 13,
        "attempted_train_probe": used.get("train_probe"),
        "remaining_train_probe": 300000 - int(used.get("train_probe") or 0),
        "checkpoints_completed": [],
        "promising_screen": {"pass": False, "reason": "no evaluation checkpoints completed"},
        "partial_archive": partial,
        "mitigation_landed": "cardx.files.atomic_output now retries WinError 5 replace",
        "scientific_claims": {
            "reward_superiority": "NOT_CLAIMED",
            "h1": "NOT_VERIFIED",
            "computational_savings": "NOT_VERIFIED",
        },
        "restart_policy": "Do not auto-restart; requires new explicit authorization if re-run desired",
    })

    write(OUT / "BEHAVIOR_ANALYSIS.md", f"""# RQ-2 Behavior Analysis (Incomplete)

Generated: {NOW}

No evaluation checkpoints were reached.

## Partial training archive (head={head['step']})

| Metric | Value |
| --- | ---: |
| Transitions | {n} |
| Success transitions | {success} |
| Unsafe transitions | {unsafe} |
| Native collisions | {coll} |
| Geometric overlaps | {geo} |
| Mean sac_reward | {partial['sac_reward_mean']} |

These are **training-distribution** facts only, not development-panel policy metrics.
They must not be used as PROMISING-screen evidence.
""")

    write(OUT / "RESOURCE_LEDGER_RECONCILIATION.md", f"""# RQ-2 Resource Ledger Reconciliation (Incomplete)

Generated: {NOW}

## Settlement

```json
{json.dumps(settlements[-1] if settlements else {{}}, indent=2)}
```

## Remaining ceilings after failed attempt

- train_probe remaining: {300000 - int(used.get('train_probe') or 0)}
- development remaining: {24000 - int(used.get('development') or 0)}
- reconstruction remaining: {2000 - int(used.get('reconstruction') or 0)}

Failed attempt costs count. No automatic top-up.
""")

    write(OUT / "NEXT_EXPERIMENT_PROPOSAL.md", f"""# Next Experiment Proposal

Generated: {NOW}

## Blocker

RQ-2 300k scout did not complete. A Windows atomic-replace `PermissionError` halted training near 30k without a verified checkpoint.

## Recommended next (requires new authorization)

1. Keep the hardened `atomic_output` retry.
2. Use recovery checkpoints denser than eval boundaries (e.g. every 10k) while still evaluating only at 50k…300k.
3. Resolve identity / deterministic thread capture inside the deterministic CPU context.
4. Authorize either:
   - a **fresh** 300k scout with a **new** full train budget, or
   - an explicit residual-budget protocol (scientifically weaker; not equivalent to the frozen 300k plan).

Do not auto-start RQ-3 / H1 / transfer / Phase 4.
""")

    write(OUT / "RQ2_REPORT_FA.md", f"""# گزارش RQ-2 — اسکات ۳۰۰هزار (ناتمام)

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{NOW}</code>  
**وضعیت:** <code dir="ltr">INCOMPLETE_ENGINEERING_DEFECT</code> / <code dir="ltr">NO_GO</code> علمی  
**مرز:** <code dir="ltr">WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY</code>

## چه رخ داد

آموزش با پاداش منجمد و بذر ۱۳ آغاز شد. هویت پاداش پیش از آموزش تأیید شد.
حدود ۳۰٬۰۰۰ تعامل پس از شروع، نوشتن اتمی <code dir="ltr">manifest.json</code> با
<code dir="ltr">WinError 5 Access is denied</code> شکست خورد.
هیچ چک‌پوینت علمی ۵۰هزار+ منتشر نشد؛ بنابراین ادامهٔ دقیق ممکن نیست.

## بودجه

- آموزش/کاوش مصرف‌شده (تلاش ناموفق): {used.get('train_probe')} / ۳۰۰۰۰۰
- باقی‌مانده آموزش: {300000 - int(used.get('train_probe') or 0)} — برای شروع مجدد کامل ۳۰۰هزار کافی نیست
- افزایش خودکار بودجه ممنوع است؛ راه‌اندازی مجدد خودکار انجام نشد

## شواهد جزئی آرشیو آموزش (نه ارزیابی توسعه)

- انتقال‌ها: {n}
- موفقیت در انتقال: {success}
- ناامن: {unsafe}
- میانگین پاداش: {partial['sac_reward_mean']}

صفحهٔ PROMISING قابل اعمال نیست (هیچ ارزیابی مرزی انجام نشد).

## اصلاح مهندسی فرودآمده

<code dir="ltr">cardx.files.atomic_output</code> اکنون برای <code dir="ltr">WinError 5</code> چندبار تلاش می‌کند.
برای اجرای بعدی، چک‌پوینت‌های بازیابی متراکم‌تر پیشنهاد می‌شود.

H1 / صرفه‌جویی / برتری پاداش: تأیید نشده / ادعا نشده.

</div>
""")

    # ZIP
    manifest = {}
    zip_path = OUT / "CARDX_RQ2_300K_Review.zip"
    if zip_path.exists():
        zip_path.unlink()
    files = [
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
        EVIDENCE / "run_seed13" / "run.json",
        EVIDENCE / "run_seed13" / "reward_event_aware.json",
        EVIDENCE / "run_seed13" / "transitions" / "manifest.json",
        ROOT / "configs" / "rq2-300k.json",
        ROOT / "scripts" / "run_rq2_300k_scout.py",
        ROOT / "src" / "cardx" / "files.py",
        ROOT / "src" / "cardx" / "event_reward.py",
    ]
    # one shard sample
    shard = EVIDENCE / "run_seed13" / "transitions" / "shard-00000001.npz"
    if shard.is_file():
        files.append(shard)
    excluded = []
    for p in (EVIDENCE / "run_seed13" / "transitions").glob("shard-*.npz"):
        if p != shard:
            excluded.append({"path": p.relative_to(ROOT).as_posix(), "sha256": sha_file(p), "bytes": p.stat().st_size})

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            if not path.is_file():
                continue
            arc = path.relative_to(ROOT).as_posix()
            zf.write(path, arcname=arc)
            manifest[arc] = sha_file(path)
        man = OUT / "SHA256_MANIFEST.json"
        jwrite(man, {"generated_at": NOW, "files": manifest, "excluded_large_artifacts": excluded})
        zf.write(man, arcname=man.relative_to(ROOT).as_posix())

    jwrite(OUT / "SHA256_MANIFEST.json", {
        "generated_at": NOW,
        "zip": zip_path.relative_to(ROOT).as_posix(),
        "zip_sha256": sha_file(zip_path),
        "files": manifest,
        "excluded_large_artifacts": excluded,
    })

    # Update project state
    state_path = ROOT / "research" / "master_plan" / "PROJECT_STATE.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["updated_at"] = NOW
    state["phase_status"] = "RQ2_300K_INCOMPLETE_ENGINEERING_DEFECT_REVIEW"
    state["acceptance"]["rq2_300k_scout"] = "INCOMPLETE_NO_GO_NO_CHECKPOINT"
    state["current_approved_budget"]["rq2_300k"] = {
        "train_probe": 300000,
        "development": 24000,
        "reconstruction": 2000,
        "wall_minutes": 240,
        "authorized_by": "user Authorize RQ-2 Long-Horizon Scientific Reward Scout",
        "status": "spent_partial_failed",
    }
    state["counters"]["rq2_300k"] = {
        "attempted": used,
        "committed": settlements[-1].get("committed") if settlements else {},
        "remaining": {
            "train_probe": 300000 - int(used.get("train_probe") or 0),
            "development": 24000 - int(used.get("development") or 0),
            "reconstruction": 2000 - int(used.get("reconstruction") or 0),
        },
        "status": "INCOMPLETE_WINERROR5",
        "archive_head_step": head["step"],
    }
    state["blockers"] = [
        "RQ-2 incomplete: WinError 5 at ~30k; no verified checkpoint; remaining train 270k < 300k for fresh restart",
        "New explicit authorization required for any RQ-2 re-run",
        "H1_BLOCK shared checkpoint hash/identity binding UNRESOLVED",
        "H1_BLOCK shared exact continuation equality UNRESOLVED",
        "H1_BLOCK shared child-process resource accounting UNRESOLVED",
        "Scientific H1 NOT_VERIFIED",
        "Computational savings NOT_VERIFIED",
    ]
    state["next_action"] = "WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY"
    state["report"] = "handover/phase_rq2/RQ2_REPORT_FA.md"
    state["review_zip"] = "handover/phase_rq2/CARDX_RQ2_300K_Review.zip"
    state["recommended_next"] = "Authorize fresh RQ-2 re-run with recovery checkpoints + hardened atomic IO, or revise protocol; no RQ-3/H1/transfer"
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    write(ROOT / "research" / "master_plan" / "NEXT_ACTION.md", """# اقدام بعدی CARD-X

<div dir="rtl" lang="fa">

**مرز:** <code dir="ltr">WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY</code>

اسکات RQ-2 به‌دلیل نقص مهندسی ویندوز (<code dir="ltr">WinError 5</code> روی replace اتمی) در حدود ۳۰هزار گام بدون چک‌پوینت متوقف شد.
باقی‌ماندهٔ بودجه برای شروع مجدد کامل ۳۰۰هزار کافی نیست؛ افزایش خودکار انجام نشد.

- گزارش: <code dir="ltr">handover/phase_rq2/RQ2_REPORT_FA.md</code>
- ZIP: <code dir="ltr">handover/phase_rq2/CARDX_RQ2_300K_Review.zip</code>

هر اجرای مجدد RQ-2 نیازمند مجوز صریح جدید است. RQ-3 / H1 / انتقال / Phase 4 را شروع نکنید.

</div>
""")
    print(json.dumps({"status": "INCOMPLETE", "zip": str(zip_path), "sha": sha_file(zip_path)}, indent=2))


if __name__ == "__main__":
    main()
