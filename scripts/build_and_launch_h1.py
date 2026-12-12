"""Build H1 matched-block authorizations, freeze protocol, seal PROJECT_STATE, launch Control then Treatment."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.config import Config  # noqa: E402
from cardx.event_reward import CANDIDATE_B_REWARD_ID, REWARD_ABI, candidate_b_reward_identity  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import LIMITS, ScoutLimits, authorization_ledger  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

OUT = ROOT / "handover/phase_h1_execution"
CFG = OUT / "H1_CONFIG.json"
REG = OUT / "H1_SCENARIO_REGISTRY.json"
RUNNER = ROOT / "scripts/run_h1_matched_arm.py"
TZ = timezone(timedelta(hours=3, minutes=30))
EXPECTED_B = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"
EXPECTED_DONOR = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
RESOURCES = {
    "wall_seconds": 240 * 60,
    "settle_seconds": 60,
    "min_free_bytes": 24 * (1 << 30),
    "max_scratch_bytes": 8 * (1 << 30),
    "publication_reserve_bytes": 2 * (1 << 30),
    "min_available_ram_bytes": 2 * (1 << 30),
    "max_working_set_bytes": 8 * (1 << 30),
}


def now_iso():
    return datetime.now(TZ).isoformat()


def build_identity(config, scenario_contract):
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=CANDIDATE_B_REWARD_ID,
            scenario_contract=scenario_contract,
        )
    return json.loads(json.dumps(identity, default=str))


def make_auth(*, arm: str, shared_ratio: float, attempt: str, identity: dict,
              cfg_sha: str, reg_sha: str, runner_sha: str, scenario: dict) -> dict:
    return {
        "version": 1,
        "family": "h1",
        "arm": arm,
        "experimental_block_id": "h1-matched-block-v0",
        "experiment_id": "matched",
        "attempt_id": attempt,
        "output": f"runs/h1/matched/{attempt}",
        "allow_resume": True,
        "authorization_reference": (
            "user Authorize H1 Scientific Execution: Shared Experience vs Independent SAC; "
            "quality freeze 9/20 clean and 3/20 unsafe; Control then Treatment"
        ),
        "not_before": datetime.now(timezone.utc).isoformat(),
        "expires": (datetime.now(timezone.utc) + timedelta(days=14)).isoformat(),
        "configuration": str(CFG.relative_to(ROOT)).replace("\\", "/"),
        "configuration_file_sha256": cfg_sha,
        "scenario_registry": str(REG.relative_to(ROOT)).replace("\\", "/"),
        "scenario_registry_sha256": reg_sha,
        "scenario": scenario,
        "identity": identity,
        "reward_id": CANDIDATE_B_REWARD_ID,
        "shared_ratio": shared_ratio,
        "interactions": dict(LIMITS),
        "resources": dict(RESOURCES),
        "runner_sha256": runner_sha,
        "quality_target": {
            "min_clean_successes_per_20": 9,
            "max_unsafe_episodes_per_20": 3,
            "supersedes_proposal_screen": "proposal had 5/4; user authorization freezes 9/3",
        },
        "donor": None if shared_ratio == 0.0 else {
            "archive": "runs/rq2/scout/attempt-fresh-postfrq/transitions",
            "content_digest": EXPECTED_DONOR,
            "reward_a_sha256": "7544cdd475c4d77610938a0ba862e5820045e7157cc52a5b55b73bd5ce351809",
        },
        "execution_order": ["control", "treatment"],
    }


def freeze_protocol(cfg_sha, reg_sha, runner_sha, control_auth, treatment_auth):
    freeze = {
        "frozen_at": now_iso(),
        "experimental_block_id": "h1-matched-block-v0",
        "execution_order": ["control", "treatment"],
        "material_authorization_overrides_vs_prior_proposal": {
            "quality_target": {
                "prior_proposal": {"min_clean": 5, "max_unsafe": 4},
                "authorized_frozen": {"min_clean": 9, "max_unsafe": 3},
                "reason": "user H1 Scientific Execution authorization section 8",
            }
        },
        "rewards": {
            "donor_a": "fixed_task_v0__progress_clip025_v0",
            "recipient_b": CANDIDATE_B_REWARD_ID,
            "reward_b_sha256": EXPECTED_B,
            "donor_digest": EXPECTED_DONOR,
        },
        "matching": {
            "network_seed": 61001,
            "learner_seed": 61002,
            "train_member": "h1-matched-outer",
            "train_env_seed": 3000000,
            "development_panel_id": "rq2-fresh-dev",
            "sac_profile": "legacy",
            "batch_size": 256,
        },
        "arms": {
            "control": {"shared_ratio": 0.0, "attempt": "attempt-control", "auth_sha256": sha256(
                json.dumps(control_auth, sort_keys=True).encode()).hexdigest()},
            "treatment": {"shared_ratio": 0.5, "attempt": "attempt-treatment", "auth_sha256": sha256(
                json.dumps(treatment_auth, sort_keys=True).encode()).hexdigest()},
        },
        "horizons": {"train_probe_per_arm": 300000, "boundaries": list(range(50000, 300001, 50000)),
                     "recovery_every": 10000},
        "ceilings_per_arm": dict(LIMITS),
        "resources_per_arm": RESOURCES,
        "bindings": {
            "configuration_sha256": cfg_sha,
            "registry_sha256": reg_sha,
            "runner_sha256": runner_sha,
        },
        "do_not": [
            "reuse RQ-3 as control",
            "actor_critic_transfer",
            "adaptive_shared_ratio",
            "llm",
            "held_out",
            "automatic_budget_increase",
            "second_attempt_per_arm",
        ],
    }
    write_json(OUT / "H1_PROTOCOL_FREEZE.json", freeze)
    return freeze


def update_state(control_path, treatment_path, control_hash, treatment_hash):
    path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = read_json(path)
    state["updated_at"] = now_iso()
    state["phase_status"] = "H1_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["next_action"] = "H1_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["active_h1_execution"] = {
        "status": "approved",
        "experimental_block_id": "h1-matched-block-v0",
        "authorized_by": "user Authorize H1 Scientific Execution: Shared Experience vs Independent SAC",
        "execution_order": ["control", "treatment"],
        "quality_target": {"min_clean_successes_per_20": 9, "max_unsafe_episodes_per_20": 3},
        "arms": {
            "control": {
                "authorization_sha256": control_hash,
                "authorization_path": str(control_path.relative_to(ROOT)).replace("\\", "/"),
                "experiment_id": "matched",
                "attempt_id": "attempt-control",
                "output": "runs/h1/matched/attempt-control",
                "shared_ratio": 0.0,
            },
            "treatment": {
                "authorization_sha256": treatment_hash,
                "authorization_path": str(treatment_path.relative_to(ROOT)).replace("\\", "/"),
                "experiment_id": "matched",
                "attempt_id": "attempt-treatment",
                "output": "runs/h1/matched/attempt-treatment",
                "shared_ratio": 0.5,
            },
        },
        "current_arm": "control",
    }
    acc = state.setdefault("acceptance", {})
    acc["scientific_h1"] = "IN_PROGRESS_NOT_VERIFIED"
    write_json(path, state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">H1_SCIENTIFIC_EXECUTION_IN_PROGRESS</code>\n\n"
        "بلوک جفت‌شده H1 در حال اجراست (Control سپس Treatment). درخواست تأیید میانی نکنید مگر رسیدن به سقف سخت یا نقص علمی/مهندسی.\n\n"
        "- پروتکل: <code dir=\"ltr\">handover/phase_h1_execution/H1_PROTOCOL_FREEZE.json</code>\n"
        "</div>\n",
        encoding="utf-8",
    )


def launch(auth_path: Path, *, resume=False):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    cmd = [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(auth_path)]
    if resume:
        cmd.append("--resume")
    return subprocess.Popen(cmd, cwd=str(ROOT), env=env)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # Conflict note vs prior proposal quality screen is mandatory before spend.
    reward = candidate_b_reward_identity()
    if reward["composer_sha256"] != EXPECTED_B:
        raise SystemExit(f"Reward B sha mismatch: {reward['composer_sha256']}")
    cfg_sha = file_sha256(CFG)
    reg_sha = file_sha256(REG)
    # Runner hash after this file exists; compute now.
    runner_sha = file_sha256(RUNNER)
    ScoutLimits(**RESOURCES)  # validate ceilings

    config = Config(**read_json(CFG))
    registry = read_json(REG)
    scenario = {
        "outer_replicate_id": "h1-matched-outer",
        "member_id": "h1-matched-outer",
        "development_panel_id": "rq2-fresh-dev",
        "network_seed": 61001,
        "learner_seed": 61002,
    }
    scenario_contract = {**scenario, "registry_sha256": reg_sha}
    panels = study_panels(registry, scenario_contract, config)
    identity = build_identity(config, scenario_contract)
    if identity["reward_sha256"] != EXPECTED_B:
        raise SystemExit("Identity reward sha mismatch")

    control_auth = make_auth(
        arm="control", shared_ratio=0.0, attempt="attempt-control",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha, scenario=scenario,
    )
    treatment_auth = make_auth(
        arm="treatment", shared_ratio=0.5, attempt="attempt-treatment",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha, scenario=scenario,
    )
    # Write auth files then recompute hashes of file bytes (admit uses file sha)
    control_path = OUT / "AUTHORIZATION_CONTROL.json"
    treatment_path = OUT / "AUTHORIZATION_TREATMENT.json"
    write_json(control_path, control_auth)
    write_json(treatment_path, treatment_auth)
    # Re-bind runner_sha into auth if needed — already set.
    control_hash = file_sha256(control_path)
    treatment_hash = file_sha256(treatment_path)

    freeze = freeze_protocol(cfg_sha, reg_sha, runner_sha, control_auth, treatment_auth)
    # Fix freeze arm hashes to file digests
    freeze["arms"]["control"]["auth_sha256"] = control_hash
    freeze["arms"]["treatment"]["auth_sha256"] = treatment_hash
    write_json(OUT / "H1_PROTOCOL_FREEZE.json", freeze)

    write_json(OUT / "AUTHORIZATION_RECEIPTS.json", {
        "generated_at": now_iso(),
        "control": {"path": str(control_path.relative_to(ROOT)).replace("\\", "/"), "sha256": control_hash},
        "treatment": {"path": str(treatment_path.relative_to(ROOT)).replace("\\", "/"),
                      "sha256": treatment_hash},
        "quality_target_frozen": {"min_clean": 9, "max_unsafe": 3},
        "execution_order": ["control", "treatment"],
        "dev_panel": "rq2-fresh-dev",
        "train_seed": panels.partitions["train"][0].seed,
        "system_conditions": {
            "available_ram_bytes": memory_bytes()[0],
            "working_set_bytes": memory_bytes()[1],
            "disk_free_bytes": shutil.disk_usage(ROOT).free,
        },
        "ledger": "runs/h1/.authorization_ledger/seals.jsonl",
    })

    # Ensure no prior H1 seals for these attempt keys if somehow present under wrong digest
    ledger = authorization_ledger(ROOT, family="h1")
    if ledger.find(attempt_key="h1/matched/attempt-control") or ledger.find(
            attempt_key="h1/matched/attempt-treatment"):
        raise SystemExit("Prior H1 arm seals exist; refusing automatic overwrite")

    update_state(control_path, treatment_path, control_hash, treatment_hash)

    print(json.dumps({
        "status": "LAUNCHING_CONTROL",
        "control_auth": control_hash,
        "treatment_auth": treatment_hash,
        "identity_reward": identity["reward_sha256"],
        "train_seed": panels.partitions["train"][0].seed,
    }, indent=2))

    # Launch Control only here; Treatment waits until Control completes.
    log = OUT / "control_run.log"
    with log.open("w", encoding="utf-8") as stream:
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
        proc = subprocess.Popen(
            [sys.executable, "-B", "-u", str(RUNNER), "--authorization", str(control_path)],
            cwd=str(ROOT), env=env, stdout=stream, stderr=subprocess.STDOUT,
        )
    write_json(OUT / "CONTROL_LAUNCH.json", {
        "pid": proc.pid, "started_at": now_iso(), "log": str(log.relative_to(ROOT)).replace("\\", "/"),
        "authorization": str(control_path.relative_to(ROOT)).replace("\\", "/"),
    })
    print(json.dumps({"control_pid": proc.pid, "log": str(log)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
