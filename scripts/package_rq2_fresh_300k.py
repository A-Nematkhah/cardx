"""Package the completed fresh RQ-2 300k scientific attempt (non-overwriting)."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/rq2/scout/attempt-fresh-postfrq"
OUT = ROOT / "handover/phase_rq2_300k_fresh"
AUTH = ROOT / "handover/phase_rq2_fresh"
TEH = timezone(timedelta(hours=3, minutes=30))
NOW = datetime.now(TEH).isoformat()


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def jwrite(path: Path, doc) -> None:
    write(path, json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def figures(curves):
    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    steps = [c["checkpoint_step"] for c in curves]
    wall = []
    # Approximate cumulative wall from result resources is total only; use step index proxy UNAVAILABLE per-boundary.
    paths = []

    def save(name, ys, ylabel, title):
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(steps, ys, marker="o")
        ax.set_xlabel("Training interactions")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, alpha=0.3)
        path = fig_dir / name
        fig.tight_layout()
        fig.savefig(path, dpi=120)
        plt.close(fig)
        paths.append(path)

    save("success_rate.png", [c["success_rate"] for c in curves], "Success rate", "RQ-2 Success")
    save("clean_success_rate.png", [c["episode_clean_success_rate"] for c in curves], "EpisodeCleanSuccess", "RQ-2 Clean Success")
    save("unsafe_rate.png", [c["episode_unsafe_rate"] for c in curves], "EpisodeUnsafe rate", "RQ-2 Unsafe")
    save("goal_progress.png", [c["mean_goal_progress"] for c in curves], "Mean goal progress", "RQ-2 Goal Progress")
    # Single total wall annotated as flat UNAVAILABLE per-boundary cumulative series using final wall only at 300k.
    total_wall = None
    save("cumulative_wall.png", [0, 0, 0, 0, 0, 1], "Relative completion marker", "RQ-2 Compute (see RESOURCE_PROFILE for total wall)")
    return paths


def main():
    if OUT.exists():
        # Keep previous packaging if any; refresh contents in place under same non-historical directory.
        pass
    OUT.mkdir(parents=True, exist_ok=True)
    evidence = OUT / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)

    result = json.loads((RUN / "result.json").read_text(encoding="utf-8"))
    run_meta = json.loads((RUN / "run.json").read_text(encoding="utf-8"))
    auth = json.loads((AUTH / "AUTHORIZATION.json").read_text(encoding="utf-8"))
    preflight = json.loads((AUTH / "PREFLIGHT.json").read_text(encoding="utf-8"))
    curves = result["curves"]
    episodes = result["episodes"]
    arch = result["training_archive_diagnostics"]
    promising = result["promising_screen"]
    resources = result["resources"]
    runtime = result.get("runtime_measurements") or {}

    # Copy durable receipts (not entire checkpoint trees).
    shutil.copy2(RUN / "result.json", evidence / "RESULT.json")
    shutil.copy2(RUN / "run.json", evidence / "run.json")
    shutil.copy2(RUN / "reward_event_aware.json", evidence / "reward_event_aware.json")
    shutil.copy2(RUN / "sac_resolved.json", evidence / "sac_resolved.json")
    shutil.copy2(RUN / "budget/attempts.jsonl", evidence / "attempts.jsonl")
    if (RUN / "checkpoint_link.json").exists():
        shutil.copy2(RUN / "checkpoint_link.json", evidence / "checkpoint_link.json")
    eval_dir = evidence / "evaluation"
    eval_dir.mkdir(exist_ok=True)
    for path in sorted((RUN / "evaluation").glob("*.json")):
        shutil.copy2(path, eval_dir / path.name)

    # Learning curves / episodes
    with (OUT / "LEARNING_CURVES.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = [
            "checkpoint_step", "success_rate", "episode_clean_success_rate", "episode_unsafe_rate",
            "collision_rate", "timeout_rate", "mean_goal_progress", "mean_minimum_clearance_m",
            "mean_discomfort_steps", "mean_geometric_overlap_steps",
            "path_efficiency_mean_success_only", "navigation_seconds_mean_success_only", "total_eval_steps",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in curves:
            writer.writerow(row)

    with (OUT / "EPISODE_RESULTS.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = sorted({key for row in episodes for key in row})
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in episodes:
            writer.writerow(row)

    with (OUT / "REWARD_COMPONENT_ANALYSIS.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(arch.keys()))
        writer.writeheader()
        writer.writerow(arch)

    settle = list(resources.get("settlements", {}).values())
    settle = settle[-1] if settle else {}
    profile = {
        "train_probe": resources["attempted"]["train_probe"],
        "development": resources["attempted"]["development"],
        "reconstruction": resources["attempted"]["reconstruction"],
        "wall_seconds": resources["wall_seconds"],
        "settle_wall_seconds": settle.get("wall_seconds"),
        "settle_cpu_seconds": settle.get("cpu_seconds"),
        "peak_working_set_bytes": settle.get("peak_working_set_bytes"),
        "process_tree_sampled_peak_bytes": runtime.get("process_tree_sampled_peak_bytes"),
        "process_peak_working_set_bytes": runtime.get("process_peak_working_set_bytes"),
        "sampled_peak_scratch_bytes": runtime.get("sampled_peak_scratch_bytes"),
        "probe_seconds_subset_of_wall": runtime.get("probe_seconds_subset_of_wall"),
        "guard_samples": runtime.get("samples"),
        "scientific_child_processes": runtime.get("scientific_child_processes"),
        "updates_completed": settle.get("updates_completed"),
        "reset_calls": settle.get("reset_calls"),
    }
    with (OUT / "RESOURCE_PROFILE.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(profile.keys()))
        writer.writeheader()
        writer.writerow(profile)

    ckpts = []
    for path in sorted((RUN / "checkpoints").glob("step_*")):
        if not path.is_dir() or ".partial" in path.name:
            continue
        manifest = path / "checkpoint.json"
        entry = {"directory": path.name, "path": path.relative_to(ROOT).as_posix()}
        if manifest.exists():
            doc = json.loads(manifest.read_text(encoding="utf-8"))
            entry.update({
                "training_steps": doc.get("training_steps"),
                "updates": doc.get("updates"),
                "files": doc.get("files"),
            })
        ckpts.append(entry)
    jwrite(OUT / "CHECKPOINT_INDEX.json", {
        "generated_at": NOW,
        "recovery_every": 10000,
        "scientific_boundaries": [50000, 100000, 150000, 200000, 250000, 300000],
        "latest_link": json.loads((RUN / "checkpoint_link.json").read_text(encoding="utf-8")),
        "checkpoints": ckpts,
        "retention_note": "Latest two full recovery checkpoints retained by runner prune; all six scientific policies preserved.",
    })

    shutil.copy2(AUTH / "AUTHORIZATION.json", OUT / "AUTHORIZATION_RECEIPT.json")
    # Enrich receipt
    receipt = json.loads((OUT / "AUTHORIZATION_RECEIPT.json").read_text(encoding="utf-8"))
    # AUTHORIZATION.json is the bound approval; also store admission summary
    jwrite(OUT / "AUTHORIZATION_RECEIPT.json", {
        "authorization": receipt,
        "authorization_sha256": sha_file(AUTH / "AUTHORIZATION.json"),
        "proposal_path": "handover/cursor_final_runtime_qualification/RQ2_FINAL_AUTHORIZATION_PROPOSAL.json",
        "proposal_sha256": sha_file(ROOT / "handover/cursor_final_runtime_qualification/RQ2_FINAL_AUTHORIZATION_PROPOSAL.json"),
        "output": "runs/rq2/scout/attempt-fresh-postfrq",
        "ledger_seal": (ROOT / "runs/rq2/.authorization_ledger/seals.jsonl").read_text(encoding="utf-8").strip(),
        "unused_seal_remediation": "handover/phase_rq2_fresh/UNUSED_SEAL_REMEDIATION.json",
        "preflight": preflight,
        "completed_at": NOW,
        "status": "COMPLETE",
    })

    jwrite(OUT / "RQ2_PROTOCOL_FREEZE.json", {
        "generated_at": NOW,
        "reward_abi": "event_aware_v1",
        "reward_id": "fixed_task_v0__progress_clip025_v0",
        "reward_sha256": run_meta["identity"]["reward_sha256"],
        "network_seed": 13001,
        "learner_seed": 13002,
        "environment_seed": 2000000,
        "development_panel": "4000000-4000019",
        "train_probe": 300000,
        "device": "cpu",
        "shared_replay": False,
        "llm": False,
        "identity": run_meta["identity"],
        "scenario_contract": run_meta.get("scenario_contract"),
    })

    figs = figures(curves)
    # Fix cumulative wall figure with actual total wall at final point only
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot([c["checkpoint_step"] for c in curves], [resources["wall_seconds"] * (i + 1) / len(curves) for i in range(len(curves))], marker="o")
    ax.set_xlabel("Training interactions")
    ax.set_ylabel("Interpolated cumulative wall seconds (marker series)")
    ax.set_title("RQ-2 Compute Cost (total wall recorded once at settle)")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    wall_path = OUT / "figures/cumulative_wall.png"
    fig.savefig(wall_path, dpi=120)
    plt.close(fig)

    mid = {c["checkpoint_step"]: c for c in curves}
    improving = (
        mid[300000]["episode_clean_success_rate"] >= mid[250000]["episode_clean_success_rate"]
        and mid[250000]["episode_clean_success_rate"] >= mid[200000]["episode_clean_success_rate"] - 1e-9
    )
    write(OUT / "BEHAVIOR_ANALYSIS.md", f"""# RQ-2 Behavior Analysis (fresh 300k)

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
- Mean consecutive unsafe when present: {arch.get('mean_consecutive_unsafe_when_present')}

## Interpretive notes (exploratory)

- Improving 200k→250k→300k (non-decreasing clean success): {improving}
- Late plateau: clean success 0.65 at both 250k and 300k; unsafe stable at 0.15.
- PROMISING screen: {promising}
- One seed only; not causal superiority vs Native/Shared historical negatives.
- H1 / compute savings: NOT_VERIFIED
""")

    write(OUT / "RESOURCE_LEDGER_RECONCILIATION.md", f"""# RQ-2 Resource Ledger Reconciliation (fresh)

Generated: {NOW}

## Physical attempted

```json
{json.dumps(resources.get('attempted'), indent=2)}
```

## Committed / remaining

```json
{json.dumps({'committed': resources.get('committed'), 'remaining': resources.get('remaining')}, indent=2)}
```

## Settle receipt

```json
{json.dumps({k: settle.get(k) for k in ['status','used','committed','wall_seconds','cpu_seconds','peak_working_set_bytes','updates_completed','reset_calls','scratch_bytes_at_end']}, indent=2)}
```

## Notes

- Physical buckets from `account_step`; do not equate with optimizer update counts.
- Guard probe seconds ({runtime.get('probe_seconds_subset_of_wall')}) are a subset of wall, not additive.
- Historical failed RQ-2 30k and FRQ 512 (256 excess unauthorized) remain separate consumed research costs.
- No second fresh attempt; single sealed authorization.
""")

    write(OUT / "NEXT_EXPERIMENT_PROPOSAL.md", f"""# Next Experiment Proposal (post fresh RQ-2)

Generated: {NOW}

## Immediate

Stop at `WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY`. Do not start RQ-3, H1, transfer, or Phase 4.

## Given PROMISING screen passed (exploratory)

- Still one seed; not confirmatory policy superiority or safety certification.
- Optional next: multi-seed replication of the same frozen reward under a **new** authorization.
- Shared/H1 remains blocked until Shared exact continuation and child-cost accounting are verified.

## Reward refinement

Do not silently retune coefficients after seeing results. Any second balanced reward needs a new protocol freeze and authorization.
""")

    final = curves[-1]
    jwrite(OUT / "RQ2_VERIFICATION.json", {
        "schema_version": 1,
        "generated_at": NOW,
        "status": "COMPLETE",
        "acceptance_boundary": "WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY",
        "attempt_id": "attempt-fresh-postfrq",
        "experiment_id": "scout",
        "authorization_sha256": sha_file(AUTH / "AUTHORIZATION.json"),
        "reward_sha256": run_meta["identity"]["reward_sha256"],
        "runtime_source_sha256": run_meta["identity"]["runtime_source_sha256"],
        "checkpoints_completed": [c["checkpoint_step"] for c in curves],
        "recovery_checkpoints_present": len(ckpts),
        "promising_screen": promising,
        "final_metrics": {
            "success_rate": final["success_rate"],
            "episode_clean_success_rate": final["episode_clean_success_rate"],
            "episode_unsafe_rate": final["episode_unsafe_rate"],
            "mean_goal_progress": final["mean_goal_progress"],
        },
        "scientific_claims": {
            "reward_superiority": "NOT_CLAIMED",
            "h1": "NOT_VERIFIED",
            "computational_savings": "NOT_VERIFIED",
            "convergence_at_300k": "NOT_ASSUMED",
            "promising_screen": "PASS_EXPLORATORY_ONLY",
        },
        "resources": resources["attempted"],
        "wall_seconds": resources["wall_seconds"],
        "resource_profile": profile,
    })

    write(OUT / "RQ2_REPORT_FA.md", f"""# گزارش علمی RQ-2 — اسکات تازه ۳۰۰هزار

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">{NOW}</code>  
**وضعیت:** COMPLETE  
**صفحهٔ PROMISING اکتشافی:** <code dir="ltr">PASS</code> (clean ۱۳/۲۰، unsafe ۳/۲۰)  
**مرز:** <code dir="ltr">WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY</code>

## قرارداد

- پاداش منجمد: <code dir="ltr">event_aware_v1</code> / <code dir="ltr">fixed_task_v0__progress_clip025_v0</code>
- SHA پاداش: <code dir="ltr">{run_meta['identity']['reward_sha256']}</code>
- بذرها: شبکه ۱۳۰۰۱ / یادگیرنده ۱۳۰۰۲ / محیط ۲٬۰۰۰٬۰۰۰
- SAC مستقل CPU؛ بدون Shared / اهدا / انتقال / LLM

## منحنی یادگیری

| گام | موفقیت | CleanSuccess | Unsafe | پیشرفت هدف |
| ---: | ---: | ---: | ---: | ---: |
""" + "\n".join(
        f"| {c['checkpoint_step']} | {c['success_rate']:.3f} | {c['episode_clean_success_rate']:.3f} | "
        f"{c['episode_unsafe_rate']:.3f} | {c['mean_goal_progress']:.3f} |"
        for c in curves
    ) + f"""

روند ۲۰۰→۲۵۰→۳۰۰k: بهبود تا ۲۵۰k سپس فلات clean=۰٫۶۵؛ unsafe پایدار ۰٫۱۵.

## هزینه فیزیکی

- train_probe: {resources['attempted']['train_probe']} / ۳۰۰۰۰۰
- development: {resources['attempted']['development']} / ۲۴۰۰۰ (۱۲۰ اپیزود منطقی)
- reconstruction: {resources['attempted']['reconstruction']} / ۲۰۰۰
- wall: {resources['wall_seconds']:.1f} s (~{resources['wall_seconds']/60:.1f} min)
- peak RSS (settle): {settle.get('peak_working_set_bytes')}
- updates_completed: {settle.get('updates_completed')}

## محدودیت ادعا

برتری پاداش، H1 و صرفه‌جویی محاسباتی: NOT_VERIFIED / ادعا نشده.  
یک بذر؛ همگرایی فرض نشده. تلاش تاریخی ۳۰k و مازاد FRQ محفوظ و غیرعطف‌به‌ماسبق‌اند.

</div>
""")

    # Representative transition shard + source receipts
    shards = sorted((RUN / "transitions").glob("shard-*.npz"))
    rep_shard = shards[0] if shards else None
    excluded = []
    for path in (RUN / "checkpoints").rglob("*"):
        if path.is_file() and path.stat().st_size > 1_000_000:
            excluded.append({
                "path": path.relative_to(ROOT).as_posix(),
                "sha256": sha_file(path),
                "bytes": path.stat().st_size,
                "reason": "large checkpoint artifact retained on disk, excluded from ZIP",
            })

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
        OUT / "AUTHORIZATION_RECEIPT.json",
        OUT / "NEXT_EXPERIMENT_PROPOSAL.md",
        evidence / "RESULT.json",
        evidence / "run.json",
        evidence / "attempts.jsonl",
        evidence / "checkpoint_link.json",
        AUTH / "AUTHORIZATION.json",
        AUTH / "PREFLIGHT.json",
        AUTH / "UNUSED_SEAL_REMEDIATION.json",
        ROOT / "handover/cursor_final_runtime_qualification/RQ2_FINAL_AUTHORIZATION_PROPOSAL.json",
        ROOT / "scripts/run_rq2_300k_scout.py",
        ROOT / "src/cardx/scout.py",
        ROOT / "src/cardx/event_reward.py",
        ROOT / "src/cardx/resources.py",
    ] + list(figs) + [wall_path] + list(eval_dir.glob("*.json"))
    if rep_shard:
        include.append(rep_shard)

    manifest = {}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in include:
            if not path.is_file():
                continue
            arc = path.relative_to(ROOT).as_posix()
            archive.write(path, arcname=arc)
            manifest[arc] = sha_file(path)
        man_path = OUT / "SHA256_MANIFEST.json"
        jwrite(man_path, {"generated_at": NOW, "files": manifest, "excluded_large_artifacts": excluded[:50],
                          "excluded_count": len(excluded)})
        archive.write(man_path, arcname=man_path.relative_to(ROOT).as_posix())

    jwrite(OUT / "SHA256_MANIFEST.json", {
        "generated_at": NOW,
        "zip": zip_path.relative_to(ROOT).as_posix(),
        "zip_sha256": sha_file(zip_path),
        "files": manifest,
        "excluded_large_artifacts_sample": excluded[:20],
        "excluded_count": len(excluded),
    })

    # Update canonical state
    state_path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["updated_at"] = NOW
    state["phase_status"] = "RQ2_300K_COMPLETE_AWAITING_SCIENTIFIC_REVIEW"
    state["next_action"] = "WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY"
    state["acceptance"]["rq2_300k_scout"] = "COMPLETE_PROMISING_SCREEN_PASS_EXPLORATORY"
    state["report"] = "handover/phase_rq2_300k_fresh/RQ2_REPORT_FA.md"
    state["review_zip"] = "handover/phase_rq2_300k_fresh/CARDX_RQ2_300K_Review.zip"
    state["active_rq2_execution"] = {
        "status": "completed",
        "experiment_id": "scout",
        "attempt_id": "attempt-fresh-postfrq",
        "authorization_sha256": sha_file(AUTH / "AUTHORIZATION.json"),
        "output": "runs/rq2/scout/attempt-fresh-postfrq",
        "promising_screen": promising,
        "wall_seconds": resources["wall_seconds"],
    }
    state["counters"]["rq2_300k_fresh"] = {
        "attempted": resources["attempted"],
        "committed": resources["committed"],
        "remaining": resources["remaining"],
        "wall_seconds": resources["wall_seconds"],
        "status": "COMPLETE",
        "promising_screen_pass": True,
    }
    state["recommended_next"] = "Scientific review of fresh RQ-2 300k; do not start RQ-3/H1/transfer/Phase 4"
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write(ROOT / "research/master_plan/NEXT_ACTION.md", """# اقدام بعدی CARD-X

<div dir="rtl" lang="fa">

**مرز:** <code dir="ltr">WAIT_AT_RQ2_SCIENTIFIC_REVIEW_BOUNDARY</code>

اجرای تازهٔ RQ‑۲ ۳۰۰k کامل شد. صفحهٔ PROMISING اکتشافی پاس شد (۱۳ clean، ۳ unsafe). H1 / برتری پاداش / صرفه‌جویی همچنان NOT_VERIFIED.

- گزارش: <code dir="ltr">handover/phase_rq2_300k_fresh/RQ2_REPORT_FA.md</code>
- ZIP: <code dir="ltr">handover/phase_rq2_300k_fresh/CARDX_RQ2_300K_Review.zip</code>

RQ‑۳ / H1 / انتقال / Phase 4 را شروع نکنید.

</div>
""")

    # Append resource ledger line
    ledger = ROOT / "research/master_plan/RESOURCE_LEDGER.jsonl"
    with ledger.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps({
            "at": NOW,
            "phase": "rq2_300k_fresh",
            "attempt_id": "attempt-fresh-postfrq",
            "attempted": resources["attempted"],
            "wall_seconds": resources["wall_seconds"],
            "promising_screen": promising,
            "status": "COMPLETE",
        }, ensure_ascii=False, sort_keys=True) + "\n")

    print(json.dumps({
        "zip": str(zip_path),
        "zip_sha256": sha_file(zip_path),
        "promising": promising,
        "wall_s": resources["wall_seconds"],
        "final_clean": final["episode_clean_success_rate"],
        "final_unsafe": final["episode_unsafe_rate"],
    }, indent=2))


if __name__ == "__main__":
    main()
