"""Bind user authorization to the accepted RQ-3 proposal, preflight, and launch production scout.

Does NOT pre-admit: the production runner performs the only fresh admission/seal.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.config import Config  # noqa: E402
from cardx.event_reward import (  # noqa: E402
    CANDIDATE_B_REWARD_ID,
    REWARD_ABI,
    candidate_b_reward_identity,
)
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import LIMITS, ScoutLimits, authorization_ledger  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

PROP_PATH = ROOT / "handover/phase_rq3_reward_b_prep/RQ3_AUTHORIZATION_PROPOSAL.json"
CFG_PATH = ROOT / "handover/phase_rq3_reward_b_prep/RQ3_CONFIG_PROPOSAL.json"
REG_PATH = ROOT / "handover/phase_rq3_reward_b_prep/RQ3_SCENARIO_REGISTRY_PROPOSAL.json"
RUNNER = ROOT / "scripts/run_rq2_300k_scout.py"
AUTH_DIR = ROOT / "handover/phase_rq3_execution"
AUTH_PATH = AUTH_DIR / "AUTHORIZATION.json"
RECEIPT_PATH = AUTH_DIR / "AUTHORIZATION_RECEIPT.json"
OWNER_LOCK = ROOT / "runs/rq3/.execution_owner.lock"
TZ = timezone(timedelta(hours=3, minutes=30))
EXPERIMENT = "scout"
ATTEMPT = "attempt-reward-b-unpaired"
OUTPUT = f"runs/rq3/{EXPERIMENT}/{ATTEMPT}"
EXPECTED_REWARD_SHA = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"


def fail(msg: str, detail=None):
    payload = {"status": "ADMISSION_REJECTED", "reason": msg, "detail": detail}
    AUTH_DIR.mkdir(parents=True, exist_ok=True)
    write_json(AUTH_DIR / "ADMISSION_REJECTION.json", payload)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    raise SystemExit(2)


def verify_and_build_approval():
    prop = read_json(PROP_PATH)
    errs = []
    checks = {
        "configuration_file_sha256": (CFG_PATH, prop["configuration_file_sha256"]),
        "registry_file_sha256": (REG_PATH, prop["registry_file_sha256"]),
        "runner_sha256": (RUNNER, prop["runner_sha256"]),
        "scout": (ROOT / "src/cardx/scout.py", prop["source_binding"]["src/cardx/scout.py"]),
        "resources": (ROOT / "src/cardx/resources.py", prop["source_binding"]["src/cardx/resources.py"]),
    }
    hash_report = {}
    for name, (path, expected) in checks.items():
        got = file_sha256(path)
        hash_report[name] = {
            "path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": got,
            "ok": got == expected,
        }
        if got != expected:
            errs.append(name)

    reward = candidate_b_reward_identity()
    if (
        reward["composer_sha256"] != prop["reward"]["sha256"]
        or prop["reward"]["id"] != CANDIDATE_B_REWARD_ID
        or reward["composer_sha256"] != EXPECTED_REWARD_SHA
    ):
        errs.append("reward")

    config = Config(**read_json(CFG_PATH))
    registry = read_json(REG_PATH)
    scenario = {k: v for k, v in prop["scenario"].items() if k != "registry_sha256"}
    if scenario != {
        "outer_replicate_id": "rq3-b-outer",
        "member_id": "rq3-b-outer",
        "development_panel_id": "rq2-fresh-dev",
        "network_seed": 14001,
        "learner_seed": 14002,
    }:
        errs.append("scenario_fields")
    if registry["blocks"]["rq3-b-outer"]["reservation"]["seed"] != 2_500_000:
        errs.append("env_seed")
    if registry["blocks"]["rq2-fresh-dev"]["reservation"]["seed"] != 4_000_000:
        errs.append("dev_seed")
    if prop["interactions_requested"] != LIMITS:
        errs.append("interactions")
    if prop["output_path_proposed"] != OUTPUT:
        errs.append("output_path")
    if config.seed != 14001:
        errs.append("network_seed_config")

    scenario_contract = {**scenario, "registry_sha256": prop["registry_file_sha256"]}
    panels = study_panels(registry, scenario_contract, config)
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config,
            None,
            reward_mode=REWARD_ABI,
            reward_id=CANDIDATE_B_REWARD_ID,
            scenario_contract=scenario_contract,
        )
    live = json.loads(json.dumps(identity, default=str))
    if live != prop["identity"]:
        errs.append("identity")
        identity_diff = {
            k: {"live": live.get(k), "proposal": prop["identity"].get(k)}
            for k in sorted(set(live) | set(prop["identity"]))
            if live.get(k) != prop["identity"].get(k)
        }
    else:
        identity_diff = None

    ScoutLimits(**prop["resources_proposed"])
    free = shutil.disk_usage(ROOT).free
    available, working, peak = memory_bytes()
    if free < 26 * (1 << 30):
        errs.append("disk_floor")
    if available is not None and available < 2 * (1 << 30):
        errs.append("ram_floor")

    out = ROOT / OUTPUT
    if out.exists():
        errs.append("output_exists")

    # Preserve RQ-2 evidence
    if not (ROOT / "runs/rq2/scout/attempt-fresh-postfrq/result.json").is_file():
        errs.append("rq2_evidence_missing")

    if errs:
        fail(
            "Proposal/runtime verification failed",
            {
                "errors": errs,
                "hashes": hash_report,
                "identity_diff": identity_diff,
                "disk_free_bytes": free,
                "available_ram_bytes": available,
                "proposal_sha256": file_sha256(PROP_PATH),
            },
        )

    now = datetime.now(timezone.utc)
    approval = {
        "version": 1,
        "attempt_id": ATTEMPT,
        "experiment_id": EXPERIMENT,
        "allow_resume": True,
        "authorization_reference": (
            "user Authorize RQ-3 Reward B Scientific Execution; "
            "bound to handover/phase_rq3_reward_b_prep/RQ3_AUTHORIZATION_PROPOSAL.json"
        ),
        "not_before": (now - timedelta(minutes=1)).isoformat(),
        "expires": (now + timedelta(days=7)).isoformat(),
        "output": OUTPUT,
        "runner_sha256": prop["runner_sha256"],
        "configuration": CFG_PATH.relative_to(ROOT).as_posix(),
        "configuration_file_sha256": prop["configuration_file_sha256"],
        "scenario_registry": REG_PATH.relative_to(ROOT).as_posix(),
        "scenario_registry_sha256": prop["registry_file_sha256"],
        "scenario": scenario,
        "identity": prop["identity"],
        "reward_id": CANDIDATE_B_REWARD_ID,
        "interactions": dict(LIMITS),
        "resources": prop["resources_proposed"],
        "proposal_path": PROP_PATH.relative_to(ROOT).as_posix(),
        "proposal_sha256": file_sha256(PROP_PATH),
        "comparison_kind": "exploratory_unpaired",
        "family": "rq3",
    }
    return prop, approval, {
        "hashes": hash_report,
        "panels_intervals": panels.intervals,
        "disk_free_bytes": free,
        "available_ram_bytes": available,
        "working_set_bytes": working,
        "peak_working_set_bytes": peak,
        "identity_match": True,
        "reward_sha256": reward["composer_sha256"],
        "proposal_sha256": file_sha256(PROP_PATH),
    }


def acquire_owner_lock():
    OWNER_LOCK.parent.mkdir(parents=True, exist_ok=True)
    if OWNER_LOCK.exists():
        existing = OWNER_LOCK.read_text(encoding="utf-8")
        fail("Another RQ-3 execution owner lock exists", existing)
    OWNER_LOCK.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "attempt": ATTEMPT,
                "experiment": EXPERIMENT,
                "started_at": datetime.now(TZ).isoformat(),
                "owner": "cursor-rq3-reward-b",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def bind_state(approval_hash: str):
    state_path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = read_json(state_path)
    state["updated_at"] = datetime.now(TZ).isoformat()
    state["phase_status"] = "RQ3_300K_EXECUTION_ACTIVE"
    state["next_action"] = "RQ3_300K_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["acceptance"]["rq3_300k_scout"] = "EXECUTION_AUTHORIZED_ACTIVE"
    state["active_rq3_execution"] = {
        "status": "approved",
        "experiment_id": EXPERIMENT,
        "attempt_id": ATTEMPT,
        "authorization_sha256": approval_hash,
        "authorization_path": AUTH_PATH.relative_to(ROOT).as_posix(),
        "proposal_path": PROP_PATH.relative_to(ROOT).as_posix(),
        "proposal_sha256": file_sha256(PROP_PATH),
        "output": OUTPUT,
        "reward_id": CANDIDATE_B_REWARD_ID,
        "reward_sha256": EXPECTED_REWARD_SHA,
        "authorized_by": "user Authorize RQ-3 Reward B Scientific Execution",
        "single_owner": "cursor-rq3-reward-b",
        "comparison_kind": "exploratory_unpaired",
    }
    state["authorization_request"] = AUTH_PATH.relative_to(ROOT).as_posix()
    state["current_approved_budget"]["rq3_300k_reward_b"] = {
        "train_probe": 300000,
        "development": 24000,
        "reconstruction": 2000,
        "wall_minutes": 240,
        "device": "cpu",
        "authorized_by": "user Authorize RQ-3 Reward B Scientific Execution",
        "status": "active",
        "independent_of_prior_allowances": True,
    }
    # Preserve completed RQ-2 record; do not reopen its seal.
    if isinstance(state.get("active_rq2_execution"), dict):
        state["active_rq2_execution"]["do_not_rerun_or_extend"] = True
        if state["active_rq2_execution"].get("status") == "approved":
            state["active_rq2_execution"]["status"] = "completed_go_exploratory_promising"
    write_json(state_path, state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        "<div dir=\"rtl\" lang=\"fa\">\n\n"
        "**مرز جاری:** اجرای علمی RQ‑۳ ۳۰۰k (Reward B) فعال است.\n\n"
        "مالک واحد اجرا: <code dir=\"ltr\">cursor-rq3-reward-b</code>. "
        "تلاش دوم fresh مجاز نیست. Resume فقط با همان مجوز مهرشده.\n\n"
        "</div>\n",
        encoding="utf-8",
    )


def main():
    AUTH_DIR.mkdir(parents=True, exist_ok=True)
    prop, approval, preflight = verify_and_build_approval()
    acquire_owner_lock()
    AUTH_PATH.write_text(
        json.dumps(approval, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    approval_hash = file_sha256(AUTH_PATH)
    bind_state(approval_hash)

    ledger = authorization_ledger(ROOT, family="rq3")
    if ledger.find(authorization_sha256=approval_hash) or ledger.find(
        attempt_key=f"{EXPERIMENT}/{ATTEMPT}"
    ):
        fail(
            "Authorization ledger already sealed for this attempt; refusing launch",
            {"ledger": ledger.path.as_posix(), "seals": ledger._rows()},
        )

    receipt = {
        "status": "BOUND_PREFLIGHT_OK_AWAITING_RUNNER_ADMISSION",
        "bound_at": datetime.now(TZ).isoformat(),
        "authorization_sha256": approval_hash,
        "authorization_path": AUTH_PATH.relative_to(ROOT).as_posix(),
        "proposal_sha256": file_sha256(PROP_PATH),
        "experiment_id": EXPERIMENT,
        "attempt_id": ATTEMPT,
        "output": OUTPUT,
        "ledger_path": ledger.path.relative_to(ROOT).as_posix()
        if ledger.path.exists() or True
        else None,
        "preflight": preflight,
        "reward_id": CANDIDATE_B_REWARD_ID,
        "reward_abi": REWARD_ABI,
        "reward_sha256": EXPECTED_REWARD_SHA,
        "runner": RUNNER.relative_to(ROOT).as_posix(),
        "owner_lock": OWNER_LOCK.relative_to(ROOT).as_posix(),
        "preserve_rq2_evidence": True,
        "admission_owner": "scripts/run_rq2_300k_scout.py",
        "comparison_kind": "exploratory_unpaired",
    }
    # Normalize ledger path even if file not yet created.
    receipt["ledger_path"] = "runs/rq3/.authorization_ledger/seals.jsonl"
    write_json(RECEIPT_PATH, receipt)
    write_json(
        AUTH_DIR / "PREFLIGHT.json",
        {
            **preflight,
            "resources_authorized": approval["resources"],
            "interactions_authorized": approval["interactions"],
            "publication_reserve_plus_floor_gib": 26,
        },
    )
    print(
        json.dumps(
            {
                "bound": True,
                "authorization_sha256": approval_hash,
                "output": OUTPUT,
                "awaiting_runner_admission": True,
            },
            indent=2,
        )
    )

    log_path = AUTH_DIR / "execution.log"
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    cmd = [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(AUTH_PATH)]
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"$ {' '.join(cmd)}\n")
        log.flush()
        proc = subprocess.Popen(
            cmd, cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT, text=True
        )
    write_json(
        AUTH_DIR / "EXECUTION_PROCESS.json",
        {
            "pid": proc.pid,
            "cmd": cmd,
            "log": log_path.relative_to(ROOT).as_posix(),
            "started_at": datetime.now(TZ).isoformat(),
        },
    )
    print(json.dumps({"launched": True, "pid": proc.pid, "log": str(log_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
