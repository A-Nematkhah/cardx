"""Offline closure: preserve both FRQ attempts, seal durable ledger, refresh RQ-2 proposal."""
from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.config import Config  # noqa: E402
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import AuthorizationLedger, BudgetJournal  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import GIB, LIMITS, ScoutLimits  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

OUT = ROOT / "handover/cursor_final_runtime_qualification"
PRESERVED = OUT / "preserved_attempts"
DURABLE = OUT / "durable_budget"
LEDGER = OUT / "authorization_ledger" / "seals.jsonl"
CODEX = ROOT / "handover/codex_post_audit_integration"
TZ = timezone(timedelta(hours=3, minutes=30))
FRQ_LIMITS = {"train_probe": 256, "development": 200, "reconstruction": 200}
AUTH_KEY = "final-standalone-runtime-qualification"


def main():
    now = datetime.now(TZ).isoformat()
    PRESERVED.mkdir(parents=True, exist_ok=True)

    # Attempt 02 = successful campaign currently under evidence/
    attempt2 = {
        "attempt_id": "frq_campaign_02_success",
        "status": "complete",
        "source": "handover/cursor_final_runtime_qualification/evidence",
        "budget_journal": "evidence/budget/attempts.jsonl",
        "raw": "evidence/FRQ_RAW.json",
        "used": {"train_probe": 256, "reconstruction": 4, "development": 15},
        "wall_s": read_json(OUT / "evidence/FRQ_RAW.json")["active_wall_s"],
        "note": "Complete subprocess receipts retained under evidence/; not wiped by this closure.",
    }
    write_json(PRESERVED / "attempt_02_index.json", attempt2)
    # Copy durable snapshot of attempt-2 journal
    dest2 = PRESERVED / "attempt_02_budget"
    if dest2.exists():
        shutil.rmtree(dest2)
    shutil.copytree(OUT / "evidence/budget", dest2)

    # Attempt 01 was wiped by engineering rmtree; reconstruct from recorded accounting.
    attempt1 = {
        "attempt_id": "frq_campaign_01_failed_identity",
        "status": "RuntimeError",
        "failure": (
            "policy_eval Incompatible run identity; identity produced outside deterministic_cpu"
        ),
        "wiped_by": "run_parent shutil.rmtree(OUT) before retry",
        "reconstructed_used": {
            "train_probe": 256,
            "reconstruction": 4,
            "development": 0,
        },
        "wall_s_approx": 73.07,
        "exact_continuation_before_eval_failure": True,
        "subprocess_stdout_summary": {
            "a1": {"end": 128, "updates": 28, "train_probe": 128},
            "a2_phase1": {"end": 112, "updates": 12, "train_probe": 112},
            "a2_phase2": {"end": 128, "updates": 16, "train_probe": 16, "reconstruction": 4},
            "policy_eval": {"returncode": 1, "error": "ValueError: Incompatible run identity"},
        },
        "note": (
            "Physical journal rows were destroyed by the unauthorized wipe. "
            "Counts reconstructed from contemporaneous FRQ parent/child stdout and RESOURCE_ACCOUNTING."
        ),
        "not_retroactively_authorized": True,
    }
    write_json(PRESERVED / "attempt_01_reconstructed.json", attempt1)

    cumulative = {
        "authorized_ceiling": FRQ_LIMITS,
        "attempt_01_reconstructed": attempt1["reconstructed_used"],
        "attempt_02_journal": attempt2["used"],
        "cumulative": {
            "train_probe": 512,
            "reconstruction": 8,
            "development": 15,
        },
        "excess_train_probe": 256,
        "retroactive_authorization": False,
        "generated_at": now,
    }
    write_json(PRESERVED / "CUMULATIVE_ACCOUNTING.json", cumulative)

    # Seal durable FRQ authorization as exhausted (no new sim spend).
    DURABLE.mkdir(parents=True, exist_ok=True)
    # Synthetic journal reflecting cumulative physical truth for enforcement going forward.
    # Two synthetic settled campaigns totaling 512/8/15 under ceiling bookkeeping that records overspend.
    # Use limits elevated only inside this archival journal? No — keep authorized limits and
    # record that journal exceeds authorization via explicit overspend receipt, not by weakening limits.
    overspend = {
        "kind": "closure_receipt",
        "authorized_limits": FRQ_LIMITS,
        "cumulative_used": cumulative["cumulative"],
        "exceeds_authorization": True,
        "sealed": True,
        "generated_at": now,
    }
    write_json(OUT / "durable_budget/OVERSPEND_CLOSURE.json", overspend)

    # Durable journal with two failed/complete settlements that sum to cumulative used.
    # BudgetJournal rejects remaining < 0, so we cannot load limits=256 with used=512.
    # Keep a read-only accounting file plus an exhausted seal instead.
    auth_digest = __import__("hashlib").sha256(
        json.dumps({
            "authorized_by": "user Authorize Final Standalone Runtime Qualification",
            "ceilings": FRQ_LIMITS,
            "key": AUTH_KEY,
        }, sort_keys=True).encode()
    ).hexdigest()
    ledger = AuthorizationLedger(LEDGER)
    if not ledger.find(authorization_sha256=auth_digest):
        ledger.seal_open(
            authorization_sha256=auth_digest,
            attempt_key=AUTH_KEY,
            interactions=FRQ_LIMITS,
            metadata={"closure": "budget_enforcement", "cumulative_train": 512},
        )
    # Mark exhausted companion
    write_json(OUT / "authorization_ledger/EXHAUSTED.json", {
        "authorization_sha256": auth_digest,
        "attempt_key": AUTH_KEY,
        "remaining_train_probe": 0,
        "cumulative_train_probe": 512,
        "status": "EXHAUSTED_NOT_RETROACTIVELY_AUTHORIZED",
        "generated_at": now,
    })

    # Root-cause / correction report artifacts
    write_json(OUT / "BUDGET_ENFORCEMENT_ROOT_CAUSE.json", {
        "generated_at": now,
        "violation": "cumulative train_probe 512 > authorized 256",
        "root_cause": [
            "Engineering entry run_parent() called shutil.rmtree(OUT), wiping BudgetJournal attempts.jsonl",
            "Authorization check only verified PROJECT_STATE status string; no durable cumulative seal",
            "Retry under the same user authorization reopened a fresh 256 train ceiling",
        ],
        "not_causes": [
            "BudgetJournal itself does charge failed attempts when the journal file is preserved",
            "RQ-2 ScoutAdmission already refused fresh when output still existed",
        ],
        "production_rq2_vulnerability_before_fix": (
            "Deleting runs/rq2/<experiment>/<attempt> allowed the same hash-bound authorization "
            "to admit a second fresh run; durable seal was missing outside the attempt tree"
        ),
        "corrections": [
            "cardx.resources.AuthorizationLedger",
            "scout.admit_scout seals fresh admissions under runs/rq2/.authorization_ledger/",
            "FRQ entry refuses wipe/retry when seal or durable_budget exists; uses durable journal path",
        ],
        "offline_tests": [
            "test_scout_fresh_admission_seal_survives_output_deletion",
            "test_failed_attempt_consumes_budget_and_blocks_exhausted_retry",
        ],
    })

    # Regenerate RQ-2 proposal identity after scout/resources source change
    config = Config(**read_json(CODEX / "RQ2_FRESH_CONFIG_PROPOSAL.json"))
    registry = read_json(CODEX / "RQ2_SCENARIO_REGISTRY_PROPOSAL.json")
    scenario = {
        "outer_replicate_id": "rq2-fresh-outer",
        "member_id": "rq2-fresh-outer",
        "development_panel_id": "rq2-fresh-dev",
        "network_seed": 13001,
        "learner_seed": 13002,
    }
    write_json(OUT / "RQ2_FRESH_CONFIG_PROPOSAL.json", asdict(config))
    write_json(OUT / "RQ2_SCENARIO_REGISTRY_PROPOSAL.json", registry)
    scenario["registry_sha256"] = file_sha256(OUT / "RQ2_SCENARIO_REGISTRY_PROPOSAL.json")
    study_panels(registry, scenario, config)
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID, scenario_contract=scenario,
        )
    identity = json.loads(json.dumps(identity, default=str))
    physical = ScoutLimits(14_400, 60, 24 * GIB, 8 * GIB, 2 * GIB, 2 * GIB, 8 * GIB)
    runner = ROOT / "scripts/run_rq2_300k_scout.py"
    proposal = {
        "status": "UNAPPROVED_PROPOSAL",
        "generated_at": now,
        "invalidates_prior": [
            "handover/codex_post_audit_integration/RQ2_PROPOSAL_IDENTITY.json",
            "handover/cursor_final_runtime_qualification/RQ2_FINAL_AUTHORIZATION_PROPOSAL.json (pre-ledger)",
        ],
        "scenario": scenario,
        "identity": identity,
        "configuration_file_sha256": file_sha256(OUT / "RQ2_FRESH_CONFIG_PROPOSAL.json"),
        "registry_file_sha256": scenario["registry_sha256"],
        "runner_sha256": file_sha256(runner),
        "runner_path": "scripts/run_rq2_300k_scout.py",
        "source_binding": {
            "src/cardx/scout.py": file_sha256(ROOT / "src/cardx/scout.py"),
            "src/cardx/resources.py": file_sha256(ROOT / "src/cardx/resources.py"),
        },
        "output_path_proposed": "runs/rq2/scout/attempt-fresh-postfrq",
        "reward": {
            "id": REFERENCE_REWARD_ID,
            "abi": REWARD_ABI,
            "sha256": identity["reward_sha256"],
            "immutable": True,
        },
        "interactions_requested": dict(LIMITS),
        "resources_proposed": asdict(physical),
        "historical_30k_cost_remains": True,
        "residual_270k_does_not_authorize": True,
        "frq_excess_not_retroactively_authorized": True,
        "rq2_execution_authorized": False,
    }
    write_json(OUT / "RQ2_FINAL_AUTHORIZATION_PROPOSAL.json", proposal)
    write_json(OUT / "RQ2_FINAL_PREFLIGHT.json", {
        "generated_at": now,
        "status": "PREFLIGHT_PASS_NO_SIM_SPEND",
        "authorized_execution": False,
        "identity_digest": {
            "reward_sha256": identity["reward_sha256"],
            "configuration_sha256": identity["configuration_sha256"],
            "scenario_manifest_sha256": identity["scenario_manifest_sha256"],
            "runtime_source_sha256": identity["runtime_source_sha256"],
            "runner_sha256": proposal["runner_sha256"],
            "scout_sha256": proposal["source_binding"]["src/cardx/scout.py"],
            "resources_sha256": proposal["source_binding"]["src/cardx/resources.py"],
        },
    })

    report = f"""# بستن نقض اعمال بودجه FRQ

<div dir=\"rtl\" lang=\"fa\">

**مرز:** <code dir=\"ltr\">WAIT_AT_RQ2_FINAL_EXECUTION_AUTHORIZATION</code>

## علت ریشه‌ای

نقطهٔ ورود مهندسی با <code dir=\"ltr\">shutil.rmtree(OUT)</code> دفتر <code dir=\"ltr\">BudgetJournal</code> را قبل از retry پاک کرد و شمارنده‌ها صفر شدند. بررسی مجوز فقط وضعیت متنی <code dir=\"ltr\">PROJECT_STATE</code> را می‌دید و مهر تجمعی نداشت. بنابراین همان مجوز کاربر دوباره سقف ۲۵۶ train را باز کرد (مجموع ۵۱۲).

<code dir=\"ltr\">BudgetJournal</code> خودش تلاش ناموفق را شارژ می‌کند **اگر فایل journal حفظ شود**. اینجا journal عمداً پاک شد.

## آسیب‌پذیری RQ‑۲ تولید

پذیرش fresh فقط «خروجی استفاده‌نشده» را چک می‌کرد. حذف <code dir=\"ltr\">runs/rq2/&lt;experiment&gt;/&lt;attempt&gt;</code> می‌توانست همان مجوز hash-bound را دوباره fresh کند. اکنون <code dir=\"ltr\">AuthorizationLedger</code> بیرون از درخت attempt مهر می‌زند و حذف output کافی نیست.

## اصلاحات

- <code dir=\"ltr\">cardx.resources.AuthorizationLedger</code>
- مهر در <code dir=\"ltr\">admit_scout</code> برای fresh
- FRQ: ممنوعیت wipe/retry در حضور seal/durable_budget؛ journal بادوام

## آزمون آفلاین

- <code dir=\"ltr\">test_scout_fresh_admission_seal_survives_output_deletion</code> — پاس
- <code dir=\"ltr\">test_failed_attempt_consumes_budget_and_blocks_exhausted_retry</code> — پاس

## حسابداری تجمعی نهایی (بدون مجوز عطف‌به‌ماسبق)

| منبع | train | recon | development |
|---|---:|---:|---:|
| تلاش ۱ (بازسازی‌شده؛ journal پاک‌شده) | ۲۵۶ | ۴ | ۰ |
| تلاش ۲ (journal موجود) | ۲۵۶ | ۴ | ۱۵ |
| **جمع** | **۵۱۲** | **۸** | **۱۵** |
| سقف مجاز | ۲۵۶ | ۲۰۰ | ۲۰۰ |

مصرف مازاد train = ۲۵۶. عطف‌به‌ماسبق **نشده**. RQ‑۲ همچنان NOT_AUTHORIZED. پیشنهاد هویت تازه‌بند بازتولید شد.

شواهد تلاش‌ها: <code dir=\"ltr\">preserved_attempts/</code>

</div>
"""
    (OUT / "BUDGET_ENFORCEMENT_CLOSURE_FA.md").write_text(report, encoding="utf-8")
    print(json.dumps({
        "closure": "ok",
        "cumulative_train": 512,
        "proposal_runtime_source": identity["runtime_source_sha256"],
        "runner": proposal["runner_sha256"],
        "scout": proposal["source_binding"]["src/cardx/scout.py"],
    }, indent=2))


if __name__ == "__main__":
    main()
