"""Bind user authorization to the accepted RQ-2 proposal, admit, and launch production scout."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.config import Config  # noqa: E402
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID, reference_reward_identity  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import LIMITS, ScoutLimits, admit_scout, authorization_ledger  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

PROP_PATH = ROOT / "handover/cursor_final_runtime_qualification/RQ2_FINAL_AUTHORIZATION_PROPOSAL.json"
CFG_PATH = ROOT / "handover/cursor_final_runtime_qualification/RQ2_FRESH_CONFIG_PROPOSAL.json"
REG_PATH = ROOT / "handover/cursor_final_runtime_qualification/RQ2_SCENARIO_REGISTRY_PROPOSAL.json"
RUNNER = ROOT / "scripts/run_rq2_300k_scout.py"
AUTH_DIR = ROOT / "handover/phase_rq2_fresh"
AUTH_PATH = AUTH_DIR / "AUTHORIZATION.json"
RECEIPT_PATH = AUTH_DIR / "AUTHORIZATION_RECEIPT.json"
OWNER_LOCK = ROOT / "runs/rq2/.execution_owner.lock"
TZ = timezone(timedelta(hours=3, minutes=30))
EXPERIMENT = "scout"
ATTEMPT = "attempt-fresh-postfrq"
OUTPUT = f"runs/rq2/{EXPERIMENT}/{ATTEMPT}"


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
        hash_report[name] = {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": got, "ok": got == expected}
        if got != expected:
            errs.append(name)

    reward = reference_reward_identity()
    if reward["composer_sha256"] != prop["reward"]["sha256"] or prop["reward"]["id"] != REFERENCE_REWARD_ID:
        errs.append("reward")

    config = Config(**read_json(CFG_PATH))
    registry = read_json(REG_PATH)
    scenario = {k: v for k, v in prop["scenario"].items() if k != "registry_sha256"}
    if scenario != {
        "outer_replicate_id": "rq2-fresh-outer",
        "member_id": "rq2-fresh-outer",
        "development_panel_id": "rq2-fresh-dev",
        "network_seed": 13001,
        "learner_seed": 13002,
    }:
        errs.append("scenario_fields")
    if registry["blocks"]["rq2-fresh-outer"]["reservation"]["seed"] != 2_000_000:
        errs.append("env_seed")
    if registry["blocks"]["rq2-fresh-dev"]["reservation"]["seed"] != 4_000_000:
        errs.append("dev_seed")
    if prop["interactions_requested"] != LIMITS:
        errs.append("interactions")

    scenario_contract = {**scenario, "registry_sha256": prop["registry_file_sha256"]}
    panels = study_panels(registry, scenario_contract, config)
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID, scenario_contract=scenario_contract,
        )
    live = json.loads(json.dumps(identity, default=str))
    if live != prop["identity"]:
        errs.append("identity")
        identity_diff = {k: {"live": live.get(k), "proposal": prop["identity"].get(k)}
                         for k in sorted(set(live) | set(prop["identity"])) if live.get(k) != prop["identity"].get(k)}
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

    if errs:
        fail("Proposal/runtime verification failed", {
            "errors": errs, "hashes": hash_report, "identity_diff": identity_diff,
            "disk_free_bytes": free, "available_ram_bytes": available,
        })

    now = datetime.now(timezone.utc)
    approval = {
        "version": 1,
        "attempt_id": ATTEMPT,
        "experiment_id": EXPERIMENT,
        "allow_resume": True,
        "authorization_reference": (
            "user Final Authorization for RQ-2 300k Scientific Execution; "
            "bound to handover/cursor_final_runtime_qualification/RQ2_FINAL_AUTHORIZATION_PROPOSAL.json"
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
        "reward_id": REFERENCE_REWARD_ID,
        "interactions": dict(LIMITS),
        "resources": prop["resources_proposed"],
        "proposal_path": PROP_PATH.relative_to(ROOT).as_posix(),
        "proposal_sha256": file_sha256(PROP_PATH),
    }
    return prop, approval, {
        "hashes": hash_report,
        "panels_intervals": panels.intervals,
        "disk_free_bytes": free,
        "available_ram_bytes": available,
        "working_set_bytes": working,
        "peak_working_set_bytes": peak,
        "identity_match": True,
    }


def acquire_owner_lock():
    OWNER_LOCK.parent.mkdir(parents=True, exist_ok=True)
    if OWNER_LOCK.exists():
        existing = OWNER_LOCK.read_text(encoding="utf-8")
        fail("Another execution owner lock exists", existing)
    OWNER_LOCK.write_text(json.dumps({
        "pid": os.getpid(),
        "attempt": ATTEMPT,
        "experiment": EXPERIMENT,
        "started_at": datetime.now(TZ).isoformat(),
        "owner": "cursor-rq2-fresh",
    }, indent=2) + "\n", encoding="utf-8")


def bind_state(approval_hash: str):
    state_path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = read_json(state_path)
    state["updated_at"] = datetime.now(TZ).isoformat()
    state["phase_status"] = "RQ2_300K_EXECUTION_ACTIVE"
    state["next_action"] = "RQ2_300K_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["active_rq2_execution"] = {
        "status": "approved",
        "experiment_id": EXPERIMENT,
        "attempt_id": ATTEMPT,
        "authorization_sha256": approval_hash,
        "authorization_path": AUTH_PATH.relative_to(ROOT).as_posix(),
        "proposal_path": PROP_PATH.relative_to(ROOT).as_posix(),
        "output": OUTPUT,
        "authorized_by": "user Final Authorization for RQ-2 300k Scientific Execution",
        "single_owner": "cursor-rq2-fresh",
    }
    state["authorization_request"] = AUTH_PATH.relative_to(ROOT).as_posix()
    state["current_approved_budget"]["rq2_300k_fresh"] = {
        "train_probe": 300000,
        "development": 24000,
        "reconstruction": 2000,
        "wall_minutes": 240,
        "device": "cpu",
        "authorized_by": "user Final Authorization for RQ-2 300k Scientific Execution",
        "status": "active",
        "independent_of_prior_allowances": True,
    }
    write_json(state_path, state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        "<div dir=\"rtl\" lang=\"fa\">\n\n"
        "**مرز جاری:** اجرای علمی RQ‑۲ ۳۰۰k فعال است.\n\n"
        "مالک واحد اجرا: <code dir=\"ltr\">cursor-rq2-fresh</code>. "
        "تلاش دوم fresh مجاز نیست. Resume فقط با همان مجوز مهرشده.\n\n"
        "</div>\n",
        encoding="utf-8",
    )


def main():
    AUTH_DIR.mkdir(parents=True, exist_ok=True)
    prop, approval, preflight = verify_and_build_approval()
    acquire_owner_lock()
    # Write approval bytes first, then bind digest into PROJECT_STATE (admit requires match).
    AUTH_PATH.write_text(json.dumps(approval, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    approval_hash = file_sha256(AUTH_PATH)
    bind_state(approval_hash)

    # Do NOT call admit_scout here: the production runner performs the only fresh
    # admission/seal. Pre-admission would burn the single-use seal before training.
    ledger = authorization_ledger(ROOT)
    if ledger.find(authorization_sha256=approval_hash) or ledger.find(attempt_key=f"{EXPERIMENT}/{ATTEMPT}"):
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
        "ledger_path": ledger.path.relative_to(ROOT).as_posix(),
        "preflight": preflight,
        "reward_id": REFERENCE_REWARD_ID,
        "reward_abi": REWARD_ABI,
        "runner": RUNNER.relative_to(ROOT).as_posix(),
        "owner_lock": OWNER_LOCK.relative_to(ROOT).as_posix(),
        "historical_30k_preserved": True,
        "frq_512_excess_not_retroactively_authorized": True,
        "admission_owner": "scripts/run_rq2_300k_scout.py",
    }
    write_json(RECEIPT_PATH, receipt)
    write_json(ROOT / "handover/phase_rq2_fresh/PREFLIGHT.json", {
        **preflight,
        "resources_authorized": approval["resources"],
        "interactions_authorized": approval["interactions"],
        "publication_reserve_plus_floor_gib": 26,
    })
    print(json.dumps({
        "bound": True,
        "authorization_sha256": approval_hash,
        "output": OUTPUT,
        "awaiting_runner_admission": True,
    }, indent=2))

    log_path = AUTH_DIR / "execution.log"
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    cmd = [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(AUTH_PATH)]
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"$ {' '.join(cmd)}\n")
        log.flush()
        proc = subprocess.Popen(
            cmd, cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT, text=True,
        )
    write_json(AUTH_DIR / "EXECUTION_PROCESS.json", {
        "pid": proc.pid,
        "cmd": cmd,
        "log": log_path.relative_to(ROOT).as_posix(),
        "started_at": datetime.now(TZ).isoformat(),
    })
    print(json.dumps({"launched": True, "pid": proc.pid, "log": str(log_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
