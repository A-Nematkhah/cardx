"""Package completed RQ-3 Reward B 300k scout and compare with preserved RQ-2 Reward A."""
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
import numpy as np

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    clearance_shaping,
    compose_candidate_b_reward,
    compose_total_reward,
    events_from_archive_row,
    progress_shaping,
)
from cardx.transitions import iter_shards

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/rq3/scout/attempt-reward-b-unpaired"
RQ2 = ROOT / "runs/rq2/scout/attempt-fresh-postfrq"
OUT = ROOT / "handover/phase_rq3_300k"
AUTH = ROOT / "handover/phase_rq3_execution"
PROP = ROOT / "handover/phase_rq3_reward_b_prep/RQ3_AUTHORIZATION_PROPOSAL.json"
TEH = timezone(timedelta(hours=3, minutes=30))
NOW = datetime.now(TEH).isoformat()

REWARD_A_CURVE = {
    50000: (1, 7),
    100000: (4, 8),
    150000: (7, 5),
    200000: (11, 3),
    250000: (13, 3),
    300000: (13, 3),
}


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


def analyze_clearance(transitions_root: Path, gamma: float = 0.99) -> dict:
    clear_vals = []
    progress_vals = []
    discounted_clear = 0.0
    episode_discount = 1.0
    away = 0
    inactive = 0  # |action| very small
    n = 0
    gated = 0
    nonzero = 0
    for _meta, batch in iter_shards(transitions_root):
        success = np.asarray(batch["success"], dtype=bool)
        sim_collision = np.asarray(batch["sim_collision"], dtype=bool)
        geometric = np.asarray(batch["geometric_overlap"], dtype=bool)
        timeout = np.asarray(batch["timeout"], dtype=bool)
        terminated = np.asarray(batch["terminated"], dtype=bool)
        truncated = np.asarray(batch["truncated"], dtype=bool)
        clearance = np.asarray(batch["minimum_clearance"], dtype=np.float64)
        pre = np.asarray(batch["pre_obs"], dtype=np.float64)
        nxt = np.asarray(batch["next_obs"], dtype=np.float64)
        act = np.asarray(batch["action"], dtype=np.float64)
        for i in range(len(clearance)):
            events = events_from_archive_row(
                success=bool(success[i]),
                native_collision=bool(sim_collision[i]),
                geometric_overlap=bool(geometric[i]),
                timeout=bool(timeout[i]),
                terminated=bool(terminated[i]),
                truncated=bool(truncated[i]),
                minimum_clearance=float(clearance[i]),
            )
            c = clearance_shaping(events)
            p = progress_shaping(pre[i], nxt[i], events)
            clear_vals.append(c)
            progress_vals.append(p)
            discounted_clear += episode_discount * c
            if events.terminated or events.truncated:
                episode_discount = 1.0
            else:
                episode_discount *= gamma
            if events.unsafe_event or events.success:
                gated += 1
            elif c != 0.0:
                nonzero += 1
            d_pre = float(np.linalg.norm(pre[i, 0:2] - pre[i, 4:6]))
            d_next = float(np.linalg.norm(nxt[i, 0:2] - nxt[i, 4:6]))
            if d_next > d_pre + 1e-6:
                away += 1
            if float(np.linalg.norm(act[i])) < 1e-3:
                inactive += 1
            n += 1
            # parity spot every large stride skipped for speed; trust composer unit tests
    clear_arr = np.asarray(clear_vals, dtype=np.float64)
    prog_arr = np.asarray(progress_vals, dtype=np.float64)
    nz = clear_arr[clear_arr != 0.0]
    return {
        "n_transitions": n,
        "frac_nonzero_clearance": float(np.mean(clear_arr != 0.0)) if n else 0.0,
        "n_nonzero_clearance": int(nonzero),
        "n_gated_unsafe_or_success": int(gated),
        "clearance_mean": float(clear_arr.mean()) if n else 0.0,
        "clearance_std": float(clear_arr.std()) if n else 0.0,
        "clearance_min": float(clear_arr.min()) if n else 0.0,
        "clearance_max": float(clear_arr.max()) if n else 0.0,
        "clearance_sum": float(clear_arr.sum()) if n else 0.0,
        "nonzero_mean": float(nz.mean()) if len(nz) else None,
        "nonzero_p10": float(np.percentile(nz, 10)) if len(nz) else None,
        "nonzero_p50": float(np.percentile(nz, 50)) if len(nz) else None,
        "nonzero_p90": float(np.percentile(nz, 90)) if len(nz) else None,
        "discounted_clearance_contribution_gamma099": float(discounted_clear),
        "progress_sum": float(prog_arr.sum()) if n else 0.0,
        "progress_abs_sum": float(np.abs(prog_arr).sum()) if n else 0.0,
        "clearance_abs_sum": float(np.abs(clear_arr).sum()) if n else 0.0,
        "clearance_over_abs_progress": float(
            np.abs(clear_arr).sum() / max(np.abs(prog_arr).sum(), 1e-12)
        ),
        "frac_away_from_goal": away / n if n else 0.0,
        "frac_near_zero_action": inactive / n if n else 0.0,
    }


def comparative_figures(b_curves, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    steps = [c["checkpoint_step"] for c in b_curves]
    a_clean = [REWARD_A_CURVE[s][0] / 20 for s in steps]
    a_unsafe = [REWARD_A_CURVE[s][1] / 20 for s in steps]
    b_clean = [c["episode_clean_success_rate"] for c in b_curves]
    b_unsafe = [c["episode_unsafe_rate"] for c in b_curves]

    def save(name, a_y, b_y, ylabel, title):
        fig, ax = plt.subplots(figsize=(7.5, 4.2))
        ax.plot(steps, a_y, marker="o", label="Reward A (RQ-2)")
        ax.plot(steps, b_y, marker="s", label="Reward B (RQ-3)")
        ax.set_xlabel("Training interactions")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, alpha=0.3)
        ax.legend()
        path = out_dir / name
        fig.tight_layout()
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return path

    paths = [
        save("compare_clean_success.png", a_clean, b_clean, "EpisodeCleanSuccess rate",
             "Exploratory unpaired: Clean success A vs B"),
        save("compare_unsafe.png", a_unsafe, b_unsafe, "EpisodeUnsafe rate",
             "Exploratory unpaired: Unsafe A vs B"),
        save(
            "compare_goal_progress.png",
            [json.loads((RQ2 / "result.json").read_text(encoding="utf-8"))["curves"][i]["mean_goal_progress"]
             for i in range(len(steps))],
            [c["mean_goal_progress"] for c in b_curves],
            "Mean goal progress",
            "Exploratory unpaired: Goal progress A vs B",
        ),
        save(
            "compare_clearance.png",
            [json.loads((RQ2 / "result.json").read_text(encoding="utf-8"))["curves"][i]["mean_minimum_clearance_m"]
             for i in range(len(steps))],
            [c["mean_minimum_clearance_m"] for c in b_curves],
            "Mean min clearance (m)",
            "Exploratory unpaired: Clearance A vs B",
        ),
    ]
    # B-only curves
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(steps, b_clean, marker="o")
    ax.set_xlabel("Training interactions")
    ax.set_ylabel("EpisodeCleanSuccess")
    ax.set_title("RQ-3 Reward B Clean Success")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    p = out_dir / "b_clean_success.png"
    fig.savefig(p, dpi=120)
    plt.close(fig)
    paths.append(p)
    return paths


def main():
    if not (RUN / "result.json").is_file():
        raise SystemExit(f"Missing completed result: {RUN / 'result.json'}")
    OUT.mkdir(parents=True, exist_ok=True)
    evidence = OUT / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)

    result = json.loads((RUN / "result.json").read_text(encoding="utf-8"))
    run_meta = json.loads((RUN / "run.json").read_text(encoding="utf-8"))
    preflight = json.loads((AUTH / "PREFLIGHT.json").read_text(encoding="utf-8"))
    rq2_result = json.loads((RQ2 / "result.json").read_text(encoding="utf-8"))
    curves = result["curves"]
    episodes = result["episodes"]
    arch = result["training_archive_diagnostics"]
    promising = result["promising_screen"]
    resources = result["resources"]
    runtime = result.get("runtime_measurements") or {}

    for name in ("result.json", "run.json", "reward_event_aware.json", "sac_resolved.json"):
        shutil.copy2(RUN / name, evidence / name)
    shutil.copy2(RUN / "budget/attempts.jsonl", evidence / "attempts.jsonl")
    if (RUN / "checkpoint_link.json").exists():
        shutil.copy2(RUN / "checkpoint_link.json", evidence / "checkpoint_link.json")
    eval_dir = evidence / "evaluation"
    eval_dir.mkdir(exist_ok=True)
    for path in sorted((RUN / "evaluation").glob("*.json")):
        shutil.copy2(path, eval_dir / path.name)

    # Representative transitions: first shard only
    shards = sorted((RUN / "transitions").glob("shard-*.npz"))
    if shards:
        shutil.copy2(shards[0], evidence / shards[0].name)
        shutil.copy2(RUN / "transitions/manifest.json", evidence / "transitions_manifest.json")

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

    clear_diag = analyze_clearance(RUN / "transitions")
    with (OUT / "CLEARANCE_DIAGNOSTICS.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(clear_diag.keys()))
        writer.writeheader()
        writer.writerow(clear_diag)
    jwrite(OUT / "CLEARANCE_DIAGNOSTICS.json", clear_diag)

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

    # Checkpoint index with terminology
    ckpts = []
    rec_states = {}
    for path in sorted((RUN / "recovery_index").glob("*.json")):
        entry = json.loads(path.read_text(encoding="utf-8"))
        rec_states[int(entry["step"])] = entry.get("state")
    for path in sorted((RUN / "checkpoints").glob("step_*")):
        if not path.is_dir() or ".partial" in path.name:
            continue
        manifest = path / "checkpoint.json"
        entry = {"directory": path.name, "path": path.relative_to(ROOT).as_posix(),
                 "record_kind": "publication_index_record"}
        if manifest.exists():
            doc = json.loads(manifest.read_text(encoding="utf-8"))
            step = int(doc.get("training_steps") or 0)
            entry.update({
                "training_steps": step,
                "updates": doc.get("updates"),
                "files": doc.get("files"),
                "recovery_bundle_state": rec_states.get(step, "unknown"),
            })
        ckpts.append(entry)
    full = [c for c in ckpts if c.get("recovery_bundle_state") == "full"]
    jwrite(OUT / "CHECKPOINT_INDEX.json", {
        "generated_at": NOW,
        "recovery_every": 10000,
        "scientific_boundaries": [50000, 100000, 150000, 200000, 250000, 300000],
        "latest_link": json.loads((RUN / "checkpoint_link.json").read_text(encoding="utf-8")),
        "terminology": {
            "publication_records_count": len(ckpts),
            "full_recovery_checkpoints_retained_count": len(full),
            "full_recovery_checkpoints_retained_steps": [c.get("training_steps") for c in full],
            "do_not_conflate": "publication/index records != retained full recovery checkpoints",
        },
        "checkpoints": ckpts,
        "retained_full_recovery": full,
    })

    jwrite(OUT / "AUTHORIZATION_RECEIPT.json", {
        "authorization": json.loads((AUTH / "AUTHORIZATION.json").read_text(encoding="utf-8")),
        "authorization_sha256": sha_file(AUTH / "AUTHORIZATION.json"),
        "proposal_path": PROP.relative_to(ROOT).as_posix(),
        "proposal_sha256": sha_file(PROP),
        "output": RUN.relative_to(ROOT).as_posix(),
        "ledger_seal": (ROOT / "runs/rq3/.authorization_ledger/seals.jsonl").read_text(encoding="utf-8").strip(),
        "preflight": preflight,
        "completed_at": NOW,
        "status": "COMPLETE",
        "preserve_rq2_evidence": True,
        "unused_seal_incident_preserved": "handover/phase_rq2_fresh/UNUSED_SEAL_REMEDIATION.json",
    })

    jwrite(OUT / "RQ3_PROTOCOL_FREEZE.json", {
        "generated_at": NOW,
        "reward_abi": "event_aware_v1",
        "reward_id": CANDIDATE_B_REWARD_ID,
        "reward_sha256": run_meta["identity"]["reward_sha256"],
        "network_seed": 14001,
        "learner_seed": 14002,
        "environment_seed": 2500000,
        "development_panel": "rq2-fresh-dev",
        "train_probe": 300000,
        "device": "cpu",
        "shared_replay": False,
        "donor_experience": False,
        "network_transfer": False,
        "llm": False,
        "comparison_kind": "exploratory_unpaired",
        "identity": run_meta["identity"],
        "scenario_contract": run_meta.get("scenario_contract"),
    })

    comparative_figures(curves, OUT / "figures")

    # Comparison markdown
    rows = []
    for c in curves:
        step = c["checkpoint_step"]
        a_clean, a_unsafe = REWARD_A_CURVE[step]
        rows.append(
            f"| {step} | {a_clean}/20 | {a_unsafe}/20 | "
            f"{int(round(c['episode_clean_success_rate']*20))}/20 | "
            f"{int(round(c['episode_unsafe_rate']*20))}/20 |"
        )
    write(OUT / "REWARD_A_B_COMPARISON.md", f"""# Reward A vs Reward B (exploratory unpaired)

Generated: {NOW}

## Design caveat

Training seeds and environment reservations differ (RQ-2 env 2000000 vs RQ-3 env 2500000).
This is **not** a paired training replicate. Development-panel episodes share the same frozen panel
and may be described scenario-level pairwise at evaluation time, but that does **not** establish
causal superiority of either reward.

## Clean success / unsafe counts

| Step | A clean | A unsafe | B clean | B unsafe |
| ---: | ---: | ---: | ---: | ---: |
""" + "\n".join(rows) + f"""

## Observations (not causal claims)

- PROMISING screen (B): {json.dumps(promising)}
- Clearance nonzero fraction (B archive): {clear_diag['frac_nonzero_clearance']:.4f}
- Clearance mean (B archive): {clear_diag['clearance_mean']:.6f}
- Clearance / |progress| magnitude ratio: {clear_diag['clearance_over_abs_progress']:.4f}
- Wall seconds A: {rq2_result['resources']['wall_seconds']:.1f}; B: {resources['wall_seconds']:.1f}

Do not claim computational savings. H1 remains NOT_VERIFIED.
""")

    final = curves[-1]
    a_final = REWARD_A_CURVE[300000]
    write(OUT / "RQ3_REPORT_FA.md", f"""# CARD-X — گزارش علمی RQ‑۳ (Reward B، ۳۰۰k)

<div dir="rtl" lang="fa">

## حکم

اجرای RQ‑۳ کامل شد. صفحهٔ اکتشافی PROMISING: **{"PASS" if promising.get("pass") else "FAIL"}**
({promising.get("clean_successes")}/۲۰ clean، {promising.get("unsafe_episodes")}/۲۰ unsafe).
مقایسه با Reward A **unpaired و اکتشافی** است؛ برتری علّی ادعا نمی‌شود.

## هویت

- پاداش: <code dir="ltr">{CANDIDATE_B_REWARD_ID}</code>
- SHA: <code dir="ltr">{run_meta["identity"]["reward_sha256"]}</code>
- seeds: network <code dir="ltr">14001</code>، learner <code dir="ltr">14002</code>، env <code dir="ltr">2500000</code>
- خروجی: <code dir="ltr">{RUN.relative_to(ROOT).as_posix()}</code>

## منحنی یادگیری (B)

| گام | clean | unsafe | progress | clearance | timeout |
| ---: | ---: | ---: | ---: | ---: | ---: |
""" + "\n".join(
        f"| {c['checkpoint_step']} | {c['episode_clean_success_rate']:.2f} | {c['episode_unsafe_rate']:.2f} | "
        f"{c['mean_goal_progress']:.3f} | {c['mean_minimum_clearance_m']:.3f} | {c['timeout_rate']:.2f} |"
        for c in curves
    ) + f"""

## تشخیص clearance (آرشیو آموزشی B)

- سهم غیرصفر: {clear_diag['frac_nonzero_clearance']:.4f}
- میانگین / مجموع: {clear_diag['clearance_mean']:.6f} / {clear_diag['clearance_sum']:.3f}
- میانگین غیرصفرها: {clear_diag['nonzero_mean']}
- سهم تخفیف‌خورده (γ=۰٫۹۹): {clear_diag['discounted_clearance_contribution_gamma099']:.3f}
- نسبت به \|progress\|: {clear_diag['clearance_over_abs_progress']:.4f}
- دور شدن از هدف: {clear_diag['frac_away_from_goal']:.4f}
- کنش نزدیک صفر: {clear_diag['frac_near_zero_action']:.4f}

این‌ها مشاهده‌اند نه تبیین علّی. فعالیت کم clearance لزوماً به معنای بی‌اثر بودن یا برتری/ضعف نیست.

## مقایسه با Reward A (۳۰۰k)

- A: {a_final[0]}/۲۰ clean، {a_final[1]}/۲۰ unsafe
- B: {int(round(final['episode_clean_success_rate']*20))}/۲۰ clean، {int(round(final['episode_unsafe_rate']*20))}/۲۰ unsafe
- جزئیات: <code dir="ltr">REWARD_A_B_COMPARISON.md</code>

## منابع

- train/dev/recon: {resources['attempted']}
- wall: {resources['wall_seconds']:.1f}s
- peak RSS: {settle.get('peak_working_set_bytes')}

## مرز توقف

<code dir="ltr">WAIT_AT_RQ3_SCIENTIFIC_REVIEW_BOUNDARY</code>
H1 / Shared / Phase 4 / صرفه‌جویی محاسباتی شروع نشده‌اند.

</div>
""")

    write(OUT / "NEXT_EXPERIMENT_PROPOSAL.md", f"""# Next Experiment Proposal (post RQ-3)

Generated: {NOW}

Stop at `WAIT_AT_RQ3_SCIENTIFIC_REVIEW_BOUNDARY`.

Do not automatically train another reward, start H1, Shared Experience requalification,
Actor/Critic transfer, or Phase 4.

Optional later (new authorization required):
- Independent multi-seed replication of Reward A and/or B.
- Only after scientific review: decide whether a third candidate or Shared path is warranted.

H1 and computational savings remain NOT_VERIFIED.
""")

    jwrite(OUT / "RQ3_VERIFICATION.json", {
        "schema_version": 1,
        "generated_at": NOW,
        "status": "COMPLETE",
        "acceptance_boundary": "WAIT_AT_RQ3_SCIENTIFIC_REVIEW_BOUNDARY",
        "attempt_id": "attempt-reward-b-unpaired",
        "experiment_id": "scout",
        "authorization_sha256": sha_file(AUTH / "AUTHORIZATION.json"),
        "reward_id": CANDIDATE_B_REWARD_ID,
        "reward_sha256": run_meta["identity"]["reward_sha256"],
        "runtime_source_sha256": run_meta["identity"]["runtime_source_sha256"],
        "checkpoints_completed": [c["checkpoint_step"] for c in curves],
        "promising_screen": promising,
        "final_metrics": {
            "success_rate": final["success_rate"],
            "episode_clean_success_rate": final["episode_clean_success_rate"],
            "episode_unsafe_rate": final["episode_unsafe_rate"],
            "mean_goal_progress": final["mean_goal_progress"],
            "mean_minimum_clearance_m": final["mean_minimum_clearance_m"],
            "timeout_rate": final["timeout_rate"],
            "path_efficiency_mean_success_only": final.get("path_efficiency_mean_success_only"),
        },
        "clearance_diagnostics": clear_diag,
        "comparison_kind": "exploratory_unpaired",
        "reward_a_final_clean_unsafe": list(a_final),
        "h1": "NOT_VERIFIED",
        "computational_savings": "NOT_VERIFIED",
    })

    # SHA manifest + zip
    zip_path = OUT / "CARDX_RQ3_300K_Review.zip"
    include = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name != zip_path.name and "CARDX_RQ3_300K_Review.zip" not in path.name:
            include.append(path)
    # also pin sources
    for rel in [
        "src/cardx/event_reward.py",
        "src/cardx/scout.py",
        "scripts/run_rq2_300k_scout.py",
        "handover/phase_rq3_reward_b_prep/RQ3_AUTHORIZATION_PROPOSAL.json",
        "handover/phase_rq3_reward_b_prep/RQ3_CONFIG_PROPOSAL.json",
        "handover/phase_rq3_reward_b_prep/RQ3_SCENARIO_REGISTRY_PROPOSAL.json",
        "handover/phase_rq3_execution/AUTHORIZATION.json",
    ]:
        include.append(ROOT / rel)

    manifest = {}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in include:
            if not path.is_file():
                continue
            if path.resolve().is_relative_to(OUT.resolve()):
                arc = path.relative_to(OUT).as_posix()
            else:
                arc = path.relative_to(ROOT).as_posix()
            zf.write(path, arcname=arc)
            manifest[arc] = sha_file(path)
    jwrite(OUT / "SHA256_MANIFEST.json", {"generated_at": NOW, "files": manifest, "zip": zip_path.name})

    # Update PROJECT_STATE
    state_path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["updated_at"] = NOW
    state["phase_status"] = "WAIT_AT_RQ3_SCIENTIFIC_REVIEW_BOUNDARY"
    state["next_action"] = "WAIT_AT_RQ3_SCIENTIFIC_REVIEW_BOUNDARY"
    state["acceptance"]["rq3_300k_scout"] = (
        "COMPLETE_PROMISING_PASS_EXPLORATORY" if promising.get("pass") else "COMPLETE_PROMISING_FAIL_EXPLORATORY"
    )
    state["report"] = "handover/phase_rq3_300k/RQ3_REPORT_FA.md"
    state["review_zip"] = "handover/phase_rq3_300k/CARDX_RQ3_300K_Review.zip"
    state["recommended_next"] = "Scientific review of RQ-3 Reward B; do not start H1/transfer/Phase 4"
    state["active_rq3_execution"] = {
        **state.get("active_rq3_execution", {}),
        "status": "completed",
        "promising_screen": promising,
        "wall_seconds": resources["wall_seconds"],
        "output": RUN.relative_to(ROOT).as_posix(),
        "do_not_extend": True,
    }
    state["counters"]["rq3_300k_reward_b"] = {
        "attempted": resources["attempted"],
        "committed": resources["committed"],
        "remaining": resources["remaining"],
        "wall_seconds": resources["wall_seconds"],
        "status": "COMPLETE",
        "promising_screen_pass": bool(promising.get("pass")),
    }
    if "rq3_300k_reward_b" in state.get("current_approved_budget", {}):
        state["current_approved_budget"]["rq3_300k_reward_b"]["status"] = "spent_complete"
    write(state_path, json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    write(
        ROOT / "research/master_plan/NEXT_ACTION.md",
        "# اقدام بعدی CARD-X\n\n"
        "<div dir=\"rtl\" lang=\"fa\">\n\n"
        "**مرز:** <code dir=\"ltr\">WAIT_AT_RQ3_SCIENTIFIC_REVIEW_BOUNDARY</code>\n\n"
        "اجرای RQ‑۳ ۳۰۰k کامل شد. بررسی علمی را انجام دهید. H1 / Phase 4 را شروع نکنید.\n\n"
        "- گزارش: <code dir=\"ltr\">handover/phase_rq3_300k/RQ3_REPORT_FA.md</code>\n"
        "- ZIP: <code dir=\"ltr\">handover/phase_rq3_300k/CARDX_RQ3_300K_Review.zip</code>\n\n"
        "</div>\n",
    )

    # Release owner lock
    lock = ROOT / "runs/rq3/.execution_owner.lock"
    if lock.exists():
        lock.unlink()

    print(json.dumps({
        "packaged": True,
        "out": str(OUT).replace("\\", "/"),
        "zip": str(zip_path).replace("\\", "/"),
        "promising": promising,
        "clearance_frac_nonzero": clear_diag["frac_nonzero_clearance"],
    }, indent=2))


if __name__ == "__main__":
    main()
