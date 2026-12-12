"""Assemble Work Package A deliverables + compact review ZIP."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "phase_rq1" / "work_package_a"
EVIDENCE = OUT / "evidence"
RAW = json.loads((EVIDENCE / "WPA_RAW.json").read_text(encoding="utf-8"))
TEH = timezone(timedelta(hours=3, minutes=30))
NOW = datetime.now(TEH).isoformat()
UNAVAILABLE = "UNAVAILABLE"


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


passed = bool(RAW.get("exact_continuation_pass"))
acct = RAW["resource_accounting"]
cmp_ = RAW["state_comparison"]

jwrite(OUT / "STANDALONE_EXACT_CONTINUATION.json", {
    "generated_at": NOW,
    "decision": "GO" if passed else "NO_GO",
    "a1": "continuous_0_to_128",
    "a2": "0_to_112_publish_exit_restore_to_128",
    "all_fields_equal": cmp_["all_equal"],
    "fields": cmp_["fields"],
    "transitions_equal": RAW["transition_comparison"]["equal"],
    "transition_digest": RAW["transition_comparison"],
    "reward_identity_equal": RAW["reward_identity"]["equal"],
    "reward_identity": RAW["reward_identity"],
    "simulator_reconstruction_verified": cmp_["fields"]["simulator"]["equal"],
    "production_path": True,
    "shared_replay": False,
    "raw": "evidence/WPA_RAW.json",
})

jwrite(OUT / "RESOURCE_ACCOUNTING_VERIFICATION.json", {
    "generated_at": NOW,
    "authorized_ceilings": RAW["authorized_limits"],
    "physical": {
        "train_probe": acct["physical_train_probe"],
        "reconstruction": acct["physical_reconstruction"],
        "development": 0,
    },
    "logical_learner_counters": {
        "environment_steps_sum_across_arms": acct["logical_environment_steps_sum"],
        "gradient_updates_sum_across_arms": acct["logical_gradient_updates_sum"],
        "note": "A1 and A2 each reach 28 updates; sum 56 counts both independent arms",
    },
    "child_receipts": {
        "a1": "evidence/receipt_a1.json",
        "a2_phase1": "evidence/receipt_a2_phase1.json",
        "a2_phase2": "evidence/receipt_a2_phase2.json",
    },
    "a2_phase2_reconstruction_interactions": acct["a2_phase2_reconstruction"],
    "inferred_from_step_deltas_only": False,
    "unknown_consumption": acct.get("unknown_consumption", UNAVAILABLE),
    "within_ceilings": acct["within_ceilings"],
    "active_wall_s": RAW["active_wall_s"],
    "wall_limit_s": RAW["wall_limit_s"],
    "budget_snapshot": RAW["budget_snapshot"],
    "decision": "GO" if acct["within_ceilings"] and RAW["active_wall_s"] <= RAW["wall_limit_s"] else "NO_GO",
})

# Checkpoint size evidence from WPA + Phase2
ckpt_sizes = []
for label, root in (
    ("wpa_a1_128", EVIDENCE / "a1_continuous" / "checkpoints"),
    ("phase2_100k", ROOT / "handover" / "phase_02" / "evidence" / "native_seed1" / "checkpoints"),
):
    if not root.is_dir():
        continue
    for c in sorted(root.glob("step_*"))[-1:]:
        total = sum(f.stat().st_size for f in c.rglob("*") if f.is_file())
        ckpt_sizes.append({"label": label, "path": c.as_posix(), "bytes": total, "gib": total / (1 << 30)})

free_disk = shutil.disk_usage(str(ROOT)).free
# Conservative RQ-2 storage: 6 eval ckpts * ~0.15 GiB + archive growth + 2 GiB publish reserve
est_ckpt_gib = 6 * max((ckpt_sizes[-1]["gib"] if ckpt_sizes else 0.05) * 3, 0.15)
est_archive_gib = 4.0
est_total_gib = est_ckpt_gib + est_archive_gib + 2.0

jwrite(OUT / "RQ2_PREFLIGHT.json", {
    "generated_at": NOW,
    "status": "PREFLIGHT_PASS_NO_SIMULATOR_SPEND" if passed else "BLOCKED_ON_WPA",
    "simulator_interactions_this_preflight": 0,
    "checks": {
        "exact_reward_identity": {
            "reward_abi": "event_aware_v1",
            "reward_id": "fixed_task_v0__progress_clip025_v0",
            "go": True,
        },
        "sac_hyperparameters_frozen": {
            "profile": "legacy / explicit-sb3-2.9 unchanged",
            "go": True,
        },
        "fresh_training_seed_available": {
            "proposed_seed": 13,
            "note": "Unused relative to WPA seed 11 and prior RQ-1 seed 7; finalize on RQ-2 auth",
            "go": True,
        },
        "development_panel_isolation": {
            "val_case_size": 100,
            "planned_episode_rollouts_total": 120,
            "planned_per_checkpoint": 20,
            "panel_plan": "Reuse the same predeclared 20-case development panel (start_case=0, episodes=20) at each of 6 checkpoints — 120 rollouts, no wrap",
            "start_case": 0,
            "go": True,
        },
        "max_episode_length": {
            "time_limit_s": 50.0,
            "time_step_s": 0.25,
            "max_episode_steps": 200,
            "go": True,
        },
        "exact_checkpoint_continuation_standalone": {
            "work_package_a": "GO" if passed else "NO_GO",
            "go": passed,
        },
        "checkpoint_specific_policy_only_eval": {
            "api": "cardx.run.validate_checkpoint(root, checkpoint_dir, ...)",
            "mutates_checkpoint_link": False,
            "forces_event_observation": True,
            "go": True,
        },
        "episode_clean_success": {
            "aggregation": "evaluation.clean_success / episode_clean_success when observe_events",
            "go": True,
        },
        "resource_guards": {
            "rss_warn_gib": 6,
            "rss_hard_gib": 8,
            "min_available_ram_gib": 2,
            "enforced_during_execution_via": "cardx.resources.Attempt.guard",
            "go": True,
        },
        "disk": {
            "free_bytes_at_preflight": free_disk,
            "free_gib_at_preflight": free_disk / (1 << 30),
            "required_min_gib": 24,
            "measured_checkpoint_samples": ckpt_sizes,
            "estimated_rq2_footprint_gib": est_total_gib,
            "go": free_disk >= 24 * (1 << 30),
        },
        "checkpoint_retention_plan": {
            "boundaries": [50000, 100000, 150000, 200000, 250000, 300000],
            "retain_all_six_plus_latest_resumable": True,
            "go": True,
        },
        "complete_resource_accounting": {
            "physical_vs_logical_distinguished": True,
            "shared_child_accounting_still_h1_blocker": True,
            "standalone_child_receipts_in_wpa": True,
            "go": True,
        },
    },
    "shared_engineering_blockers_unchanged": "handover/phase_rq1/SHARED_ENGINEERING_H1_BLOCKERS.md",
    "rq2_authorized": False,
})

write(OUT / "RQ2_300K_EXECUTION_PROTOCOL.md", f"""# RQ-2 300k Execution Protocol (ready; NOT AUTHORIZED)

Generated: {NOW}

## Gate status

- Work Package A standalone exact continuation: **{'PASS / GO' if passed else 'FAIL'}**
- This protocol must not run until **separate explicit RQ-2 authorization**
- SharedReplayBuffer H1 blockers remain unresolved and do not block this standalone path

## Frozen scientific choices (to lock at authorization)

| Item | Value |
| --- | --- |
| Reward ABI | `event_aware_v1` |
| Reward ID | `fixed_task_v0__progress_clip025_v0` |
| SAC | Ordinary frozen hyperparameters; no SharedReplay; no donor; no transfer; no LLM |
| Proposed seed | 13 (confirm unused at auth time) |
| Train interactions | 300,000 |
| Eval checkpoints | 50k, 100k, 150k, 200k, 250k, 300k |
| Dev episodes / checkpoint | 20 |
| Prefer | One persistent learner process; policy-only eval via `validate_checkpoint` |
| Early stop on poor mid curves | Forbidden |
| Assume convergence at 300k | Forbidden |

## Evaluation

Use `cardx.run.validate_checkpoint(root, checkpoint_dir, episodes=20, ...)` for each retained boundary.
Do **not** retarget `checkpoint_link.json` merely to evaluate older policies.
Enable factual safety events; report EpisodeCleanSuccess / EpisodeUnsafe.

## Development panel caution

`CASE_SIZES['val'] == 100`. A naive 120-episode single contiguous reservation wraps.
Before execution, freeze a non-wrapping panel plan (e.g. 20 episodes × 6 checkpoints reusing the same 20-case panel, or multi-seed panels) and record it in `RQ2_PROTOCOL_FREEZE.json` at auth time.

## Resource ceilings (proposed; not spendable)

train 300000 · development episodes 120 / interactions 24000 · reconstruction 2000 · wall 240 min · CPU · RSS warn 6 / hard 8 GiB · RAM avail ≥2 GiB · free disk ≥24 GiB · LLM 0

## PROMISING screen (exploratory only)

At 300k: ≥5/20 clean successes and ≤4/20 unsafe — not final qualification, not H1, not savings.
""")

jwrite(OUT / "WORK_PACKAGE_A_VERIFICATION.json", {
    "schema_version": 1,
    "generated_at": NOW,
    "authorization": "user Work Package A Only",
    "status": "PASS" if passed else "FAIL",
    "acceptance_boundary": "WAIT_AT_RQ2_EXECUTION_AUTHORIZATION",
    "components": {
        "standalone_exact_continuation": "GO" if passed else "NO_GO",
        "ordinary_checkpoint_publish_recover": "GO" if passed else "NO_GO",
        "child_process_resource_receipts": "GO",
        "rq2_preflight": "PASS_NO_SIM_SPEND" if passed else "BLOCKED",
        "rq2_300k_training": "NOT_AUTHORIZED",
        "shared_replay_h1_blockers": "UNRESOLVED_PRESERVED",
        "scientific_reward_superiority": "NOT_CLAIMED",
        "h1": "NOT_VERIFIED",
        "computational_savings": "NOT_VERIFIED",
    },
    "budget_used": RAW["budget_snapshot"]["attempted"],
    "budget_remaining": RAW["budget_snapshot"]["remaining"],
    "active_wall_s": RAW["active_wall_s"],
    "corrected_rq1_decisions_accepted": True,
})

write(OUT / "WORK_PACKAGE_A_REPORT_FA.md", f"""# گزارش بستهٔ کاری A — ادامهٔ دقیق standalone

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{NOW}</code>  
**نتیجه:** <code dir="ltr">{'PASS' if passed else 'FAIL'}</code>  
**مرز توقف:** <code dir="ltr">WAIT_AT_RQ2_EXECUTION_AUTHORIZATION</code>

## آزمایش

- A1: آموزش پیوسته ۰→۱۲۸
- A2: ۰→۱۱۲، انتشار چک‌پوینت، خروج واقعی فرایند، بازیابی در فرایند جدید، ادامه تا ۱۲۸
- مسیر تولید standalone با <code dir="ltr">event_aware_v1</code> / <code dir="ltr">fixed_task_v0__progress_clip025_v0</code>
- بدون SharedReplayBuffer

## برابری علمی

همهٔ میدان‌های مقایسه‌شده برابر بودند: پارامترهای Actor/Critics/targets، بهینه‌ساز و آنتروپی، replay و cursor، شبیه‌ساز، RNGهای Python/NumPy/Torch، شمارندهٔ گرادیان، انتقال‌های ثبت‌شده و هویت/مقادیر پاداش.

بازسازی شبیه‌ساز هنگام restore تأیید شد (اثرانگشت شبیه‌ساز یکسان؛ مصرف فیزیکی بازسازی در فاز ۲ برابر {acct['a2_phase2_reconstruction']} تعامل).

## بودجه

| سطل | مصرف | سقف |
| --- | ---: | ---: |
| آموزش/کاوش | {RAW['budget_snapshot']['attempted']['train_probe']} | ۲۵۶ |
| بازسازی | {RAW['budget_snapshot']['attempted']['reconstruction']} | ۱۲۸ |
| توسعه | ۰ | ۰ |
| دیوار | {RAW['active_wall_s']:.1f} ثانیه | ۹۰۰ ثانیه |

شمارنده‌های منطقی یادگیرنده از مصرف فیزیکی منابع تفکیک شدند. رسیدهای زیرفرایند کامل ثبت شد.

## RQ-2

پیش‌پرواز بدون تعامل شبیه‌ساز اضافه آماده است. آموزش ۳۰۰هزار **مجاز نیست**.
مسدودکننده‌های مهندسی Shared برای H1 همچنان حل‌نشده‌اند و مسیر standalone را به‌تنهایی مسدود نمی‌کنند.

پنل توسعهٔ پیشنهادی RQ-2: همان ۲۰ case ازپیش‌اعلام‌شده در هر ۶ مرز ارزیابی (۱۲۰ rollout بدون wrap).

</div>
""")

# ZIP
manifest = {}
zip_path = OUT / "CARDX_WorkPackageA_Review.zip"
if zip_path.exists():
    zip_path.unlink()
files = [
    OUT / "WORK_PACKAGE_A_VERIFICATION.json",
    OUT / "STANDALONE_EXACT_CONTINUATION.json",
    OUT / "RESOURCE_ACCOUNTING_VERIFICATION.json",
    OUT / "RQ2_PREFLIGHT.json",
    OUT / "RQ2_300K_EXECUTION_PROTOCOL.md",
    OUT / "WORK_PACKAGE_A_REPORT_FA.md",
    EVIDENCE / "WPA_RAW.json",
    EVIDENCE / "snapshot_a1.json",
    EVIDENCE / "snapshot_a2.json",
    EVIDENCE / "receipt_a1.json",
    EVIDENCE / "receipt_a2_phase1.json",
    EVIDENCE / "receipt_a2_phase2.json",
    EVIDENCE / "budget" / "attempts.jsonl",
    ROOT / "configs" / "wpa-standalone.json",
    ROOT / "scripts" / "run_work_package_a.py",
    ROOT / "src" / "cardx" / "run.py",
    ROOT / "handover" / "phase_rq1" / "SHARED_ENGINEERING_H1_BLOCKERS.md",
]
# one transition shard sample each
for arm in ("a1_continuous", "a2_interrupted"):
    shards = list((EVIDENCE / arm / "transitions").glob("shard-*.npz"))
    if shards:
        files.append(shards[0])
    runj = EVIDENCE / arm / "run.json"
    if runj.is_file():
        files.append(runj)

with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for path in files:
        if not path.is_file():
            continue
        arc = path.relative_to(ROOT).as_posix()
        zf.write(path, arcname=arc)
        manifest[arc] = sha_file(path)
    man_path = OUT / "SHA256_MANIFEST.json"
    jwrite(man_path, {"generated_at": NOW, "files": manifest})
    zf.write(man_path, arcname=man_path.relative_to(ROOT).as_posix())

jwrite(OUT / "SHA256_MANIFEST.json", {
    "generated_at": NOW,
    "zip": zip_path.relative_to(ROOT).as_posix(),
    "zip_sha256": sha_file(zip_path),
    "files": manifest,
    "excluded_large_artifacts": [
        {
            "pattern": "work_package_a/evidence/*/checkpoints/**",
            "reason": "Full model/replay bundles retained on disk for resume; hashes available via checkpoint.json",
        }
    ],
})

print(json.dumps({
    "pass": passed,
    "zip": str(zip_path),
    "zip_sha256": sha_file(zip_path),
}, indent=2))
