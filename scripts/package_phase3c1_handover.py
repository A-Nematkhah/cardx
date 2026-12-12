"""Package Phase 3C.1 deliverables after continue pilot completes."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHASE = ROOT / "handover" / "phase_03c1"
EV = PHASE / "evidence"
TZ = timezone(timedelta(hours=3, minutes=30))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def fnum(x, nd=4):
    try:
        if x is None or x == "":
            return None
        return round(float(x), nd)
    except Exception:
        return None


def main():
    now = datetime.now(TZ).isoformat()
    summary = json.loads((EV / "EXECUTION_SUMMARY.json").read_text(encoding="utf-8"))
    matched = read_csv(PHASE / "MATCHED_FRESH_COMPARISON.csv")
    curves = read_csv(PHASE / "RECIPIENT_LEARNING_CURVES.csv")
    resources = read_csv(EV / "RESOURCE_ALL.csv") if (EV / "RESOURCE_ALL.csv").exists() else []
    init = json.loads((EV / "INIT_PARAM_EQUALITY.json").read_text(encoding="utf-8"))
    donor_settle = None
    for line in (EV / "budget" / "attempts.jsonl").read_text(encoding="utf-8").splitlines():
        ev = json.loads(line)
        if ev.get("attempt_id") == "P03C1-donor" and ev.get("kind") == "settle":
            donor_settle = ev

    # TOTAL_COST_ANALYSIS
    donor_wall = float(donor_settle["wall_seconds"]) if donor_settle else None
    donor_steps = int(donor_settle["used"]["train_probe"]) if donor_settle else 25000
    train_rows = [r for r in resources if r.get("kind") == "train"]
    eval_rows = [r for r in resources if r.get("kind") == "eval"]
    b_rows = [r for r in train_rows if r["arm"] in ("goal_B", "safety_B")]
    a_rows = [r for r in train_rows if r["arm"] in ("goal_A", "safety_A")]
    lines = [
        "# Total Cost Analysis — Phase 3C.1",
        "",
        "## Accounting rules",
        "- Cold-start Shared Experience: charge full donor cost once to the Shared Experience system.",
        "- Do not count donor twice across recipient rewards.",
        "- Amortized view: donor / K with K=2 recipient reward families.",
        "- Matched-fresh comparison uses equal recipient environment steps and gradient updates only.",
        "",
        "## Donor",
        f"- Environment interactions: {donor_steps}",
        f"- Gradient updates: {donor_settle.get('updates_completed') if donor_settle else 'n/a'}",
        f"- Wall seconds: {donor_wall}",
        f"- Peak RSS bytes: {donor_settle.get('peak_working_set_bytes') if donor_settle else 'n/a'}",
        "",
        "## Recipients (continue block)",
    ]
    for r in train_rows:
        lines.append(
            f"- {r['arm']}: train_probe={r.get('train_probe')} updates={r.get('updates')} "
            f"wall_s={r.get('wall_seconds')} cache_hits={r.get('cache_hits')} cache_misses={r.get('cache_misses')}"
        )
    lines += [
        "",
        "## Evaluation",
        f"- Eval attempts: {len(eval_rows)}",
        f"- Development steps sum: {sum(int(float(r.get('development') or 0)) for r in eval_rows)}",
        "",
        "## Cold-start total-cost note",
        "- Condition A cumulative env cost at 25k: 25000 (recipient only).",
        f"- Condition B cold-start at 25k fresh: {donor_steps} donor + 25000 recipient = {donor_steps + 25000}.",
        "- No policy-quality checkpoint exists for Condition A at cumulative cost equal to B cold-start "
        f"({donor_steps + 25000}); matched-total-cost quality comparison is therefore UNAVAILABLE from this block.",
        "- Amortized donor share per reward family: "
        f"{(donor_steps / 2.0):.1f} interactions (K=2).",
        "",
        f"Generated: {now}",
    ]
    write_text(PHASE / "TOTAL_COST_ANALYSIS.md", "\n".join(lines) + "\n")

    # NEGATIVE_TRANSFER_ANALYSIS
    nt = [
        "# Negative Transfer Analysis — Phase 3C.1",
        "",
        "Exploratory only. Not confirmatory H1 evidence.",
        "",
    ]
    verdicts = []
    for row in matched:
        rid = row["reward_id"]
        steps = row["training_steps"]
        a_u, b_u = fnum(row.get("A_unsafe")), fnum(row.get("B_unsafe"))
        a_s, b_s = fnum(row.get("A_success")), fnum(row.get("B_success"))
        a_p, b_p = fnum(row.get("A_progress")), fnum(row.get("B_progress"))
        unsafe_reg = (b_u is not None and a_u is not None and b_u > a_u + 1e-12)
        learn_gain = (
            (b_s is not None and a_s is not None and b_s > a_s + 1e-12)
            or (b_p is not None and a_p is not None and b_p > a_p + 1e-12)
        )
        label = "negative_transfer_signal" if unsafe_reg else (
            "positive_learning_efficiency_signal" if learn_gain and not unsafe_reg else "no_clear_positive_without_safety_check"
        )
        if a_s == 0 and b_s == 0:
            label = "near_zero_success_inspect_progress_only"
        verdicts.append(label)
        nt += [
            f"## {rid} @ {steps}",
            f"- A success/unsafe/progress: {a_s} / {a_u} / {a_p}",
            f"- B success/unsafe/progress: {b_s} / {b_u} / {b_p}",
            f"- updates_matched: {row.get('updates_matched')}",
            f"- exploratory_label: {label}",
            "",
        ]
    nt += ["## Block-level exploratory class", f"- labels: {verdicts}", "- scientific_h1: NOT_VERIFIED", ""]
    write_text(PHASE / "NEGATIVE_TRANSFER_ANALYSIS.md", "\n".join(nt))

    # NEXT_EXPERIMENT_PROPOSAL
    write_text(
        PHASE / "NEXT_EXPERIMENT_PROPOSAL.md",
        "\n".join([
            "# Next Experiment Proposal — after Phase 3C.1 block 1",
            "",
            "## Boundary",
            "- Do not auto-start a second independent block.",
            "- Do not change reward families or core protocol solely from block-1 results.",
            "- Do not begin Actor/Critic transfer or Phase 4.",
            "",
            "## Proposed replication (requires explicit authorization)",
            "- Repeat the same frozen protocol with a new unused donor seed and matched recipient seeds.",
            "- Keep shared_ratio=0.5, horizons 25k, eval 10k/25k × 20 episodes.",
            "- Purpose: independent replication of exploratory learning-efficiency / negative-transfer signals.",
            "- H1 remains NOT_VERIFIED until sufficient independent controlled evidence exists.",
            "",
            f"Generated: {now}",
            "",
        ]),
    )

    # Persian report
    def row_lookup(rid, cond, steps):
        for r in curves:
            if r.get("reward_id") == rid and r.get("condition") == cond and str(r.get("training_steps")) == str(steps):
                return r
        return {}

    fa = [
        "# گزارش Phase 3C.1 — خلبان اکتشافی Shared Experience",
        "",
        '<div dir="rtl" lang="fa">',
        "",
        "## حکم",
        "",
        "یک بلوک اکتشافی مستقل Shared Experience اجرا شد. **H1 علمی تأیید نشده است** "
        "(<code dir=\"ltr\">NOT_VERIFIED</code>). این نتایج صرفاً برای تصمیم دربارهٔ توجیه تحقیق کنترل‌شدهٔ بزرگ‌تر هستند.",
        "",
        "## محدوده",
        "",
        "- اهداکننده: <code dir=\"ltr\">ctrl_dense_progress</code>، بذر ۴۱۰۰۱، ۲۵٬۰۰۰ گام.",
        "- گیرنده‌ها: <code dir=\"ltr\">ctrl_goal_oriented</code> و <code dir=\"ltr\">ctrl_safety_oriented</code>؛ شرایط A (مستقل) و B (نسبت اشتراک ۰٫۵).",
        "- ارزیابی توسعه: ۲۰ اپیزود در ۱۰k و ۲۵k (جمع ۱۶۰).",
        "- انتقال Actor/Critic و Phase 4 انجام نشد.",
        "",
        "## برابری مقداردهی اولیه",
        "",
        f"- goal A↔B: <code dir=\"ltr\">{init.get('goal_A_vs_B')}</code>",
        f"- safety A↔B: <code dir=\"ltr\">{init.get('safety_A_vs_B')}</code>",
        "",
        "## مقایسه هم‌گام تازه (خلاصه)",
        "",
    ]
    for row in matched:
        fa.append(
            f"- <code dir=\"ltr\">{row['reward_id']}</code> @ {row['training_steps']}: "
            f"A_SR={row.get('A_success')} B_SR={row.get('B_success')}; "
            f"A_unsafe={row.get('A_unsafe')} B_unsafe={row.get('B_unsafe')}; "
            f"A_prog={row.get('A_progress')} B_prog={row.get('B_progress')}"
        )
    fa += [
        "",
        "## هزینه",
        "",
        "هزینهٔ کامل اهداکننده یک‌بار به سامانهٔ Shared Experience در تحلیل cold-start نسبت داده می‌شود. "
        "مقایسهٔ کیفیت سیاست در هزینهٔ تجمعی برابر برای A در این بلوک در دسترس نیست "
        "(افق A فقط ۲۵k است). جزئیات: <code dir=\"ltr\">TOTAL_COST_ANALYSIS.md</code>.",
        "",
        "## انتقال منفی",
        "",
        "برچسب‌های اکتشافی در <code dir=\"ltr\">NEGATIVE_TRANSFER_ANALYSIS.md</code> ثبت شده‌اند. "
        "بهبود پیشرفت/موفقیت همراه با افزایش رویداد ناایمن به‌عنوان موفقیت اعلام نمی‌شود.",
        "",
        "## بودجه",
        "",
        f"- وضعیت اجرا: <code dir=\"ltr\">{summary.get('status')}</code>",
        f"- افزایش مجاز train_probe: +۱۰۶۵۶ (سقف ۱۳۵۶۵۶) بدون ریست شمارنده.",
        "",
        "## پیشنهاد بعدی",
        "",
        "تکرار مستقل با همان پروتکل منجمد، فقط با مجوز صریح. بدون شروع خودکار بلوک دوم.",
        "",
        "</div>",
        "",
    ]
    write_text(PHASE / "PHASE_03C1_REPORT_FA.md", "\n".join(fa))

    verification = {
        "phase": "3C.1",
        "status": summary.get("status"),
        "scientific_h1": "NOT_VERIFIED",
        "init_param_equality": init,
        "matched_fresh_rows": len(matched),
        "curve_rows": len(curves),
        "budget": summary.get("budget"),
        "actor_critic_transfer": False,
        "phase_4": False,
        "second_block_auto_started": False,
        "generated_at": now,
    }
    (PHASE / "PHASE_03C1_VERIFICATION.json").write_text(json.dumps(verification, indent=2), encoding="utf-8")

    # learning-curve figures (simple SVG)
    fig_dir = PHASE / "figures"
    fig_dir.mkdir(exist_ok=True)
    for rid, tag in (("ctrl_goal_oriented", "goal"), ("ctrl_safety_oriented", "safety")):
        pts = []
        for cond, color in (("A", "#1f77b4"), ("B", "#d62728")):
            xs, ys = [], []
            for steps in (10000, 25000):
                r = row_lookup(rid, cond, steps)
                if r:
                    xs.append(int(steps))
                    ys.append(float(r.get("success_rate") or 0))
            pts.append((cond, color, xs, ys))
        # crude SVG
        w, h, pad = 640, 360, 50
        body = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">',
            f'<rect width="100%" height="100%" fill="#fff"/>',
            f'<text x="{pad}" y="28" font-size="16">{tag} success rate</text>',
        ]
        for cond, color, xs, ys in pts:
            if len(xs) >= 2:
                coords = " ".join(
                    f"{pad + (x - 10000) / 15000 * (w - 2 * pad):.1f},{h - pad - y * (h - 2 * pad):.1f}"
                    for x, y in zip(xs, ys)
                )
                body.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{coords}"/>')
                body.append(f'<text x="{w - 140}" y="{40 if cond == "A" else 60}" fill="{color}" font-size="12">cond {cond}</text>')
        body.append("</svg>")
        write_text(fig_dir / f"learning_curve_{tag}_sr.svg", "\n".join(body) + "\n")

    # SHA256 manifest + zip (exclude prior large zips duplication; skip huge raw shards optionally?)
    # Include source, configs, tests, evidence summaries, CSVs, reports; include donor run.json + bank validation;
    # include representative eval jsons; skip packing all npz shards to keep review zip bounded — record exclusion.
    include_roots = [
        PHASE / "PHASE_03B_HARDENING_REPORT.md",
        PHASE / "CROSS_PROCESS_RECOVERY_VERIFICATION.json",
        PHASE / "PHASE_03C1_PROTOCOL_FREEZE.json",
        PHASE / "PROTOCOL_BUDGET_AMENDMENT.json",
        PHASE / "BUDGET_EXTENSION_AUTHORIZATION.json",
        PHASE / "DONOR_MANIFEST.json",
        PHASE / "DONOR_RESOURCE_PROFILE.csv",
        PHASE / "BANK_VALIDATION.json",
        PHASE / "RECIPIENT_LEARNING_CURVES.csv",
        PHASE / "EPISODE_RESULTS.csv",
        PHASE / "MATCHED_FRESH_COMPARISON.csv",
        PHASE / "TOTAL_COST_ANALYSIS.md",
        PHASE / "SAMPLING_AND_RELABEL_PROFILE.csv",
        PHASE / "NEGATIVE_TRANSFER_ANALYSIS.md",
        PHASE / "PHASE_03C1_REPORT_FA.md",
        PHASE / "PHASE_03C1_VERIFICATION.json",
        PHASE / "NEXT_EXPERIMENT_PROPOSAL.md",
        PHASE / "figures",
        EV / "EXECUTION_SUMMARY.json",
        EV / "INIT_PARAM_EQUALITY.json",
        EV / "PREFLIGHT.json",
        EV / "RESOURCE_ALL.csv",
        EV / "budget" / "attempts.jsonl",
        EV / "donor" / "run.json",
        EV / "donor" / "final_train_summary.json",
        ROOT / "configs" / "phase3c1-donor.json",
        ROOT / "configs" / "phase3c1-goal.json",
        ROOT / "configs" / "phase3c1-safety.json",
        ROOT / "scripts" / "run_phase3c1_pilot.py",
        ROOT / "scripts" / "run_phase3c1_pilot_continue.py",
        ROOT / "src" / "cardx" / "experience",
    ]
    for arm in ("goal_A", "goal_B", "safety_A", "safety_B"):
        include_roots += [
            EV / arm / "run.json",
            EV / arm / "final_train_summary.json",
            EV / arm / "eval_000000010000.json",
            EV / arm / "eval_000000025000.json",
        ]

    excluded = {
        "note": "Full transition npz shards and model.zip checkpoints omitted from review ZIP to avoid duplicate bulk; paths retained on disk under evidence/",
        "omitted_globs": [
            "evidence/**/transitions/*.npz",
            "evidence/**/checkpoints/**/model.zip",
            "evidence/**/checkpoints/**/replay.pkl.gz",
        ],
    }
    (PHASE / "EXCLUDED_LARGE_ARTIFACTS.json").write_text(json.dumps(excluded, indent=2), encoding="utf-8")
    include_roots.append(PHASE / "EXCLUDED_LARGE_ARTIFACTS.json")

    files: list[Path] = []
    for item in include_roots:
        if item.is_file():
            files.append(item)
        elif item.is_dir():
            files.extend([p for p in item.rglob("*") if p.is_file()])

    # unique by resolved path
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
        manifest[rel] = {"sha256": sha256_file(p), "bytes": p.stat().st_size}
    (PHASE / "SHA256_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    zip_path = PHASE / "CARDX_Phase_03C1_Review.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        written = set()
        for p in uniq + [PHASE / "SHA256_MANIFEST.json"]:
            arc = str(p.relative_to(ROOT)).replace("\\", "/")
            if arc in written:
                continue
            written.add(arc)
            zf.write(p, arcname=arc)
    # verify no duplicate zip entries
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        if len(names) != len(set(names)):
            raise RuntimeError("duplicate ZIP entries detected")
    print(json.dumps({"zip": str(zip_path), "entries": len(names), "manifest_files": len(manifest)}, indent=2))


if __name__ == "__main__":
    main()
