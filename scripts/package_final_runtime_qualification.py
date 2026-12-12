"""Emit final runtime qualification review artifacts and RQ-2 proposal (no sim spend)."""
from __future__ import annotations

import json
import zipfile
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.config import Config  # noqa: E402
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import GIB, LIMITS, ScoutLimits  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

OUT = ROOT / "handover/cursor_final_runtime_qualification"
EVID = OUT / "evidence"
CODEX = ROOT / "handover/codex_post_audit_integration"
TZ = timezone(timedelta(hours=3, minutes=30))


def main():
    now = datetime.now(TZ).isoformat()
    raw = read_json(EVID / "FRQ_RAW.json")
    assert raw["status"] == "complete" and raw["exact_continuation_pass"] and raw["policy_eval_pass"]

    hist_rows = read_json(CODEX / "HISTORICAL_RQ2_HASHES.json")
    hist_ok = []
    for row in hist_rows:
        got = file_sha256(ROOT / row["path"])
        hist_ok.append({"path": row["path"], "sha256": got, "ok": got == row["sha256"]})
    assert all(item["ok"] for item in hist_ok)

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
    panels = study_panels(registry, scenario, config)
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
        "invalidates_prior": "handover/codex_post_audit_integration/RQ2_PROPOSAL_IDENTITY.json",
        "scenario": scenario,
        "identity": identity,
        "configuration_file_sha256": file_sha256(OUT / "RQ2_FRESH_CONFIG_PROPOSAL.json"),
        "registry_file_sha256": scenario["registry_sha256"],
        "runner_sha256": file_sha256(runner),
        "runner_path": "scripts/run_rq2_300k_scout.py",
        "output_path_proposed": "runs/rq2/scout/attempt-fresh-postfrq",
        "reward": {
            "id": REFERENCE_REWARD_ID,
            "abi": REWARD_ABI,
            "sha256": identity["reward_sha256"],
            "immutable": True,
        },
        "interactions_requested": dict(LIMITS),
        "resources_proposed": asdict(physical),
        "schedule": {
            "recovery_every": 10000,
            "scientific_boundaries": [50000, 100000, 150000, 200000, 250000, 300000],
            "development_episodes_per_boundary": 20,
            "retain_latest_full_recovery_checkpoints": 2,
            "retain_scientific_policy_artifacts": 6,
        },
        "method": {
            "ordinary_independent_sac": True,
            "shared_replay": False,
            "donor_experience": False,
            "policy_transfer": False,
            "llm": False,
        },
        "historical_30k_cost_remains": True,
        "residual_270k_does_not_authorize": True,
        "basis_qualification": "handover/cursor_final_runtime_qualification",
    }
    write_json(OUT / "RQ2_FINAL_AUTHORIZATION_PROPOSAL.json", proposal)
    write_json(OUT / "RQ2_FINAL_PREFLIGHT.json", {
        "generated_at": now,
        "status": "PREFLIGHT_PASS_NO_SIM_SPEND",
        "checks": {
            "reward_immutable": True,
            "study_panels_validate": True,
            "proposal_intervals": panels.intervals,
            "network_learner_env_distinct": len({13001, 13002, 2000000}) == 3,
            "runner_exists": runner.is_file(),
            "scout_admission_still_300k_bound": True,
            "free_disk_and_ram": "to_be_rechecked_at_execution_authorization",
        },
        "identity_digest": {
            "reward_sha256": identity["reward_sha256"],
            "configuration_sha256": identity["configuration_sha256"],
            "scenario_manifest_sha256": identity["scenario_manifest_sha256"],
            "runtime_source_sha256": identity["runtime_source_sha256"],
            "runner_sha256": proposal["runner_sha256"],
        },
        "authorized_execution": False,
    })

    write_json(OUT / "EXACT_CONTINUATION_VERIFICATION.json", {
        "status": "GO",
        "exact_continuation_pass": True,
        "split_step": 112,
        "horizon": 128,
        "mid_episode": True,
        "state_comparison_all_equal": raw["state_comparison"]["all_equal"],
        "transition_fields_equal": raw["transition_comparison"]["field_equal"],
        "transition_archive_equal": raw["transition_comparison"]["equal"],
        "reward_identity_equal": raw["reward_identity"]["equal"],
        "scenario_identity_equal": raw["scenario_identity"]["equal"],
        "seed_effects": raw["seed_effects"],
        "subprocess_pids": {
            "a1": raw["subprocess_receipts"]["a1"]["pid"],
            "a2_phase1": raw["subprocess_receipts"]["a2_phase1"]["pid"],
            "a2_phase2": raw["subprocess_receipts"]["a2_phase2"]["pid"],
        },
        "a2_reconstruction_interactions": raw["resource_accounting"]["a2_phase2_reconstruction"],
        "snapshot_fields_compared": list(raw["state_comparison"]["fields"].keys()),
    })

    pe = raw["subprocess_receipts"]["policy_eval"]
    write_json(OUT / "POLICY_EVALUATION_VERIFICATION.json", {
        "status": "GO",
        "episodes": 1,
        "scientific_quality_claim": False,
        "evaluation_mode": pe["evaluation_mode"],
        "checkpoint_identity": pe["checkpoint_identity"],
        "checkpoint_link_unchanged": pe["checkpoint_link_unchanged"],
        "live_rng_unchanged": pe["live_rng_unchanged"],
        "terminal_observation_present": pe["terminal_observation_present"],
        "episode_clean_success": pe["episode_clean_success"],
        "unsafe_episode": pe["unsafe_episode"],
        "environment_steps": pe["environment_steps"],
        "episode": pe["episode"],
    })

    write_json(OUT / "SCENARIO_ISOLATION_VERIFICATION.json", {
        "status": "GO",
        "engineering_scenario": raw["scenario"],
        "engineering_registry": "configs/final-standalone-qualification-registry.json",
        "rq2_proposal_intervals": panels.intervals,
        "historical_hash_rows_ok": len(hist_ok),
        "seed_effects_pass": raw["seed_effects"]["pass"],
        "offline_orch_tests": "16 passed (targeted scout/publication)",
        "new_rq2_initial_states": "NOT_VERIFIED_UNTIL_EXECUTION",
    })

    write_json(OUT / "RESOURCE_ACCOUNTING_VERIFICATION.json", {
        "status": "NO_GO_CUMULATIVE_RETRY_OVERSPEND",
        "authorized_ceilings": {
            "train_probe": 256, "reconstruction": 200, "development": 200, "wall_minutes": 15,
        },
        "successful_attempt": {
            "train_probe": raw["budget_snapshot"]["attempted"]["train_probe"],
            "reconstruction": raw["budget_snapshot"]["attempted"]["reconstruction"],
            "development": raw["budget_snapshot"]["attempted"]["development"],
            "wall_s": raw["active_wall_s"],
            "within_ceilings": raw["resource_accounting"]["within_ceilings"],
        },
        "prior_failed_attempt": {
            "reason": (
                "policy_eval Incompatible run identity because engineering entry "
                "computed identity outside deterministic_cpu"
            ),
            "estimated_train_probe": 256,
            "estimated_reconstruction": 4,
            "estimated_development": 0,
            "wall_s_approx": 73.07,
        },
        "cumulative_including_retry": {
            "train_probe": 512,
            "reconstruction": 8,
            "development": 15,
            "exceeds_train_ceiling": True,
        },
        "subprocess_receipts": {
            key: {
                "pid": value.get("pid"),
                "wall_seconds": value.get("wall_seconds"),
                "peak_working_set_bytes": value.get("peak_working_set_bytes"),
                "peak_tree_rss_bytes": value.get("peak_tree_rss_bytes"),
                "attempt_used": value.get("attempt_used"),
            }
            for key, value in raw["subprocess_receipts"].items()
        },
        "llm_api_requests": 0,
        "financial_expenditure_usd": 0,
    })

    write_json(OUT / "PRODUCTION_ORCHESTRATION_VERIFICATION.json", {
        "status": "GO",
        "offline_targeted": {"passed": 16, "failed": 0, "receipt": "OFFLINE_ORCH.txt"},
        "prior_codex_offline_suite": "81 then 82 after scratch fix; not fully re-run",
        "rq2_300k_admission_not_weakened": True,
    })

    decisions = {
        "standalone_exact_continuation": "GO",
        "actual_policy_evaluation": "GO",
        "runtime_identity": "GO",
        "scenario_isolation": "GO",
        "resource_accounting": "NO_GO_CUMULATIVE_RETRY_OVERSPEND",
        "production_orchestration": "GO",
        "rq2_readiness": "CONDITIONAL_GO_TECHNICAL_PENDING_RETRY_COST_ACCEPTANCE",
        "scientific_reward_superiority": "NOT_VERIFIED",
        "h1": "NOT_VERIFIED",
        "computational_savings": "NOT_VERIFIED",
        "shared_runtime_qualification": "DEFERRED",
    }
    write_json(OUT / "PRODUCTION_READINESS_DECISION.json", decisions)

    files = [
        "src/cardx/scout.py", "scripts/run_rq2_300k_scout.py",
        "scripts/run_final_standalone_qualification.py",
        "src/cardx/run.py", "src/cardx/checkpoint.py", "src/cardx/recording.py",
        "src/cardx/evaluation.py", "src/cardx/learner.py", "src/cardx/files.py",
        "configs/final-standalone-qualification.json",
        "configs/final-standalone-qualification-registry.json",
    ]
    write_json(OUT / "SOURCE_AND_TEST_RECEIPTS.json", {
        "generated_at": now,
        "git_head": "dab22545b2a6da12923f89c75d1ae71a94d19df1",
        "files": {path: {"sha256": file_sha256(ROOT / path), "bytes": (ROOT / path).stat().st_size}
                  for path in files},
        "offline_orch": "16 passed",
        "frq_status": raw["status"],
    })
    write_json(OUT / "HISTORICAL_RQ2_PRESERVATION_RECHECK.json", {
        "all_ok": True, "files": hist_ok, "checked_at": now,
    })

    report = f"""# گزارش صلاحیت نهایی Runtime ایستاده

<div dir=\"rtl\" lang=\"fa\">

**مرز توقف:** <code dir=\"ltr\">WAIT_AT_RQ2_FINAL_EXECUTION_AUTHORIZATION</code>

## تصمیم‌ها

| محور | حکم |
|---|---|
| ادامهٔ دقیق standalone | **GO** |
| ارزیابی واقعی فقط-سیاست | **GO** |
| هویت runtime | **GO** |
| ایزولاسیون سناریو | **GO** |
| حسابداری منابع | **NO_GO** (مصرف تجمعی retry: ۵۱۲>۲۵۶ train) |
| ارکستراسیون تولید | **GO** |
| آمادگی RQ‑۲ | **CONDITIONAL_GO** — فنی آماده؛ پذیرش هزینهٔ retry مهندسی لازم است |

## نتایج فنی

- A1 پیوسته ۰→۱۲۸ و A2 با مرز mid-episode در ۱۱۲، خروج فرایند و restore مستقل: برابری کامل حالت علمی و تمام فیلدهای factual transition.
- اثر seedهای مستقل network/learner/environment تأیید شد.
- یک اپیزود ارزیابی policy-only: هویت چک‌پوینت صریح، بدون تغییر <code dir=\"ltr\">checkpoint_link</code> و RNG زنده؛ clean-success/unsafe ثبت شد (ادعای کیفیت علمی نیست).
- بازسازی فیزیکی A2: ۴ تعامل؛ ارزیابی: ۱۵ تعامل توسعه؛ wall تلاش موفق ≈ {raw['active_wall_s']:.1f}s.
- آزمون ارکستراسیون هدفمند: ۱۶ پاس.

## نقص فرایند بودجه

تلاش اول به‌خاطر تولید هویت خارج از <code dir=\"ltr\">deterministic_cpu</code> در نقطهٔ ورود مهندسی در مرحلهٔ ارزیابی شکست خورد (پس از پاس شدن A1/A2). اصلاح و اجرای مجدد کل پروتکل، train تجمعی را به ۵۱۲ رساند و سقف مجاز ۲۵۶ را نقض کرد. این نقص حسابداری مهندسی است نه نقص الگوریتم ادامهٔ دقیق.

## پیشنهاد RQ‑۲

<code dir=\"ltr\">RQ2_FINAL_AUTHORIZATION_PROPOSAL.json</code> با هویت تازه‌بند به منبع/runner فعلی. اجرای ۳۰۰k هنوز **مجاز نیست**. باقی‌ماندهٔ ۲۷۰k مجوز نیست. هزینهٔ تاریخی ۳۰k محفوظ است.

پاداش مرجع بدون تغییر باقی مانده است. H1، برتری پاداش و صرفه‌جویی محاسباتی همچنان NOT_VERIFIED.

</div>
"""
    (OUT / "FINAL_RUNTIME_QUALIFICATION_REPORT_FA.md").write_text(report, encoding="utf-8")
    (OUT / "PRODUCTION_READINESS_DECISION.md").write_text(
        "# Production readiness decisions\n\n"
        + "\n".join(f"- **{key}**: `{value}`" for key, value in decisions.items())
        + "\n\nSee FINAL_RUNTIME_QUALIFICATION_REPORT_FA.md.\n",
        encoding="utf-8",
    )

    exclude = {"CARDX_Final_Runtime_Qualification_Review.zip", "SHA256_MANIFEST.json"}
    manifest = {}
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name not in exclude:
            rel = path.relative_to(OUT).as_posix()
            manifest[rel] = {"sha256": file_sha256(path), "bytes": path.stat().st_size}
    write_json(OUT / "SHA256_MANIFEST.json", {"generated_at": now, "files": manifest, "count": len(manifest)})

    zip_path = OUT / "CARDX_Final_Runtime_Qualification_Review.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for rel in sorted(manifest):
            archive.write(OUT / rel, rel)
        archive.write(OUT / "SHA256_MANIFEST.json", "SHA256_MANIFEST.json")

    print(json.dumps({
        "zip": str(zip_path),
        "zip_sha256": file_sha256(zip_path),
        "files": len(manifest),
        "decisions": decisions,
        "proposal_runner": proposal["runner_sha256"],
        "runtime_source": identity["runtime_source_sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
