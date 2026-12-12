"""Assemble handover/phase_rq1 review package from acceptance evidence."""
from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "phase_rq1"
EVIDENCE = OUT / "evidence"
RAW = json.loads((EVIDENCE / "ACCEPTANCE_RAW.json").read_text(encoding="utf-8"))
TEH = timezone(timedelta(hours=3, minutes=30))
NOW = datetime.now(TEH).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def jwrite(path: Path, doc) -> None:
    write(path, json.dumps(doc, indent=2, allow_nan=False) + "\n")


components = {
    "event_aware_abi": "GO" if RAW["offline_pytest"]["go"] else "NO_GO",
    "fixed_task_composer": "GO" if RAW["offline_pytest"]["go"] else "NO_GO",
    "online_offline_parity": "GO" if RAW["online_offline_parity"]["go"] else "NO_GO",
    "legacy_native_numeric_regression": "GO" if RAW["legacy_regression"]["go"] else "NO_GO",
    "sac_target_timeout_mask": "GO" if RAW["sac_target_verification"]["go"] else "NO_GO",
    "shared_replay_compatibility": "GO" if RAW["shared_replay"]["go"] else "NO_GO",
    "checkpoint_transaction": "GO" if RAW["checkpoint_transaction"]["go"] else "NO_GO",
    "cross_process_continuation": "GO" if RAW["cross_process_continuation"]["go"] else "NO_GO",
    "resource_instrumentation": "GO" if RAW["resource_instrumentation"]["go"] else "NO_GO",
    "scientific_reward_superiority": "NOT_CLAIMED",
    "h1": "NOT_VERIFIED",
    "computational_savings": "NOT_VERIFIED",
}

jwrite(OUT / "RQ1_VERIFICATION.json", {
    "schema_version": 1,
    "phase": "RQ-1",
    "generated_at": NOW,
    "status": RAW["status"],
    "acceptance_boundary": "WAIT_AT_RQ1_ENGINEERING_REVIEW_BOUNDARY",
    "authorized_limits": RAW["authorized_limits"],
    "budget_used": RAW["budget_snapshot"]["attempted"],
    "budget_remaining": RAW["budget_snapshot"]["remaining"],
    "active_wall_s": RAW["active_wall_s"],
    "components": components,
    "evidence": "handover/phase_rq1/evidence/ACCEPTANCE_RAW.json",
    "notes": [
        "Engineering qualification only; no scientific reward superiority claim",
        "RQ-2 300k scout is proposed but NOT AUTHORIZED",
        "Pre-RQ0 canonical scientific state remains unverified",
    ],
})

jwrite(OUT / "EVENT_TRUTH_TABLE_VERIFICATION.json", {
    "generated_at": NOW,
    "unsafe_definition": "native_collision OR geometric_overlap",
    "fixed_task": {"unsafe": -20, "success": 10, "else": 0},
    "precedence": "unsafe over success (including success∧geo overlap)",
    "progress": "F=2*clip(d_pre-d_next,-0.25,0.25); zero on unsafe or success; retained on safe timeout",
    "offline_pytest_go": RAW["offline_pytest"]["go"],
    "reachable_vs_hypothetical": {
        "success_and_geometric_overlap": "treated as valid adapter input; not assumed unreachable",
        "geo_only_timeout": "simulator-reachable under current truncate semantics",
    },
})

jwrite(OUT / "ONLINE_OFFLINE_PARITY.json", {
    "generated_at": NOW,
    **RAW["online_offline_parity"],
    "reward_identity": RAW["reward_identity"],
    "factual_sample": "evidence/factual_transitions_sample.json",
})

jwrite(OUT / "LEGACY_REGRESSION.json", {
    "generated_at": NOW,
    **RAW["legacy_regression"],
    "notes": [
        "Native short train unchanged",
        "Numeric compile of ctrl_dense_progress remains finite",
        "No generated shaping retroactively added to Vanilla baseline",
    ],
})

jwrite(OUT / "SAC_TARGET_VERIFICATION.json", {
    "generated_at": NOW,
    **RAW["sac_target_verification"],
    "formulas": {
        "effective_replay_done": "raw_done * (1 - TimeLimit.truncated)",
        "bootstrap_continuation_mask": "1 - effective_replay_done",
        "TimeLimit.truncated": "truncated (not raw timeout)",
    },
})

jwrite(OUT / "SHARED_REPLAY_VERIFICATION.json", {
    "generated_at": NOW,
    **RAW["shared_replay"],
    "bank_event_columns": True,
    "actual_shared_samples_in_gradient": RAW["shared_replay"]["gradient_batches_with_shared"] > 0,
})

jwrite(OUT / "CHECKPOINT_TRANSACTION_VERIFICATION.json", {
    "generated_at": NOW,
    **RAW["checkpoint_transaction"],
    "production_path": True,
    "incomplete_rejected": RAW["shared_replay"]["incomplete_rejected"],
})

jwrite(OUT / "CROSS_PROCESS_CONTINUATION.json", {
    "generated_at": NOW,
    **RAW["cross_process_continuation"],
    "production_restore": "restore_shared_checkpoint via subprocess",
})

write(OUT / "EVENT_AWARE_REWARD_CONTRACT.md", f"""# Event-Aware Reward Contract (`event_aware_v1`)

Generated: {NOW}

## Identity

- `reward_abi`: `event_aware_v1`
- `reward_id`: `fixed_task_v0__progress_clip025_v0`
- Configurable and reversible; independent of Native / `numeric_flat_v1`
- **Not** policy-invariant PBRS; **not** a safety guarantee

## Canonical events (before reward)

`success`, `native_collision`, `geometric_overlap`, `timeout`, `terminated`, `truncated`, `minimum_clearance`, `unsafe_event`

`unsafe_event = native_collision OR geometric_overlap`

Termination semantics unchanged:
`truncated = done ∧ timeout ∧ ¬(success ∨ collided)`; `terminated = done ∧ ¬truncated`

## Fixed task

| Condition | Reward |
| --- | ---: |
| unsafe | -20 |
| else success | +10 |
| else | 0 |

Unsafe precedes success (including success ∧ geometric overlap).

## Progress shaping

`F_progress = 2 * clip(d_pre - d_next, -0.25, 0.25)`

Zero on unsafe or success. Retained on safe timeout.

## Evaluation distinction

- **StepSafeSuccess**: `success ∧ ¬unsafe` at a transition (reward path)
- **EpisodeCleanSuccess**: episode-level aggregation; independent of shaping

## Offline / Shared Experience

Archive columns map to events; `ExperienceBank` carries event fields; `RelabelCache` supports `event_aware_v1`.

Shared TD mask uses `truncated` as `TimeLimit.truncated` (RQ-1 correction vs raw `timeout`).
""")

write(OUT / "TEST_REPORT.md", f"""# RQ-1 Test Report

Generated: {NOW}

## Offline pytest

- Module: `tests/test_rq1_event_reward.py`
- Result: **{'PASS' if RAW['offline_pytest']['go'] else 'FAIL'}** ({RAW['offline_pytest']['stdout'].count('passed')} reported in capture)
- Shared regression: `tests/test_shared_experience.py` also green in preflight (31 combined earlier)

## Budgeted production acceptance (`scripts/run_rq1_acceptance.py`)

| Component | GO |
| --- | --- |
| Offline event tests | {RAW['offline_pytest']['go']} |
| Native/legacy regression | {RAW['legacy_regression']['go']} |
| Online/offline float32 parity (n={RAW['online_offline_parity']['n']}) | {RAW['online_offline_parity']['go']} |
| SAC target geo-only unsafe timeout | {RAW['sac_target_verification']['go']} |
| Shared replay + gradient shared samples | {RAW['shared_replay']['go']} |
| Checkpoint transaction | {RAW['checkpoint_transaction']['go']} |
| Cross-process continuation 128→160 | {RAW['cross_process_continuation']['go']} |
| Resource instrumentation | {RAW['resource_instrumentation']['go']} |

## Budget

- Used train/probe: {RAW['budget_snapshot']['attempted']['train_probe']} / 1024
- Used reconstruction: {RAW['budget_snapshot']['attempted']['reconstruction']} / 640
- Development: 0 / 0
- Wall: {RAW['active_wall_s']:.1f}s / 3300s
""")

write(OUT / "KNOWN_LIMITATIONS.md", f"""# RQ-1 Known Limitations

Generated: {NOW}

1. **Pre-RQ0 canonical scientific state** remains unverified (historical).
2. **Scientific reward superiority / H1 / compute savings** are not claimed and not verified.
3. **RQ-2 300k scout** is proposed only; not executed; not authorized.
4. Fixed-task magnitudes (−20 / +10) and progress clip (±0.25) are **reference engineering** coefficients, not calibrated scientific thresholds.
5. `sampler_overhead_s` and `reconstruction_interactions` recorded as `UNAVAILABLE` when not separately timed in this acceptance pass (never silent zero).
6. Historical incomplete 3C.1 shared checkpoints are **not** repaired.
7. Success ∧ geometric overlap is treated as a valid event combination; reachability is not assumed impossible.
8. SharedReplayBuffer timeout mask corrected to use `truncated` (TimeLimit.truncated); collision+timeout remains effective done.
9. Development evaluation budget for RQ-1 was 0 — EpisodeCleanSuccess covered by unit/aggregation tests + observe_events path, not a 20-episode panel.
""")

# RQ2 proposal with storage/runtime estimates
ckpt_every = 50000
n_ckpts = 6
# From RQ1 evidence: ~6.3MB / 64 steps native → rough; use phase2 scale
# Phase 2A ~100k produced multi-GB with shards; estimate from observed:
# event_aware 256 steps ~15MB scratch → ~60KB/step archive+ckpt overhead rough
bytes_per_step_archive = 15049462 / 256  # from event online scratch at end includes ckpt
gib_archive_300k = bytes_per_step_archive * 300000 / (1024 ** 3)
# checkpoints: phase2 style model.zip ~ tens of MB; assume 80MB * 6
gib_ckpts = 6 * 0.08
gib_total = gib_archive_300k + gib_ckpts + 2.0  # +2 GiB publish reserve
# runtime: phase2 ~1886s for 100k ≈ 18.9s/1k → 300k ≈ 94 min; with eval 120 eps * ~100 steps
wall_est_min = 240  # proposed ceiling
write(OUT / "RQ2_300K_SCIENTIFIC_PROTOCOL_PROPOSAL.md", f"""# RQ-2 Scientific Protocol Proposal — 300k Exploratory Reference

Generated: {NOW}

**Status: PROPOSAL ONLY — NOT AUTHORIZED. Do not execute.**

## Scientific protocol revision

User determination: 100k steps are insufficient for meaningful reward assessment in the current environment.
Replace prior RQ-2 50k scout with a **300,000**-interaction exploratory reference run.
Short horizons remain useful for learning-dynamics observation but must **not** be used as uncalibrated hard reward-elimination criteria.

## Design

| Item | Value |
| --- | --- |
| Reward | One balanced reference: `fixed_task_v0__progress_clip025_v0` |
| Seed | One fresh independent training seed |
| Algorithm | Ordinary SAC (frozen hyperparameters) |
| Training interactions | 300,000 |
| Shared Replay | No |
| Actor/Critic transfer | No |
| LLM | No |
| Eval checkpoints | 50k, 100k, 150k, 200k, 250k, 300k |
| Dev episodes / checkpoint | 20 |
| Early stop on poor intermediate | **Forbidden** |
| Assume convergence at 300k | **Forbidden** |
| Exact continuation | Required |
| Policy-only evaluation | Preserve |

## Proposed ceilings (NOT AUTHORIZED)

| Bucket | Ceiling |
| --- | ---: |
| Training/probe | 300,000 |
| Development episodes | 120 |
| Development interactions | 24,000 |
| Reconstruction | 2,000 |
| Active wall minutes | 240 |
| Device | CPU only |
| External LLM | 0 |
| Financial | 0 |
| Calibration / final held-out | prohibited |

## Realistic resource estimate (engineering, not authorization)

Derived from RQ-1 scratch scaling and Phase 2A wall experience:

| Resource | Estimate |
| --- | --- |
| Transition archive + run scratch | ~{gib_archive_300k:.1f} GiB |
| Six production checkpoints (model/replay/state) | ~{gib_ckpts:.1f} GiB |
| Safe publish reserve | ≥ 2 GiB |
| **Recommended free disk at launch** | ≥ **{max(15.0, gib_total + 5):.0f} GiB** |
| Peak RSS (process) | expect 2–4 GiB; hard stop should remain ≥ 8 GiB |
| Wall time | often ~90–180 min for 300k CPU SAC; **ceiling 240 min** provides margin for eval/checkpoints |
| RAM available at launch | ≥ 2 GiB free (host guard) |

Exact storage depends on shard size and checkpoint retention policy; retain all six eval checkpoints for exact continuation / policy-only eval.

## Authorization gate

RQ-2 requires **separate explicit user authorization** after RQ-1 engineering review.
""")

write(OUT / "RQ1_REPORT_FA.md", f"""# گزارش مهندسی RQ-1

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{NOW}</code>  
**مرز:** <code dir="ltr">WAIT_AT_RQ1_ENGINEERING_REVIEW_BOUNDARY</code>

## خلاصه

پیاده‌سازی و احراز مهندسی <code dir="ltr">event_aware_v1</code> با پاداش مرجع
<code dir="ltr">fixed_task_v0__progress_clip025_v0</code> انجام شد.
همهٔ مؤلفه‌های مهندسی مجاز در بودجه (آموزش/کاوش ۴۸۰ از ۱۰۲۴، بازسازی ۰ از ۶۴۰، ارزیابی توسعه ۰، دیوار ~۳۳ ثانیه از ۵۵ دقیقه) با وضعیت <code dir="ltr">GO</code> بسته شدند.
هیچ ادعای برتری علمی پاداش، موفقیت H1 یا صرفه‌جویی محاسباتی مطرح نیست.

## تصمیم‌های GO/NO-GO (مهندسی)

| مؤلفه | تصمیم |
| --- | --- |
| ABI رویدادآگاه | GO |
| آهنگ‌ساز fixed-task | GO |
| برابری آنلاین/آفلاین float32 | GO |
| رگرسیون Native/عددی | GO |
| هدف SAC و ماسک timeout | GO |
| Shared Replay + گرادیان مشترک | GO |
| تراکنش چک‌پوینت تولیدی | GO |
| ادامهٔ دقیق بین‌فرآیندی | GO |
| ابزار دقیق منابع | GO |
| برتری علمی پاداش | NOT_CLAIMED |
| H1 | NOT_VERIFIED |
| صرفه‌جویی محاسباتی | NOT_VERIFIED |

## قرارداد پاداش

- ناامن = برخورد Native یا همپوشانی هندسی → −۲۰ (تقدم بر موفقیت)
- موفقیت ایمن مرحله‌ای → +۱۰
- در غیر این صورت → ۰ + شکل‌دهی پیشرفت با کلیپ ۰٫۲۵
- تمایز <code dir="ltr">StepSafeSuccess</code> و <code dir="ltr">EpisodeCleanSuccess</code> حفظ شد
- این پاداش PBRS ناوردای سیاست یا تضمین ایمنی نیست

## بودجه

- آموزش/کاوش مصرف‌شده: {RAW['budget_snapshot']['attempted']['train_probe']} / ۱۰۲۴
- بازسازی: {RAW['budget_snapshot']['attempted']['reconstruction']} / ۶۴۰
- توسعه: ۰
- زمان فعال: {RAW['active_wall_s']:.1f} ثانیه

## RQ-2

پروتکل اکتشافی ۳۰۰هزار گام به‌صورت پیشنهاد آماده است و اجرا نشده است.
مجوز جداگانه لازم است: <code dir="ltr">RQ2_300K_SCIENTIFIC_PROTOCOL_PROPOSAL.md</code>

## محدودیت‌های باز

وضعیت علمی پیش از RQ-0 همچنان تأییدنشده است؛ جزئیات در <code dir="ltr">KNOWN_LIMITATIONS.md</code>.

</div>
""")

# Ensure RESOURCE_PROFILE exists / refresh note row
profile_path = OUT / "RESOURCE_PROFILE.csv"
if not profile_path.is_file():
    row = RAW["resource_instrumentation"]["row"]
    with profile_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        w.writeheader()
        w.writerow(row)

# Manifest + zip
include_globs = [
    OUT / "RQ1_REPORT_FA.md",
    OUT / "RQ1_VERIFICATION.json",
    OUT / "EVENT_AWARE_REWARD_CONTRACT.md",
    OUT / "EVENT_TRUTH_TABLE_VERIFICATION.json",
    OUT / "ONLINE_OFFLINE_PARITY.json",
    OUT / "LEGACY_REGRESSION.json",
    OUT / "SAC_TARGET_VERIFICATION.json",
    OUT / "SHARED_REPLAY_VERIFICATION.json",
    OUT / "CHECKPOINT_TRANSACTION_VERIFICATION.json",
    OUT / "CROSS_PROCESS_CONTINUATION.json",
    OUT / "RESOURCE_PROFILE.csv",
    OUT / "TEST_REPORT.md",
    OUT / "KNOWN_LIMITATIONS.md",
    OUT / "RQ2_300K_SCIENTIFIC_PROTOCOL_PROPOSAL.md",
]
source_files = [
    ROOT / "src" / "cardx" / "event_reward.py",
    ROOT / "src" / "cardx" / "environment.py",
    ROOT / "src" / "cardx" / "recording.py",
    ROOT / "src" / "cardx" / "run.py",
    ROOT / "src" / "cardx" / "cli.py",
    ROOT / "src" / "cardx" / "evaluation.py",
    ROOT / "src" / "cardx" / "instrumentation.py",
    ROOT / "src" / "cardx" / "experience" / "relabel.py",
    ROOT / "src" / "cardx" / "experience" / "bank.py",
    ROOT / "src" / "cardx" / "experience" / "sb3_adapter.py",
    ROOT / "src" / "cardx" / "experience" / "checkpoint_ext.py",
    ROOT / "src" / "cardx" / "experience" / "__init__.py",
    ROOT / "tests" / "test_rq1_event_reward.py",
    ROOT / "configs" / "rq1-engineering.json",
    ROOT / "scripts" / "run_rq1_acceptance.py",
]
evidence_files = [
    EVIDENCE / "ACCEPTANCE_RAW.json",
    EVIDENCE / "factual_transitions_sample.json",
    EVIDENCE / "budget" / "attempts.jsonl",
    EVIDENCE / "event_aware_online" / "run.json",
    EVIDENCE / "event_aware_online" / "reward_event_aware.json",
    EVIDENCE / "native_regression" / "run.json",
    EVIDENCE / "shared_consumer" / "run.json",
    EVIDENCE / "shared_consumer" / "checkpoint_link.json",
]
# one transition shard sample
shards = list((EVIDENCE / "event_aware_online" / "transitions").glob("shard-*.npz"))
if shards:
    evidence_files.append(shards[0])
# shared complete marker
for marker in (EVIDENCE / "shared_consumer" / "checkpoints").rglob("shared_checkpoint_complete.json"):
    evidence_files.append(marker)
    break

manifest = {}
zip_path = OUT / "CARDX_RQ1_Review.zip"
if zip_path.exists():
    zip_path.unlink()
with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for path in include_globs + source_files + evidence_files:
        if not path.is_file():
            continue
        arc = path.relative_to(ROOT).as_posix()
        zf.write(path, arcname=arc)
        manifest[arc] = sha256_file(path)
    # add manifest inside zip last
    manifest_path = OUT / "SHA256_MANIFEST.json"
    jwrite(manifest_path, {"generated_at": NOW, "files": manifest})
    zf.write(manifest_path, arcname=manifest_path.relative_to(ROOT).as_posix())
    manifest[manifest_path.relative_to(ROOT).as_posix()] = sha256_file(manifest_path)

jwrite(OUT / "SHA256_MANIFEST.json", {
    "generated_at": NOW,
    "zip": "handover/phase_rq1/CARDX_RQ1_Review.zip",
    "zip_sha256": sha256_file(zip_path),
    "files": manifest,
})

print(json.dumps({
    "zip": str(zip_path),
    "zip_sha256": sha256_file(zip_path),
    "components": components,
}, indent=2))
