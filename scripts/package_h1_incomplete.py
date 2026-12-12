"""Package incomplete H1 block after Control interruption; update canonical state."""
from __future__ import annotations

import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.files import file_sha256  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

OUT = ROOT / "handover/phase_h1_execution"
CTRL = ROOT / "runs/h1/matched/attempt-control"
TEH = timezone(timedelta(hours=3, minutes=30))


def main():
    now = datetime.now(TEH).isoformat()
    for name, content in {
        "CONTROL_LEARNING_CURVES.csv": "checkpoint_step,note\n,control_incomplete_no_eval\n",
        "TREATMENT_LEARNING_CURVES.csv": "checkpoint_step,note\n,treatment_not_started\n",
        "EPISODE_RESULTS.csv": "arm,note\ncontrol,interrupted_pre_checkpoint\ntreatment,not_started\n",
        "SHARED_SAMPLING_DIAGNOSTICS.csv": "note\ntreatment_not_started\n",
        "COST_TO_QUALITY.csv": "arm,status\ncontrol,INCOMPLETE\ntreatment,NOT_STARTED\n",
        "FIXED_BUDGET_COMPARISON.csv": "checkpoint_step,note\n,no_curves\n",
        "RESOURCE_PROFILE.csv": (
            "arm,train_probe_upper_bound,note\n"
            "control,14200,uncertain_upper_bound\n"
            "treatment,0,not_started\n"
        ),
    }.items():
        (OUT / name).write_text(content, encoding="utf-8")

    (OUT / "END_TO_END_COST_ANALYSIS.md").write_text(
        "# End-to-end cost analysis\n\n"
        "Block incomplete. Control uncertain upper-bound 14200 train_probe charged. "
        "Treatment not started. RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED preserved.\n",
        encoding="utf-8",
    )
    write_json(OUT / "H1_VERIFICATION.json", {
        "generated_at": now,
        "status": "INCOMPLETE_CONTROL_INTERRUPTED_NO_CHECKPOINT",
        "control_interruption": read_json(OUT / "CONTROL_INTERRUPTION.json"),
        "treatment": "NOT_STARTED",
    })
    write_json(OUT / "CHECKPOINT_INDEX.json", {
        "control": [], "treatment": [], "note": "no recovery checkpoints",
    })
    rec = read_json(OUT / "AUTHORIZATION_RECEIPTS.json")
    rec["block_status"] = "INCOMPLETE_CONTROL_INTERRUPTED_NO_CHECKPOINT"
    rec["updated_at"] = now
    write_json(OUT / "AUTHORIZATION_RECEIPTS.json", rec)

    deliverables = [
        "H1_REPORT_FA.md", "H1_PROTOCOL_FREEZE.json", "H1_VERIFICATION.json",
        "CONTROL_LEARNING_CURVES.csv", "TREATMENT_LEARNING_CURVES.csv", "EPISODE_RESULTS.csv",
        "SHARED_SAMPLING_DIAGNOSTICS.csv", "COST_TO_QUALITY.csv", "FIXED_BUDGET_COMPARISON.csv",
        "RESOURCE_PROFILE.csv", "END_TO_END_COST_ANALYSIS.md", "AUTHORIZATION_RECEIPTS.json",
        "CHECKPOINT_INDEX.json", "H1_SCIENTIFIC_DECISION.md", "NEXT_EXPERIMENT_PROPOSAL.md",
        "AUTHORIZATION_CONTROL.json", "AUTHORIZATION_TREATMENT.json", "CONTROL_INTERRUPTION.json",
        "CONTROL_LAUNCH.json", "H1_CONFIG.json", "H1_SCENARIO_REGISTRY.json",
    ]
    manifest = {"generated_at": now, "files": [], "excluded_large_artifacts": []}
    for name in deliverables:
        path = OUT / name
        if path.is_file():
            manifest["files"].append({"path": name, "sha256": file_sha256(path)})
    for rel in ("run.json", "init_fingerprint.json", "budget/attempts.jsonl", "transitions/manifest.json"):
        path = CTRL / rel
        if path.is_file():
            manifest["files"].append({
                "path": f"../runs/h1/matched/attempt-control/{rel}",
                "sha256": file_sha256(path),
            })
    write_json(OUT / "SHA256_MANIFEST.json", manifest)

    zpath = OUT / "CARDX_H1_Scientific_Review.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in deliverables + ["SHA256_MANIFEST.json"]:
            path = OUT / name
            if path.is_file():
                zf.write(path, arcname=name)
        for rel in ("run.json", "init_fingerprint.json", "budget/attempts.jsonl", "transitions/manifest.json"):
            path = CTRL / rel
            if path.is_file():
                zf.write(path, arcname=f"runs/attempt-control/{rel}")

    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    state["updated_at"] = now
    state["phase_status"] = "WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY"
    state["next_action"] = "WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY"
    state["report"] = "handover/phase_h1_execution/H1_REPORT_FA.md"
    state["review_zip"] = str(zpath.relative_to(ROOT)).replace("\\", "/")
    h1 = state.get("active_h1_execution") or {}
    h1["status"] = "incomplete_control_interrupted"
    h1["completed_at"] = now
    h1["decisions"] = {
        "overall_exploratory_h1_evidence": "NO_GO_INCOMPLETE_ENGINEERING_INTERRUPTION",
        "h1_scientific": "NOT_VERIFIED",
        "computational_savings": "NOT_VERIFIED",
        "treatment": "NOT_STARTED",
    }
    state["active_h1_execution"] = h1
    acc = state.setdefault("acceptance", {})
    acc["scientific_h1"] = "NO_GO_INCOMPLETE_ENGINEERING_INTERRUPTION"
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)

    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY</code>\n\n"
        "بلوک H1 ناتمام است (قطع Control پیش از چک‌پوینت). Treatment اجرا نشد. "
        "تلاش جایگزین خودکار ممنوع است.\n\n"
        "- گزارش: <code dir=\"ltr\">handover/phase_h1_execution/H1_REPORT_FA.md</code>\n"
        "- وقفه: <code dir=\"ltr\">handover/phase_h1_execution/CONTROL_INTERRUPTION.json</code>\n"
        "</div>\n",
        encoding="utf-8",
    )
    print({"zip": str(zpath), "status": "WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
