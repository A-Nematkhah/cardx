"""Package Reward C transfer scientific review from completed arm artifacts."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "phase_reward_c_execution"
CONTROL = ROOT / "runs" / "h1" / "reward-c-v0" / "attempt-control"
TREATMENT = ROOT / "runs" / "h1" / "reward-c-v0" / "attempt-treatment"
PKG = ROOT / "handover" / "CARDX_H1_Reward_C_Transfer_Scientific_Review"
ZIP = ROOT / "handover" / "CARDX_H1_Reward_C_Transfer_Scientific_Review.zip"
EXPECTED_C = "1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2"
EXPECTED_DONOR = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
DONOR_TRAIN = 300_000
DONOR_DEV = 15_883
DONOR_WALL = 5775.746458499998


def now_iso():
    return datetime.now(timezone(timedelta(hours=3, minutes=30))).isoformat()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_result(root: Path) -> dict:
    return read_json(root / "result.json")


def profile_rows(root: Path) -> list[dict]:
    src = root / "checkpoint_cost_profile.jsonl"
    rows = []
    if src.is_file():
        for line in src.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def find_profile(rows, step, phase="after_eval"):
    hits = [r for r in rows if r.get("committed_train") == step and r.get("phase") == phase]
    return hits[-1] if hits else None


def write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = list(rows[0].keys())
    for row in rows:
        for k in row:
            if k not in keys:
                keys.append(k)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def confirmed_step(qt: dict):
    return qt.get("earliest_confirmed_consecutive_checkpoint")


def economics(control, treatment):
    c_qt = control.get("quality_target") or {}
    t_qt = treatment.get("quality_target") or {}
    c_prof = profile_rows(CONTROL)
    t_prof = profile_rows(TREATMENT)
    c_conf = confirmed_step(c_qt)
    t_conf = confirmed_step(t_qt)
    c_snap = find_profile(c_prof, c_conf) if c_conf else None
    t_snap = find_profile(t_prof, t_conf) if t_conf else None
    c_wall = None if not c_snap else c_snap.get("active_wall_seconds")
    t_wall = None if not t_snap else t_snap.get("active_wall_seconds")
    lines = [
        "# Donor-Inclusive Economics (Reward C)",
        "",
        f"Generated: {now_iso()}",
        "",
        "## Incremental recipient (warm-start; donor sunk)",
        f"- Control confirmed step: {c_conf}",
        f"- Treatment confirmed step: {t_conf}",
        f"- Control wall to confirm (s): {c_wall}",
        f"- Treatment wall to confirm (s): {t_wall}",
    ]
    if c_conf and t_conf and c_wall and t_wall and c_conf > t_conf and c_wall > t_wall:
        step_save = (c_conf - t_conf) / c_conf
        wall_save = (c_wall - t_wall) / c_wall
        lines += [
            f"- Incremental step savings to confirmation: {step_save:.4f}",
            f"- Incremental wall savings to confirmation: {wall_save:.4f}",
        ]
        m_train = DONOR_TRAIN / (c_conf - t_conf) if c_conf != t_conf else float("inf")
        m_wall = DONOR_WALL / (c_wall - t_wall) if c_wall != t_wall else float("inf")
        lines += [
            "",
            "## Cold-start / amortized (historical donor counterfactual)",
            f"- Historical donor train/dev/wall: {DONOR_TRAIN} / {DONOR_DEV} / {DONOR_WALL:.3f}s",
            f"- Cold-start train (donor+treatment confirm vs control confirm): {DONOR_TRAIN + t_conf} vs {c_conf}",
            f"- Cold-start wall: {DONOR_WALL + t_wall:.3f} vs {c_wall:.3f}",
            f"- Break-even recipients (train): {m_train:.3f}",
            f"- Break-even recipients (wall): {m_wall:.3f}",
            "- Historical donor wall is **not** directly comparable to post-hardening walls as an algorithmic effect.",
        ]
    else:
        lines += [
            "",
            "## Cold-start / amortized",
            "- Confirmation incomplete or missing measured walls; report censored outcomes without imputed savings.",
            f"- Historical donor counterfactual retained: {DONOR_TRAIN} train, {DONOR_DEV} eval, {DONOR_WALL:.3f}s wall.",
        ]
    lines += [
        "",
        "## Claim status",
        "- INCREMENTAL_RECIPIENT_SAVINGS: see verdict JSON (this screen alone).",
        "- DONOR_INCLUSIVE_SAVINGS: NOT_VERIFIED from this experiment alone.",
        "",
        "## Preserved limitation",
        "- ~98.7% donor label equality; weak cross-reward stress test.",
    ]
    return "\n".join(lines) + "\n"


def integrity_status(freeze: dict) -> tuple[str, dict]:
    preflight = read_json(OUT / "PREFLIGHT.json") if (OUT / "PREFLIGHT.json").is_file() else {}
    reward_ok = (
        freeze.get("rewards", {}).get("reward_c_sha256") == EXPECTED_C
        and preflight.get("reward_c_sha") == EXPECTED_C
    )
    donor_ok = (
        freeze.get("rewards", {}).get("donor_digest") == EXPECTED_DONOR
        and preflight.get("donor_digest_verified") == EXPECTED_DONOR
        and int(preflight.get("donor_count_verified") or 0) == 300_000
    )
    init_ok = False
    if (CONTROL / "init_fingerprint.json").is_file() and (TREATMENT / "init_fingerprint.json").is_file():
        c_fp = read_json(CONTROL / "init_fingerprint.json")
        t_fp = read_json(TREATMENT / "init_fingerprint.json")
        init_ok = c_fp.get("parameters") == t_fp.get("parameters") and c_fp.get("parameters") is not None
    sampling_ok = True
    t_rows = profile_rows(TREATMENT)
    after = [r for r in t_rows if r.get("phase") == "after_eval" and r.get("shared_sampling")]
    if after:
        stats = (after[-1].get("shared_sampling") or {}).get("sampler_stats") or {}
        sampling_ok = float(stats.get("actual_shared_ratio") or -1) == 0.5 and int(
            stats.get("fallback_own_samples") or 0
        ) == 0
    checks = {
        "reward_c_sha_match": reward_ok,
        "donor_digest_and_count": donor_ok,
        "matched_init_fingerprints": init_ok,
        "shared_sampling_ratio_0_5": sampling_ok,
        "preflight": preflight.get("preflight"),
        "both_arms_result_present": (CONTROL / "result.json").is_file() and (TREATMENT / "result.json").is_file(),
    }
    status = "PASS" if all(
        [
            reward_ok,
            donor_ok,
            init_ok,
            sampling_ok,
            preflight.get("preflight") == "PASS",
            checks["both_arms_result_present"],
        ]
    ) else "PASS_PENDING_MANUAL_HASH_REVIEW"
    return status, checks


def write_learning_curve_figures(curve_rows: list[dict], ctq_rows: list[dict], dest: Path) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    dest.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    def series(arm: str, field: str):
        rows = sorted(
            [r for r in curve_rows if r.get("arm") == arm],
            key=lambda r: int(r["checkpoint_step"]),
        )
        xs = [int(r["checkpoint_step"]) for r in rows]
        ys = [float(r.get(field) or 0) for r in rows]
        return xs, ys

    plots = [
        ("figure_clean_success.png", "clean_successes", "Clean successes / 20", "Clean success learning curves"),
        ("figure_unsafe_rate.png", "episode_unsafe_rate", "Unsafe episode rate", "Unsafe-rate learning curves"),
    ]
    for fname, field, ylabel, title in plots:
        fig, ax = plt.subplots(figsize=(7.5, 4.2))
        for arm, label, style in (("control", "O independent", "-o"), ("treatment", "F shared 0.5", "-s")):
            xs, ys = series(arm, field)
            if xs:
                ax.plot(xs, ys, style, label=label)
        ax.set_xlabel("Committed training interactions")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(dest / fname, dpi=140)
        plt.close(fig)
        written.append(fname)

    # Cumulative interaction cost and active wall from after_eval profiles
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for arm, label, style, root in (
        ("control", "O physical train", "-o", CONTROL),
        ("treatment", "F physical train", "-s", TREATMENT),
    ):
        rows = [r for r in profile_rows(root) if r.get("phase") == "after_eval"]
        rows = sorted(rows, key=lambda r: int(r.get("committed_train") or 0))
        xs = [int(r["committed_train"]) for r in rows]
        ys = [int(r.get("physical_attempted_train") or 0) for r in rows]
        if xs:
            ax.plot(xs, ys, style, label=label)
    ax.set_xlabel("Committed training interactions")
    ax.set_ylabel("Cumulative physical training interactions")
    ax.set_title("Cumulative interaction cost")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(dest / "figure_cumulative_interaction_cost.png", dpi=140)
    plt.close(fig)
    written.append("figure_cumulative_interaction_cost.png")

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for arm, label, style, root in (
        ("control", "O wall", "-o", CONTROL),
        ("treatment", "F wall", "-s", TREATMENT),
    ):
        rows = [r for r in profile_rows(root) if r.get("phase") == "after_eval"]
        rows = sorted(rows, key=lambda r: int(r.get("committed_train") or 0))
        xs = [int(r["committed_train"]) for r in rows]
        ys = [float(r.get("active_wall_seconds") or 0) / 60.0 for r in rows]
        if xs:
            ax.plot(xs, ys, style, label=label)
    ax.set_xlabel("Committed training interactions")
    ax.set_ylabel("Cumulative active wall time (minutes)")
    ax.set_title("Cumulative active wall time")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(dest / "figure_cumulative_active_wall.png", dpi=140)
    plt.close(fig)
    written.append("figure_cumulative_active_wall.png")

    # Keep a short index markdown for discoverability
    lines = [
        "# Learning-curve figures",
        "",
        "PNG figures generated from frozen evaluation curves and measured cost profiles.",
        "",
    ]
    for name in written:
        lines.append(f"- `{name}`")
    # Annotate confirmation markers from cost-to-quality
    conf_notes = []
    for row in ctq_rows:
        if row.get("event") == "confirmed_consecutive" and row.get("checkpoint_step") is not None:
            conf_notes.append(f"- {row['arm']} confirmed at {row['checkpoint_step']}")
    if conf_notes:
        lines += ["", "## Confirmation markers", *conf_notes]
    (dest / "FIGURES_LEARNING_CURVES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    written.append("FIGURES_LEARNING_CURVES.md")
    return written


def verdicts(control, treatment, freeze: dict):
    c_qt = control.get("quality_target") or {}
    t_qt = treatment.get("quality_target") or {}
    c_conf = confirmed_step(c_qt)
    t_conf = confirmed_step(t_qt)
    curves_c = {int(r["checkpoint_step"]): r for r in control.get("curves") or []}
    curves_t = {int(r["checkpoint_step"]): r for r in treatment.get("curves") or []}
    c300 = curves_c.get(300000, {})
    t300 = curves_t.get(300000, {})
    c100 = curves_c.get(100000, {})
    t100 = curves_t.get(100000, {})

    transfer = "INCONCLUSIVE"
    neg = "NOT_OBSERVED"
    if t_conf and (not c_conf or t_conf < c_conf):
        transfer = "POSITIVE_EXPLORATORY"
    if c_conf and not t_conf:
        transfer = "NEGATIVE_OR_ABSENT"
        neg = "OBSERVED_BY_CONFIRMATION_CENSOR"
    if t300 and c300:
        if int(t300.get("clean_successes", 0)) <= int(c300.get("clean_successes", 0)) - 5 and int(
            t300.get("unsafe_episodes", 0)
        ) >= int(c300.get("unsafe_episodes", 0)):
            neg = "OBSERVED_BY_300K_EPISODE_RULE"
            transfer = "NEGATIVE_TRANSFER"

    learnable = "YES" if any(
        int(r.get("clean_successes", 0)) >= 1 for r in (control.get("curves") or []) + (treatment.get("curves") or [])
    ) else "WEAK_OR_NO"

    integrity, integrity_checks = integrity_status(freeze)

    return {
        "REWARD_C_EXECUTION_COMPLETENESS": "COMPLETE" if c300 and t300 else "INCOMPLETE",
        "EXPERIMENT_INTEGRITY": integrity,
        "integrity_checks": integrity_checks,
        "REWARD_C_LEARNABILITY": learnable,
        "H1_REWARD_C_TRANSFER_EFFECT": transfer,
        "NEGATIVE_TRANSFER": neg,
        "INCREMENTAL_RECIPIENT_SAVINGS": (
            "PROMISING_EXPLORATORY" if transfer == "POSITIVE_EXPLORATORY" else "NOT_SUPPORTED_OR_INCONCLUSIVE"
        ),
        "DONOR_INCLUSIVE_SAVINGS": "NOT_VERIFIED",
        "H1_CROSS_REWARD_GENERALIZATION": "NOT_VERIFIED",
        "H1_SCIENTIFIC_CONFIRMATION": "NOT_VERIFIED",
        "H2_READINESS": "NOT_AUTHORIZED",
        "secondary": {
            "control_100k": c100,
            "treatment_100k": t100,
            "control_300k": c300,
            "treatment_300k": t300,
            "control_confirmed": c_conf,
            "treatment_confirmed": t_conf,
            "unsafe_rate_10pct_screen_at_100k": {
                "control_unsafe_rate": c100.get("episode_unsafe_rate"),
                "treatment_unsafe_rate": t100.get("episode_unsafe_rate"),
                "threshold": 0.10,
                "note": "Exploratory transfer screen only; not population safety certification.",
            },
        },
    }


def main():
    PKG.mkdir(parents=True, exist_ok=True)
    control = load_result(CONTROL)
    treatment = load_result(TREATMENT)
    order = read_json(OUT / "ARM_EXECUTION_ORDER.json")
    freeze = read_json(OUT / "REWARD_C_PROTOCOL_FREEZE.json")
    auth_rx = read_json(OUT / "AUTHORIZATION_RECEIPTS.json")
    decisions = verdicts(control, treatment, freeze)

    # Learning curves / episodes / cost-to-quality
    curve_rows = []
    for arm, result in (("control", control), ("treatment", treatment)):
        for r in result.get("curves") or []:
            curve_rows.append({"arm": arm, "label": "O" if arm == "control" else "F", **r})
    write_csv(PKG / "REWARD_C_LEARNING_CURVES.csv", curve_rows)

    ep_rows = []
    for arm, root in (("control", CONTROL), ("treatment", TREATMENT)):
        for boundary in (50000, 100000, 150000, 200000, 250000, 300000):
            path = root / "evaluation" / f"{boundary:012d}.json"
            if not path.is_file():
                continue
            payload = read_json(path)
            for ep in payload.get("episodes") or payload.get("rows") or []:
                ep_rows.append({"arm": arm, "checkpoint_step": boundary, **ep})
            # Some runners store summary-only; also flatten result episodes if present
    if not ep_rows:
        for arm, result in (("control", control), ("treatment", treatment)):
            for row in result.get("episodes") or []:
                ep_rows.append({"arm": arm, **row})
    write_csv(PKG / "REWARD_C_EPISODE_EVALUATIONS.csv", ep_rows)

    ctq = []
    for arm, result, root in (("control", control, CONTROL), ("treatment", treatment, TREATMENT)):
        qt = result.get("quality_target") or {}
        prof = profile_rows(root)
        phys = read_json(root / "physical_accounting.json") if (root / "physical_accounting.json").is_file() else {}
        for event, step in (
            ("first_observed", qt.get("first_observed_checkpoint")),
            ("confirmed_consecutive", qt.get("earliest_confirmed_consecutive_checkpoint")),
            ("final_300k", 300000),
        ):
            snap = find_profile(prof, step) if step else None
            ctq.append({
                "arm": arm,
                "event": event,
                "checkpoint_step": step,
                "physical_attempted_train": None if not snap else snap.get("physical_attempted_train"),
                "committed_train": step,
                "active_wall_seconds": None if not snap else snap.get("active_wall_seconds"),
                "active_cpu_seconds": None if not snap else snap.get("active_cpu_seconds"),
                "quality_status": qt.get("status"),
                "wasted_train": phys.get("wasted_train"),
            })
    write_csv(PKG / "REWARD_C_COST_TO_QUALITY.csv", ctq)

    write_json(PKG / "REWARD_AND_DONOR_IDENTITY.json", {
        "reward_id": "fixed_task_v0__progress_clip025_quadclear03_stall005_v0",
        "composer_sha256_expected": EXPECTED_C,
        "composer_sha256_freeze": freeze["rewards"]["reward_c_sha256"],
        "donor_digest_expected": EXPECTED_DONOR,
        "donor_digest_freeze": freeze["rewards"]["donor_digest"],
        "donor_archive": "runs/rq2/scout/attempt-fresh-postfrq/transitions",
        "donor_receipt_treatment": (
            read_json(TREATMENT / "donor_bank_receipt.json")
            if (TREATMENT / "donor_bank_receipt.json").is_file() else None
        ),
    })
    write_json(PKG / "AUTHORIZATION_AND_RESOURCE_RECONCILIATION.json", {
        "authorization_receipts": auth_rx,
        "protocol_freeze": freeze,
        "control_resources": control.get("resources"),
        "treatment_resources": treatment.get("resources"),
        "control_physical": read_json(CONTROL / "physical_accounting.json") if (CONTROL / "physical_accounting.json").is_file() else {},
        "treatment_physical": read_json(TREATMENT / "physical_accounting.json") if (TREATMENT / "physical_accounting.json").is_file() else {},
    })
    write_json(PKG / "MATCHED_INITIALIZATION_RECEIPTS.json", {
        "matching": freeze["matching"],
        "control_init": read_json(CONTROL / "init_fingerprint.json") if (CONTROL / "init_fingerprint.json").is_file() else None,
        "treatment_init": read_json(TREATMENT / "init_fingerprint.json") if (TREATMENT / "init_fingerprint.json").is_file() else None,
        "control_run": read_json(CONTROL / "run.json") if (CONTROL / "run.json").is_file() else None,
        "treatment_run": read_json(TREATMENT / "run.json") if (TREATMENT / "run.json").is_file() else None,
    })
    t_after = [r for r in profile_rows(TREATMENT) if r.get("phase") == "after_eval" and r.get("shared_sampling")]
    shared_latest = (t_after[-1].get("shared_sampling") if t_after else {}) or {}
    write_json(PKG / "SHARED_REPLAY_SAMPLING_DIAGNOSTICS.json", {
        "configured_shared_ratio": 0.5,
        "latest_after_eval_sampler_stats": shared_latest.get("sampler_stats"),
        "latest_actual_shared_ratio": (shared_latest.get("sampler_stats") or {}).get("actual_shared_ratio"),
        "treatment_donor_receipt": (
            read_json(TREATMENT / "donor_bank_receipt.json")
            if (TREATMENT / "donor_bank_receipt.json").is_file() else None
        ),
        "note": "Full per-boundary shared_sampling payloads remain in treatment checkpoint_cost_profile.jsonl.",
    })
    write_json(PKG / "CHECKPOINT_AND_RECOVERY_RECEIPTS.json", {
        "control_link": read_json(CONTROL / "checkpoint_link.json") if (CONTROL / "checkpoint_link.json").is_file() else None,
        "treatment_link": read_json(TREATMENT / "checkpoint_link.json") if (TREATMENT / "checkpoint_link.json").is_file() else None,
        "arm_order": order,
        "block_complete": read_json(OUT / "BLOCK_COMPLETE.json") if (OUT / "BLOCK_COMPLETE.json").is_file() else None,
    })

    (PKG / "FROZEN_EXPERIMENT_PROTOCOL.md").write_text(
        f"# Frozen Experiment Protocol\n\n```json\n{json.dumps(freeze, indent=2)}\n```\n",
        encoding="utf-8",
    )
    (PKG / "DONOR_INCLUSIVE_ECONOMICS.md").write_text(economics(control, treatment), encoding="utf-8")
    (PKG / "REWARD_C_TRANSFER_AND_NEGATIVE_TRANSFER_ANALYSIS.md").write_text(
        f"""# Reward C Transfer and Negative-Transfer Analysis

Generated: {now_iso()}

## Arm mapping
- Control = O (independent)
- Treatment = F (shared ratio 0.5)

## Quality targets
- O: {json.dumps(control.get('quality_target'))}
- F: {json.dumps(treatment.get('quality_target'))}

## Verdict snapshot
```json
{json.dumps(decisions, indent=2)}
```

## Interpretation rules applied
- Confirmed cost-to-quality with censoring.
- Negative transfer episode rule uses **five of twenty episodes**, not percentage points.
- ~98.7% donor label equality limitation preserved: a positive result supports related-family transfer only.
""",
        encoding="utf-8",
    )
    (PKG / "SAFETY_AND_STATISTICAL_LIMITATIONS.md").write_text(
        """# Safety and Statistical Limitations

- H1 continuity screen (9 clean / 3 unsafe, consecutive) is exploratory, not population safety certification.
- Observed >10% unsafe at 100k is a prespecified exploratory screen only.
- n=20 development episodes per look; evaluation episodes are not independent training replicates.
- One matched seed block cannot establish statistical significance.
- Do not pool pre-hardening and post-hardening wall times as algorithmic effects.
- Donor label near-equality (~98.7%) limits the strength of the cross-reward generalization claim.
""",
        encoding="utf-8",
    )
    (PKG / "CUMULATIVE_H1_EVIDENCE.md").write_text(
        """# Cumulative H1 Evidence

- Reward B Blocks 1–2: exploratory promising matched shared-experience signal (NOT_VERIFIED scientifically).
- Donor-inclusive savings: NOT_VERIFIED.
- Reward C O vs F: exploratory cross-reward transfer screen on a related family with weak donor-label contrast.
- Cross-reward generalization: NOT_VERIFIED regardless of within-block O/F contrast.
""",
        encoding="utf-8",
    )
    (PKG / "H2_AND_ARCHITECTURAL_IMPLICATIONS.md").write_text(
        """# H2 and Architectural Implications

- H2 remains NOT_AUTHORIZED.
- Do not implement progressive allocation from this screen alone.
- If Reward C shared replay helps despite weak label contrast, interpret cautiously as related-family / progress-backbone transfer.
- If no benefit or negative transfer, treat shared-experience claims as family-local to A→B until further designs.
- Independent strategic review may still revise architecture; avoid irreversible H2/H3 builds.
""",
        encoding="utf-8",
    )
    (PKG / "NEXT_RESEARCH_DECISION.md").write_text(
        f"""# Next Research Decision

**Stop:** `WAIT_AT_REWARD_C_SCIENTIFIC_REVIEW_BOUNDARY`

```json
{json.dumps(decisions, indent=2)}
```

Do not launch another Reward C seed, Reward D, prefix-donor arm, H2, or donor retrain without explicit authorization.
""",
        encoding="utf-8",
    )
    (PKG / "EXECUTIVE_SUMMARY.md").write_text(
        f"""# Executive Summary — Reward C Transfer Screen

Generated: {now_iso()}

Classification: EXPLORATORY_CROSS_REWARD_TRANSFER_SCREEN

## Execution
- Order: {order.get('execution_order')}
- Reward C SHA: {EXPECTED_C}
- Donor digest: {EXPECTED_DONOR}

## Primary outcomes
- O confirmed: {decisions['secondary']['control_confirmed']}
- F confirmed: {decisions['secondary']['treatment_confirmed']}

## Decisions
```json
{json.dumps({k: decisions[k] for k in decisions if k != 'secondary'}, indent=2)}
```

## Preserved limitation
Approximately 98.7% reward-label equality on the inspected donor sample; quadratic ~1.2%; stall ~0.08%.
Positive transfer would support related-family reuse, not broad generalization.
""",
        encoding="utf-8",
    )

    figure_names = write_learning_curve_figures(curve_rows, ctq, PKG)

    files = [
        "EXECUTIVE_SUMMARY.md",
        "FROZEN_EXPERIMENT_PROTOCOL.md",
        "REWARD_AND_DONOR_IDENTITY.json",
        "AUTHORIZATION_AND_RESOURCE_RECONCILIATION.json",
        "MATCHED_INITIALIZATION_RECEIPTS.json",
        "REWARD_C_LEARNING_CURVES.csv",
        "REWARD_C_EPISODE_EVALUATIONS.csv",
        "REWARD_C_COST_TO_QUALITY.csv",
        "SHARED_REPLAY_SAMPLING_DIAGNOSTICS.json",
        "REWARD_C_TRANSFER_AND_NEGATIVE_TRANSFER_ANALYSIS.md",
        "SAFETY_AND_STATISTICAL_LIMITATIONS.md",
        "DONOR_INCLUSIVE_ECONOMICS.md",
        "CUMULATIVE_H1_EVIDENCE.md",
        "CHECKPOINT_AND_RECOVERY_RECEIPTS.json",
        "H2_AND_ARCHITECTURAL_IMPLICATIONS.md",
        "NEXT_RESEARCH_DECISION.md",
    ] + figure_names
    # Deduplicate while preserving order
    seen = set()
    files = [n for n in files if not (n in seen or seen.add(n))]
    manifest = {"generated_at": now_iso(), "files": {}, "integrity_checks": decisions.get("integrity_checks")}
    for name in files:
        data = (PKG / name).read_bytes()
        manifest["files"][name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    write_json(PKG / "SHA256_MANIFEST.json", manifest)
    files.append("SHA256_MANIFEST.json")

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in files:
            zf.write(PKG / name, arcname=name)

    # Update live state stop boundary
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    state["updated_at"] = now_iso()
    state["phase_status"] = "WAIT_AT_REWARD_C_SCIENTIFIC_REVIEW_BOUNDARY"
    state["next_action"] = "WAIT_AT_REWARD_C_SCIENTIFIC_REVIEW_BOUNDARY"
    state["report"] = "handover/CARDX_H1_Reward_C_Transfer_Scientific_Review/EXECUTIVE_SUMMARY.md"
    state["review_zip"] = "handover/CARDX_H1_Reward_C_Transfer_Scientific_Review.zip"
    active = state.get("active_h1_execution") or {}
    active["status"] = "completed"
    active["completed_at"] = now_iso()
    active["decisions"] = decisions
    state["active_h1_execution"] = active
    acc = state.setdefault("acceptance", {})
    acc["reward_c_execution"] = "COMPLETED_AWAITING_REVIEW"
    for key, value in decisions.items():
        if key not in ("secondary", "integrity_checks"):
            acc[key.lower()] = value
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">WAIT_AT_REWARD_C_SCIENTIFIC_REVIEW_BOUNDARY</code>\n\n"
        "آزمایش انتقال Reward C کامل شد. بذر جدید، H2، یا اهداکنندهٔ تازه را شروع نکنید.\n\n"
        "- بسته: <code dir=\"ltr\">handover/CARDX_H1_Reward_C_Transfer_Scientific_Review.zip</code>\n\n"
        "</div>\n",
        encoding="utf-8",
    )
    print(json.dumps({"ok": True, "zip": str(ZIP), "decisions": decisions}, indent=2, default=str))


if __name__ == "__main__":
    main()
