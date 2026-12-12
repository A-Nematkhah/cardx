"""Relaunch Block 2 detached supervisor to resume Control after interrupted settle."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

from detached_launch import launch_detached, now_iso, process_alive  # noqa: E402

OUT = ROOT / "handover" / "phase_h1_execution_v2"
SUPERVISOR = ROOT / "scripts" / "supervise_h1_block2_detached.py"
OWNER = ROOT / "runs" / "h1" / ".h1_v2_supervisor.lock"
CONTROL = ROOT / "runs" / "h1" / "matched-v2" / "attempt-control"
TREATMENT = ROOT / "runs" / "h1" / "matched-v2" / "attempt-treatment"


def main() -> int:
    if OWNER.is_file():
        prev = json.loads(OWNER.read_text(encoding="utf-8"))
        if process_alive(prev.get("pid")):
            raise SystemExit(f"Owner lock still live: {prev}")
    if not (TREATMENT / "result.json").is_file():
        raise SystemExit("Treatment result missing; refuse relaunch that could restart Treatment")
    if (CONTROL / "result.json").is_file():
        raise SystemExit("Control already complete; relaunch not needed")
    if not (CONTROL / "checkpoint_link.json").is_file():
        raise SystemExit("Control checkpoint_link missing; refuse fresh Control")
    link = json.loads((CONTROL / "checkpoint_link.json").read_text(encoding="utf-8"))
    if int(link["cursor"]["step"]) != 240000:
        raise SystemExit(f"Expected resume from 240000, found {link['cursor']['step']}")

    info = launch_detached(
        [sys.executable, "-B", "-u", str(SUPERVISOR)],
        cwd=ROOT,
        log_path=OUT / "supervisor.log",
        receipt_path=OUT / "SUPERVISOR_RELAUNCH.json",
        task_name="CARDX_H1_Block2_Supervisor_Resume",
        prefer="breakaway",
    )
    payload = {
        "relaunched_at": now_iso(),
        "reason": "resume_control_from_240k_after_supervisor_death",
        "supervisor": info,
        "expected": {
            "skip_treatment": True,
            "control_resume": True,
            "from_step": 240000,
            "then_package": "CARDX_H1_Block2_Scientific_Review.zip",
            "stop_boundary": "WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY",
        },
    }
    (OUT / "CONTROL_RESUME_LAUNCH.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    # Persian user-facing status
    (OUT / "STATUS_FA.md").write_text(
        "# وضعیت H1 Block 2\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        f"**Resume زنده شد** ({now_iso()}).\n\n"
        "Treatment کامل است و دوباره اجرا نمی‌شود. "
        "Control از چک‌پوینت تأییدشدهٔ <code dir=\"ltr\">240000</code> با "
        "<code dir=\"ltr\">--resume</code> ادامه می‌یابد.\n\n"
        f"- Supervisor PID: <code dir=\"ltr\">{info.get('pid')}</code>\n"
        f"- روش launch: <code dir=\"ltr\">{info.get('method')}</code>\n"
        "- هدف: رسیدن Control به <code dir=\"ltr\">300000</code> و بسته‌بندی Review.\n\n"
        "</div>\n",
        encoding="utf-8",
    )
    print(json.dumps(payload, indent=2))
    if not info.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
