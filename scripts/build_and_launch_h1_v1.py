"""Build fresh H1 matched_v1 authorizations and launch detached independent supervisor."""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from cardx.config import Config  # noqa: E402
from cardx.event_reward import CANDIDATE_B_REWARD_ID, REWARD_ABI, candidate_b_reward_identity  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import LIMITS, ScoutLimits, authorization_ledger  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402
from detached_launch import launch_detached, now_iso  # noqa: E402

OUT = ROOT / "handover" / "phase_h1_execution_v1"
FAILED = ROOT / "handover" / "phase_h1_execution"
CFG = OUT / "H1_CONFIG.json"
REG = OUT / "H1_SCENARIO_REGISTRY.json"
RUNNER = ROOT / "scripts" / "run_h1_matched_arm.py"
SUPERVISOR = ROOT / "scripts" / "supervise_h1_detached.py"
EXPECTED_B = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"
EXPECTED_DONOR = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
NETWORK_SEED = 71001
LEARNER_SEED = 71002
# Must sit above preserved h1-matched-outer (seed 3000000 → effective ..3302000).
TRAIN_SEED = 3_400_000
TRAIN_MEMBER = "h1-matched-outer-v1"
BLOCK_ID = "h1-matched-block-v1"
EXPERIMENT = "matched-v1"
RESOURCES = {
    "wall_seconds": 240 * 60,
    "settle_seconds": 60,
    "min_free_bytes": 24 * (1 << 30),
    "max_scratch_bytes": 8 * (1 << 30),
    "publication_reserve_bytes": 2 * (1 << 30),
    "min_available_ram_bytes": 2 * (1 << 30),
    "max_working_set_bytes": 8 * (1 << 30),
}


def build_registry():
    # Preserve failed block registry; create a new one that keeps historical intervals + old members.
    src = FAILED / "H1_SCENARIO_REGISTRY.json"
    if not src.is_file():
        src = ROOT / "handover/phase_rq3_reward_b_prep/RQ3_SCENARIO_REGISTRY_PROPOSAL.json"
    reg = read_json(src)
    # Keep prior h1-matched-outer as historical preserved entry; add v1 train member.
    reg["blocks"][TRAIN_MEMBER] = {
        "role": "train",
        "reservation": {
            "phase": "train",
            "seed": TRAIN_SEED,
            "start_case": 0,
            "resets": 300001,
            "case_size": 4294965295,
        },
    }
    # Ensure frozen dev panel remains.
    assert "rq2-fresh-dev" in reg["blocks"]
    write_json(REG, reg)
    write_json(CFG, {
        "seed": NETWORK_SEED,
        "steps": 300000,
        "checkpoint_every": 50000,
        "shard_size": 10000,
        "threads": 1,
        "validation_seed": 4000000,
        "validation_episodes": 20,
        "validation_start_case": 0,
        "sac_profile": "legacy",
    })


def make_auth(*, arm, shared_ratio, attempt, identity, cfg_sha, reg_sha, runner_sha, scenario):
    return {
        "version": 1,
        "family": "h1",
        "arm": arm,
        "experimental_block_id": BLOCK_ID,
        "experiment_id": EXPERIMENT,
        "attempt_id": attempt,
        "output": f"runs/h1/{EXPERIMENT}/{attempt}",
        "allow_resume": True,
        "authorization_reference": (
            "user Authorize H1 Detached Scientific Execution Recovery; "
            "quality freeze 9/20 clean and 3/20 unsafe; Control then Treatment; "
            "detached Job-breakaway supervisor"
        ),
        "not_before": datetime.now(timezone.utc).isoformat(),
        "expires": (datetime.now(timezone.utc) + timedelta(days=14)).isoformat(),
        "configuration": str(CFG.relative_to(ROOT)).replace("\\", "/"),
        "configuration_file_sha256": cfg_sha,
        "scenario_registry": str(REG.relative_to(ROOT)).replace("\\", "/"),
        "scenario_registry_sha256": reg_sha,
        "scenario": scenario,
        "matching": {
            "network_seed": NETWORK_SEED,
            "learner_seed": LEARNER_SEED,
            "train_member": TRAIN_MEMBER,
            "train_env_seed": TRAIN_SEED,
            "development_panel_id": "rq2-fresh-dev",
        },
        "identity": identity,
        "reward_id": CANDIDATE_B_REWARD_ID,
        "shared_ratio": shared_ratio,
        "interactions": dict(LIMITS),
        "resources": dict(RESOURCES),
        "runner_sha256": runner_sha,
        "quality_target": {
            "min_clean_successes_per_20": 9,
            "max_unsafe_episodes_per_20": 3,
        },
        "donor": None if shared_ratio == 0.0 else {
            "archive": "runs/rq2/scout/attempt-fresh-postfrq/transitions",
            "content_digest": EXPECTED_DONOR,
        },
        "execution_order": ["control", "treatment"],
        "preserves_failed_block": "handover/phase_h1_execution",
        "failed_control_upper_bound_train_probe": 14200,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    preflight = OUT / "launcher_preflight" / "DETACHED_LAUNCH_VERIFICATION.json"
    if not preflight.is_file() or not read_json(preflight).get("pass"):
        raise SystemExit("Detached launcher preflight must PASS before H1v1 admission")

    # Do not touch failed package.
    if not (FAILED / "CARDX_H1_Scientific_Review.zip").is_file():
        raise SystemExit("Failed H1 review package missing; refuse to proceed without preservation")

    reward = candidate_b_reward_identity()
    if reward["composer_sha256"] != EXPECTED_B:
        raise SystemExit(f"Reward B mismatch: {reward['composer_sha256']}")

    build_registry()
    ScoutLimits(**RESOURCES)
    cfg_sha = file_sha256(CFG)
    reg_sha = file_sha256(REG)
    runner_sha = file_sha256(RUNNER)
    supervisor_sha = file_sha256(SUPERVISOR)

    config = Config(**read_json(CFG))
    registry = read_json(REG)
    scenario = {
        "outer_replicate_id": TRAIN_MEMBER,
        "member_id": TRAIN_MEMBER,
        "development_panel_id": "rq2-fresh-dev",
        "network_seed": NETWORK_SEED,
        "learner_seed": LEARNER_SEED,
    }
    scenario_contract = {**scenario, "registry_sha256": reg_sha}
    panels = study_panels(registry, scenario_contract, config)
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=CANDIDATE_B_REWARD_ID,
            scenario_contract=scenario_contract,
        )
    identity = json.loads(json.dumps(identity, default=str))
    if identity["reward_sha256"] != EXPECTED_B:
        raise SystemExit("identity reward mismatch")

    control_auth = make_auth(
        arm="control", shared_ratio=0.0, attempt="attempt-control",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha, scenario=scenario,
    )
    treatment_auth = make_auth(
        arm="treatment", shared_ratio=0.5, attempt="attempt-treatment",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha, scenario=scenario,
    )
    control_path = OUT / "AUTHORIZATION_CONTROL.json"
    treatment_path = OUT / "AUTHORIZATION_TREATMENT.json"
    write_json(control_path, control_auth)
    write_json(treatment_path, treatment_auth)
    control_hash = file_sha256(control_path)
    treatment_hash = file_sha256(treatment_path)

    freeze = {
        "frozen_at": now_iso(),
        "experimental_block_id": BLOCK_ID,
        "execution_order": ["control", "treatment"],
        "preserves_failed_block": "handover/phase_h1_execution",
        "failed_control_resource_charge_upper_bound": 14200,
        "launcher_preflight": str(preflight.relative_to(ROOT)).replace("\\", "/"),
        "detached_launch_method": read_json(preflight).get("chosen_launch"),
        "rewards": {
            "recipient_b": CANDIDATE_B_REWARD_ID,
            "reward_b_sha256": EXPECTED_B,
            "donor_digest": EXPECTED_DONOR,
        },
        "matching": {
            "network_seed": NETWORK_SEED,
            "learner_seed": LEARNER_SEED,
            "train_member": TRAIN_MEMBER,
            "train_env_seed": TRAIN_SEED,
            "development_panel_id": "rq2-fresh-dev",
        },
        "arms": {
            "control": {"shared_ratio": 0.0, "attempt": "attempt-control", "auth_sha256": control_hash},
            "treatment": {"shared_ratio": 0.5, "attempt": "attempt-treatment", "auth_sha256": treatment_hash},
        },
        "bindings": {
            "configuration_sha256": cfg_sha,
            "registry_sha256": reg_sha,
            "runner_sha256": runner_sha,
            "supervisor_sha256": supervisor_sha,
        },
        "quality_target": {"min_clean": 9, "max_unsafe": 3},
    }
    write_json(OUT / "H1_PROTOCOL_FREEZE.json", freeze)
    write_json(OUT / "AUTHORIZATION_RECEIPTS.json", {
        "generated_at": now_iso(),
        "control": {"path": str(control_path.relative_to(ROOT)).replace("\\", "/"), "sha256": control_hash},
        "treatment": {"path": str(treatment_path.relative_to(ROOT)).replace("\\", "/"), "sha256": treatment_hash},
        "train_seed": panels.partitions["train"][0].seed,
        "system_conditions": {
            "available_ram_bytes": memory_bytes()[0],
            "working_set_bytes": memory_bytes()[1],
            "disk_free_bytes": shutil.disk_usage(ROOT).free,
        },
        "ledger": "runs/h1/.authorization_ledger/seals.jsonl",
        "does_not_reuse_failed_seals": True,
    })

    # Refuse if these exact attempt keys already sealed.
    ledger = authorization_ledger(ROOT, family="h1")
    for key in (f"h1/{EXPERIMENT}/attempt-control", f"h1/{EXPERIMENT}/attempt-treatment"):
        if ledger.find(attempt_key=key):
            raise SystemExit(f"Prior seal exists for {key}; refuse overwrite")

    # Preserve historical failed active record under a side key, then activate v1.
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    if state.get("active_h1_execution"):
        state["historical_h1_execution_failed_v0"] = state["active_h1_execution"]
    state["updated_at"] = now_iso()
    state["phase_status"] = "H1_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["next_action"] = "H1_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["active_h1_execution"] = {
        "status": "approved",
        "experimental_block_id": BLOCK_ID,
        "authorized_by": "user Authorize H1 Detached Scientific Execution Recovery",
        "execution_order": ["control", "treatment"],
        "quality_target": {"min_clean_successes_per_20": 9, "max_unsafe_episodes_per_20": 3},
        "matching": freeze["matching"],
        "evidence": str(OUT.relative_to(ROOT)).replace("\\", "/"),
        "preserves_failed_block": "handover/phase_h1_execution",
        "arms": {
            "control": {
                "authorization_sha256": control_hash,
                "authorization_path": str(control_path.relative_to(ROOT)).replace("\\", "/"),
                "experiment_id": EXPERIMENT,
                "attempt_id": "attempt-control",
                "output": f"runs/h1/{EXPERIMENT}/attempt-control",
                "shared_ratio": 0.0,
            },
            "treatment": {
                "authorization_sha256": treatment_hash,
                "authorization_path": str(treatment_path.relative_to(ROOT)).replace("\\", "/"),
                "experiment_id": EXPERIMENT,
                "attempt_id": "attempt-treatment",
                "output": f"runs/h1/{EXPERIMENT}/attempt-treatment",
                "shared_ratio": 0.5,
            },
        },
        "current_arm": "control",
    }
    acc = state.setdefault("acceptance", {})
    acc["scientific_h1"] = "IN_PROGRESS_DETACHED_V1_NOT_VERIFIED"
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">H1_SCIENTIFIC_EXECUTION_IN_PROGRESS</code>\n\n"
        "بلوک H1 v1 با ناظر detached در حال اجراست (Control سپس Treatment).\n\n"
        "- شواهد: <code dir=\"ltr\">handover/phase_h1_execution_v1/</code>\n"
        "- بلوک شکست‌خورده قبلی حفظ شده: <code dir=\"ltr\">handover/phase_h1_execution/</code>\n"
        "</div>\n",
        encoding="utf-8",
    )

    # Launch independent supervisor via verified breakaway method, then exit.
    prefer = (read_json(preflight).get("chosen_launch") or {}).get("prefer", "breakaway")
    supervisor_log = OUT / "supervisor.log"
    receipt = OUT / "SUPERVISOR_LAUNCH.json"
    cmd = [sys.executable, "-B", "-u", str(SUPERVISOR)]
    info = launch_detached(
        cmd,
        cwd=ROOT,
        log_path=supervisor_log,
        receipt_path=receipt,
        task_name="CARDX_H1_MatchedV1_Supervisor",
        prefer=prefer,
    )
    if not info.get("ok"):
        raise SystemExit(f"Failed to launch detached supervisor: {info}")
    write_json(OUT / "BLOCK_LAUNCH.json", {
        "launched_at": now_iso(),
        "supervisor": info,
        "control_auth": control_hash,
        "treatment_auth": treatment_hash,
        "block_id": BLOCK_ID,
    })
    print(json.dumps({
        "status": "DETACHED_SUPERVISOR_LAUNCHED",
        "supervisor": info,
        "evidence": str(OUT),
        "block_id": BLOCK_ID,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
