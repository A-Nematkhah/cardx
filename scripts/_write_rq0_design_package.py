"""One-shot writer for RQ-0 design package (not part of runtime)."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "phase_rq0_design"
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "tables").mkdir(exist_ok=True)
TZ = timezone(timedelta(hours=3, minutes=30))
NOW = datetime.now(TZ).isoformat()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text, encoding="utf-8")


FILES = [
    "src/cardx/environment.py",
    "src/cardx/safety.py",
    "src/cardx/reward.py",
    "src/cardx/transitions.py",
    "src/cardx/recording.py",
    "src/cardx/checkpoint.py",
    "src/cardx/learner.py",
    "src/cardx/evaluation.py",
    "src/cardx/run.py",
    "src/cardx/discovery.py",
    "src/cardx/experience/bank.py",
    "src/cardx/experience/relabel.py",
    "src/cardx/experience/sampler.py",
    "src/cardx/experience/sb3_adapter.py",
    "src/cardx/experience/checkpoint_ext.py",
    "scripts/run_phase3c1_pilot.py",
]


def main() -> None:
    idents = []
    for f in FILES:
        p = ROOT / f
        idents.append(
            {
                "path": f,
                "bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
        )
    write(OUT / "SOURCE_IDENTITIES.json", json.dumps({"generated_at": NOW, "files": idents}, indent=2))

    truth = [
        ("normal_transition", 0, 0, 0, 0, 0, 0, 0, 1, "else→0", "0", "F_progress if any"),
        ("success_without_unsafe", 1, 0, 0, 0, 1, 0, 0, 1, "success_clean→+10", "+10", "0 (protected)"),
        ("native_collision_without_geo", 0, 1, 0, 0, 1, 0, 1, 1, "unsafe precedence→-20", "-20", "0 (protected)"),
        ("geo_overlap_without_native", 0, 0, 1, 0, 0, 0, 1, 1, "unsafe even if non-terminal→-20", "-20", "0 (protected)"),
        ("both_collision_flags", 0, 1, 1, 0, 1, 0, 1, 1, "unsafe→-20", "-20", "0 (protected)"),
        (
            "timeout_without_unsafe",
            0,
            0,
            0,
            1,
            0,
            1,
            0,
            1,
            "admin truncate; else→0",
            "0",
            "F_progress (not protected by default proposal)",
        ),
        (
            "timeout_with_native_collision",
            0,
            1,
            0,
            1,
            0,
            0,
            1,
            0,
            "INVALID under current env split: truncated requires timeout and not success/collided",
            "n/a",
            "n/a",
        ),
        (
            "timeout_with_geo_only",
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            1,
            "TENSION: truncate uses info[collided] only; geo-only may truncate while unsafe_event true",
            "design must unify fixed vs truncate",
            "design must unify",
        ),
        ("success_with_unsafe", 1, 1, 0, 0, 1, 0, 1, 1, "unsafe precedence over success→-20", "-20", "0 (protected)"),
        (
            "success_with_timeout_flags",
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            "INVALID under current env: truncated requires timeout and NOT success",
            "n/a",
            "n/a",
        ),
        (
            "terminated_and_truncated_both",
            0,
            0,
            0,
            1,
            1,
            1,
            0,
            0,
            "INVALID: mutually exclusive in Gymnasium split",
            "n/a",
            "n/a",
        ),
        (
            "unsafe_nonterminal_repeated",
            0,
            0,
            1,
            0,
            0,
            0,
            1,
            1,
            "allowed if dynamics continue; each unsafe step -20",
            "-20/step",
            "0",
        ),
    ]
    with (OUT / "EVENT_TRUTH_TABLE.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "case",
                "success",
                "native_collision",
                "geometric_overlap",
                "timeout",
                "terminated",
                "truncated",
                "unsafe_event",
                "valid_under_current_env",
                "notes",
                "proposed_fixed_task",
                "proposed_shaping",
            ],
        )
        w.writeheader()
        for row in truth:
            w.writerow(
                {
                    "case": row[0],
                    "success": row[1],
                    "native_collision": row[2],
                    "geometric_overlap": row[3],
                    "timeout": row[4],
                    "terminated": row[5],
                    "truncated": row[6],
                    "unsafe_event": row[7],
                    "valid_under_current_env": row[8],
                    "notes": row[9],
                    "proposed_fixed_task": row[10],
                    "proposed_shaping": row[11],
                }
            )

    # Ensure offline cases table exists (may already be written)
    cases = OUT / "tables" / "OFFLINE_PROPOSED_REWARD_CASES.csv"
    if not cases.exists():
        write(cases, "note\nmissing; regenerate offline analysis\n")

    h = {d["path"]: d["sha256"] for d in idents}

    write(
        OUT / "RQ0_SOURCE_AND_CONTRACT_AUDIT.md",
        f"""# RQ-0 Source and Contract Audit

Generated: {NOW}
Mode: **read-only**. No executable modifications.

## Verified observations (current tree)

| Path | Role | Key symbols / lines | sha256 |
| --- | --- | --- | --- |
| `src/cardx/environment.py` | SACEnvironment.step | L50–63: sim step → optional `reward_fn` **replaces** Native → update `previous_obs` → derive truncated → optional `cardx_event_v1` | `{h['src/cardx/environment.py']}` |
| `src/cardx/safety.py` | event helpers | `clearance` L8–10; `event_before` L16–19; `observe_event` L22–29 (`unsafe_event = native_collision OR post_clearance<0`) | `{h['src/cardx/safety.py']}` |
| `src/cardx/reward.py` | flat numeric ABI | `compile_numeric_reward`; `(pre_obs, action, obs)` only | `{h['src/cardx/reward.py']}` |
| `src/cardx/transitions.py` | archive schema | `SCHEMA` L22–41 includes success/timeout/sim_collision/geometric_overlap/terminated/truncated/minimum_clearance | `{h['src/cardx/transitions.py']}` |
| `src/cardx/recording.py` | TrainingObserver + publish | Observer L18–35 records factual flags; `publish_checkpoint` L39–53 **no** shared sidecar | `{h['src/cardx/recording.py']}` |
| `src/cardx/checkpoint.py` | PilotEnvironment | L118–148 wraps SACEnvironment; save/restore pilot bundles | `{h['src/cardx/checkpoint.py']}` |
| `src/cardx/learner.py` | SAC factory | no sidecar publication hook | `{h['src/cardx/learner.py']}` |
| `src/cardx/evaluation.py` | development eval | factual outcomes / diagnostics | `{h['src/cardx/evaluation.py']}` |
| `src/cardx/run.py` | production runner | numeric/native modes; `publish_checkpoint` | `{h['src/cardx/run.py']}` |
| `src/cardx/discovery.py` | Vanilla discovery loop | separate from event-aware proposal | `{h['src/cardx/discovery.py']}` |
| `src/cardx/experience/*` | bank/relabel/sampler/adapter/sidecar | MixedSampler; RelabelCache flat-only today; `publish_shared_sidecar` exists | see SOURCE_IDENTITIES.json |
| `scripts/run_phase3c1_pilot.py` | scientific pilot | `publish_checkpoint` only | `{h['scripts/run_phase3c1_pilot.py']}` |

## Event timing gap (verified)

In `SACEnvironment.step`:

1. `event_before` only if `observe_events` (default **False**, L34).
2. Simulator step yields Native reward/`info`.
3. If `reward_fn`: replace reward at **L57–58** — **before** `cardx_event_v1`.
4. Truncation L60 uses Native `collided`, not geometric overlap.
5. `observe_event` only if `before is not None` (L61–62).

**Smallest future change:** build canonical events from `info` + `clearance(sim)` **before** event-aware reward evaluation; reuse the same dict for recording and offline relabel.

## Archive representability (verified)

`transitions.SCHEMA` already stores proposed events (`sim_collision` ↔ native_collision). Extras in `cardx_event_v1` (`pre_clearance_m`, timeout-with-pre_*) are not archive columns.

## Preserved behaviors

- Terminal observation recorded before DummyVecEnv auto-reset (TrainingObserver).
- SB3 timeout bootstrap via terminated/truncated split.
- Native and legacy numeric modes remain separate.
""",
    )

    write(
        OUT / "EVENT_AWARE_ABI_DESIGN.md",
        f"""# Event-Aware Reward ABI Design (Proposal)

Generated: {NOW}
Status: **PROPOSAL ONLY — not implemented**.

## Version

`reward_abi = event_aware_v1`

## Signature

```text
compute_reward(pre_obs, action, next_obs, events) -> float | (float, components)

events:
  success, native_collision, geometric_overlap, timeout,
  terminated, truncated, minimum_clearance:float,
  unsafe_event: bool  # native_collision OR geometric_overlap
```

Events are transition reward inputs only — not policy observation channels.

## Online factual sources

| Field | Source |
| --- | --- |
| success | `info["success"]` |
| native_collision | `info["collided"]` |
| geometric_overlap | `clearance(sim) < 0` |
| timeout | `info["timeout"]` |
| minimum_clearance | `clearance(sim)` |
| truncated | current: `done and timeout and not (success or collided)` |
| terminated | `done and not truncated` |
| unsafe_event | `native_collision OR geometric_overlap` |

## Validation / precedence

1. Reject `terminated and truncated`.
2. Reject `truncated` unless `timeout`.
3. `success and unsafe`: valid; fixed-task uses unsafe precedence (−20).
4. Geo-only + timeout truncate tension must be frozen in RQ-1 without changing dynamics.
5. Unsafe need not terminate the episode.

## Offline / Shared Experience

Map archive columns → events; extend RelabelCache; Native stays non-relabelable; keep `numeric_flat_v1`.
""",
    )

    write(
        OUT / "FIXED_TASK_REWARD_SPEC_PROPOSAL.md",
        f"""# Fixed-Task Reward Spec Proposal

Generated: {NOW}
Coefficients are **reference proposals**, not approved scientific thresholds.

## Composer

`R_total = R_fixed_task(events) + F_shaping(...)`

`R_fixed_task` lives outside generated shaping source.

```text
unsafe_event = native_collision OR geometric_overlap
if unsafe_event: return -20
if success: return +10
return 0
```

Protected transitions (`unsafe_event` or `success`): force `F_shaping = 0` so shaping cannot cancel ± terminals.

### Critique

- Strength: exposes success/collision to SAC; clear precedence.
- Risks: arbitrary magnitudes; repeated −20 on nonterminal overlap; truncate/geo mismatch.
- Does **not** guarantee safe policies or episode-level optimality.
- Remaining hacks: timeout after progress farming; oscillation outside overlap; exploiting geometry vs Native success if mis-wired (scout must use Native success for +10).

Modes preserved: `native`, `numeric_flat_v1`, new `event_aware_v1+fixed_task_v0` only as a new version.
""",
    )

    write(
        OUT / "OFFLINE_REWARD_INCENTIVE_ANALYSIS.md",
        f"""# Offline Reward Incentive Analysis (RQ-0)

Generated: {NOW}
No new simulator interactions. See `tables/OFFLINE_PROPOSED_REWARD_CASES.csv`.

## ONE recommended first reference

`fixed_task_v0__progress_clip025_v0`

- Fixed task: −20 unsafe / +10 clean success / 0 else.
- `F_progress = 2 * clip(d_t - d_next, -0.25, 0.25)` with `d=||obs[0:2]-obs[4:6]||`.
- Zero shaping on unsafe or success.
- Timeout/normal: shaping applies.

**Not PBRS.** Classical `γΦ(s′)-Φ(s)` invariance needs matching γ, terminal potentials, and truncation bootstrap consistency; clipping breaks invariance. Do not ship PBRS in the first scout.

## Synthetic totals (fixtures)

progress+0.1→0.2; success→10; collision→-20; geo→-20; success+unsafe→-20; safe timeout with +0.1 progress→0.2; move away 0.2→-0.4; large progress clipped→0.5.

## Relabelability

Phase 3C.1 archives can be relabeled from SCHEMA event fields. Native remains non-relabelable. Offline returns ≠ learnability proof.
""",
    )

    write(
        OUT / "CHECKPOINT_TRANSACTION_DESIGN.md",
        f"""# Unified Checkpoint Publication Design (Proposal)

Generated: {NOW}
Do not repair historical incomplete 3C.1 shared checkpoints.

## Gap

`recording.publish_checkpoint` does not call `publish_shared_sidecar`. Pilot/production shared runs can eval from `model.zip` but cannot exact-continue shared state.

## Proposed shared transaction

1. pending json with mode/abi/reward/bank digests  
2. `save_checkpoint`  
3. if shared: sidecar + sha256 + complete marker  
4. verify all artifacts  
5. update `checkpoint_link` only after success  
6. clear pending  

Ordinary Native/Vanilla skip shared artifacts. Recovery must reject incomplete shared pubs. Future RQ-1 tests: production runner + interruption + real cross-process continuation (**not executed now**).
""",
    )

    write(
        OUT / "RESOURCE_INSTRUMENTATION_DESIGN.md",
        f"""# Resource Instrumentation Design (Proposal)

Generated: {NOW}

Aggregate counters: bank_construction_s, relabel_s, cache_hits/misses, sampler_overhead_s, gradient_updates, env_interaction_s, checkpoint_publish_s, reconstruction, failed_attempts, peak_rss / peak_tree_rss, active_wall_s.

Rules: non-overlapping categories; missing ⇒ `UNAVAILABLE` never 0; measure overhead with a bounded calibration toggle in RQ-1.
""",
    )

    write(
        OUT / "RQ1_ENGINEERING_IMPLEMENTATION_PROPOSAL.md",
        f"""# RQ-1 Engineering Implementation Proposal

Generated: {NOW}
**NOT AUTHORIZED.**

Scope: event-aware ABI + fixed-task composer + one progress shaping; parity/truth-table tests; wire shared sidecar into production publish/recover; resource counters; Native/legacy regression.

| Bucket | Proposed | Alt if insufficient |
| --- | ---: | ---: |
| train_probe | 1024 | 2048 |
| development | 0 | 0 |
| reconstruction | 512 | 1024 |
| wall minutes | 45 | 60 |
| device | cpu | cpu |
| LLM / held-out | 0 / no | 0 / no |

Prefer 1024/512 first; stop and request alt if cross-process shared continuation cannot fit.
""",
    )

    write(
        OUT / "RQ2_SCIENTIFIC_SCOUT_PROPOSAL.md",
        f"""# RQ-2 Scientific Scout Proposal

Generated: {NOW}
**NOT AUTHORIZED.** Requires RQ-1 engineering GO.

Reward: `fixed_task_v0__progress_clip025_v0` only. Independent SAC; no donor; no transfer.

Budget: 1 seed; 50k train; eval 25k & 50k × 20 eps; development ≤8000; reconstruction 1000; wall 90m; CPU; LLM 0; no held-out.

Metrics: success, clean_success, unsafe, native collision, geo overlap, timeout, progress, clearance, path efficiency, component stats, costs, checkpoint integrity.

### Gate critique

Suggested ≥5/20 clean success and ≤4/20 unsafe are exploratory screens only. Recommend soft screen: clean_success≥5/20 **or** (success≥5/20 and unsafe≤8/20) + no contract defect + human review. No auto-extend to 100k. If promising, second scout adds clearance hinge under same fixed task.
""",
    )

    write(
        OUT / "REVISED_H1_EXPERIMENT_DESIGN.md",
        f"""# Revised H1 Experiment Design (Not Authorized)

Generated: {NOW}

Reuse discovery/qualification archives as donors when event/relabel compatible; charge donor once; amortize by K; require complete shared sidecars; never train on val/calibration/held-out.

Predeclare matched fresh steps, matched updates, matched total cost, and time-to-quality. Savings remain NOT_VERIFIED until those comparisons exist.
""",
    )

    auth = {
        "schema_version": 1,
        "generated_at": NOW,
        "proposed_project_state_next_action": "WAIT_AT_RQ0_DESIGN_REVIEW_BOUNDARY",
        "alters_canonical_state_now": False,
        "scientific_h1": "NOT_VERIFIED",
        "computational_savings": "NOT_VERIFIED",
        "requests": [
            {
                "id": "RQ-1",
                "title": "Event-aware ABI + fixed-task + checkpoint transaction + instrumentation",
                "authorized": False,
                "budget": {
                    "train_probe": 1024,
                    "development": 0,
                    "reconstruction": 512,
                    "wall_minutes": 45,
                    "device": "cpu",
                    "llm": 0,
                    "held_out": False,
                },
                "alternative_if_insufficient": {
                    "train_probe": 2048,
                    "reconstruction": 1024,
                    "wall_minutes": 60,
                },
            },
            {
                "id": "RQ-2",
                "title": "Standalone SAC scout fixed_task_v0__progress_clip025_v0",
                "authorized": False,
                "depends_on": "RQ-1 engineering GO",
                "budget": {
                    "train_probe": 50000,
                    "development": 8000,
                    "reconstruction": 1000,
                    "wall_minutes": 90,
                    "seeds": 1,
                    "device": "cpu",
                    "llm": 0,
                    "held_out": False,
                },
            },
        ],
        "explicitly_not_requested_now": [
            "Repeat Phase 3C.1",
            "H1 Shared Experience scientific block",
            "Actor/Critic transfer",
            "Phase 4",
            "Executable implementation in RQ-0",
        ],
    }
    write(OUT / "MINIMUM_AUTHORIZATION_REQUEST.json", json.dumps(auth, indent=2))

    write(
        OUT / "RQ0_REVIEW_REPORT_FA.md",
        f"""# گزارش بازبینی طراحی RQ-0

<div dir="rtl" lang="fa">

## مرز

فقط طراحی و بازرسی خواندنی. ABI، چک‌پوینت، آموزش و Phase 4 اجرا نشده‌اند. شناسهٔ پیشنهادی بعدی: <code dir="ltr">WAIT_AT_RQ0_DESIGN_REVIEW_BOUNDARY</code> (بدون تغییر خودسرانهٔ مجوز فاز در این گام).

## مشاهدات تأییدشده

- پاداش عددی Native را جایگزین می‌کند (<code dir="ltr">environment.py</code> L57–58).
- ساخت <code dir="ltr">cardx_event_v1</code> بعد از ارزیابی پاداش عددی است؛ برای ABI رویدادآگاه باید رویدادها قبل از پاداش ساخته شوند.
- آرشیو فعلی فیلدهای رویداد لازم را دارد؛ Native همچنان غیرقابل برچسب‌گذاری مجدد است.
- انتشار علمی 3C.1 فاقد sidecar اشتراکی کامل است.
- H1 و صرفه‌جویی محاسباتی <code dir="ltr">NOT_VERIFIED</code>.

## فرضیه در برابر مشاهده

انگیزه برخورد زودرس/اجتناب: فرضیه. دور شدن Safety B از هدف: مشاهدهٔ تشخیصی قبلی.

## پاداش مرجع پیشنهادی اول

<code dir="ltr">R_fixed_task + F_progress</code> با −۲۰ ناایمن، +۱۰ موفقیت تمیز، شکل‌دهی پیشرفت کلیپ‌شده؛ صفر شکل‌دهی روی موفقیت/ناایمن. PBRS نیست.

## مسائل باز فنی

- تنش truncate مبتنی بر <code dir="ltr">collided</code> با unsafe هندسی.
- تکرار −۲۰ در overlap غیرترمینال.
- کفایت بودجه RQ-1 برای ادامهٔ دقیق بین‌فرایندی.

## Upstream (سنجاق‌شده؛ بدون کپی)

PBRS (نظری)، Text2Reward، Eureka، LaRes، SD-KRE؛ MLREF بدون مخزن تأییدشده. مکانیسم‌های بالادستی الهام‌اند؛ قرارداد ثابت‌وظیفه+شکل‌دهی CARD-X پیشنهاد جدید است.

## درخواست مجوز

1. **RQ-1** مهندسی: 1024 / 0 / 512 / 45m (جایگزین 2048 / 1024 / 60m).
2. **RQ-2** خلبان: 50k پس از GO مهندسی.

</div>
""",
    )

    write(
        OUT / "README.md",
        f"""# RQ-0 Design Package

Generated: {NOW}

Read-only design review. Start: `RQ0_REVIEW_REPORT_FA.md`, `MINIMUM_AUTHORIZATION_REQUEST.json`.
""",
    )

    # Upstream note file
    write(
        OUT / "UPSTREAM_NOTES.md",
        f"""# Upstream notes for RQ-0 (no code copied)

Generated: {NOW}

| Work | Pin / status | Relevant mechanism vs CARD-X proposal |
| --- | --- | --- |
| PBRS (Ng et al. 1999) | paper in index; no repo | Policy invariance for `γΦ'−Φ`; clip progress ≠ PBRS |
| Text2Reward | `cardx_upstream/Text2Reward` @ e7f57efc... | LLM dense rewards; task success usually external |
| Eureka | `cardx_upstream/Eureka` @ 9eee4280... | Evolves reward code against task fitness |
| LaRes | `cardx_upstream/LaRes` @ ba7f452b... | Experience reuse + reward search utilities |
| SD-KRE | `cardx_upstream/SD-KRE` @ 8179ceb6... | Structural component decoupling of rewards |
| MLREF | no verified local repo | paper-level modular reuse only |

CARD-X fixed-task composer + event-aware ABI are **new proposals**, not ports.
""",
    )

    snap = OUT / "source_snapshots"
    snap.mkdir(exist_ok=True)
    for f in [
        "src/cardx/environment.py",
        "src/cardx/safety.py",
        "src/cardx/recording.py",
        "src/cardx/transitions.py",
        "src/cardx/experience/checkpoint_ext.py",
    ]:
        shutil.copy2(ROOT / f, snap / Path(f).name)

    files = [p for p in OUT.rglob("*") if p.is_file() and p.suffix != ".zip"]
    uniq = []
    seen = set()
    for p in files:
        rp = str(p.resolve())
        if rp in seen:
            continue
        seen.add(rp)
        uniq.append(p)
    manifest = {}
    for p in uniq:
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        manifest[rel] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size}
    write(OUT / "SHA256_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))
    uniq.append(OUT / "SHA256_MANIFEST.json")
    zp = OUT / "CARDX_RQ0_Design_Review.zip"
    if zp.exists():
        zp.unlink()
    with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        written = set()
        for p in uniq:
            if p.resolve() == zp.resolve():
                continue
            arc = str(p.relative_to(ROOT)).replace("\\", "/")
            if arc in written:
                continue
            written.add(arc)
            zf.write(p, arcname=arc)
    with zipfile.ZipFile(zp) as zf:
        names = zf.namelist()
        assert len(names) == len(set(names)), "duplicate zip entries"
    print(json.dumps({"zip": str(zp), "entries": len(names)}, indent=2))


if __name__ == "__main__":
    main()
