"""Build hash-bound Reward C two-arm authorizations and launch detached supervisor."""
from __future__ import annotations

import json
import random
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from cardx.accounting_integrity import (  # noqa: E402
    H1_REWARD_C_BLOCK_ID,
    H1_REWARD_C_PHYSICAL_CEILING,
    H1_REWARD_C_PHYSICAL_INTERACTIONS,
    H1_REWARD_C_SCIENTIFIC_HORIZON,
    H1_REWARD_C_WASTE_ALLOWANCE,
)
from cardx.config import Config  # noqa: E402
from cardx.event_reward import CANDIDATE_C_REWARD_ID, REWARD_ABI, candidate_c_reward_identity  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import ScoutLimits, authorization_ledger  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402
from detached_launch import launch_detached, now_iso  # noqa: E402

OUT = ROOT / "handover" / "phase_reward_c_execution"
PREV_REG = ROOT / "handover" / "phase_h1_execution_v2" / "H1_SCENARIO_REGISTRY.json"
CFG = OUT / "H1_CONFIG.json"
REG = OUT / "H1_SCENARIO_REGISTRY.json"
RUNNER = ROOT / "scripts" / "run_h1_matched_arm.py"
SUPERVISOR = ROOT / "scripts" / "supervise_reward_c_detached.py"
EXPECTED_C = "1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2"
EXPECTED_DONOR = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
NETWORK_SEED = 73001
LEARNER_SEED = 73002
# Reviewed proposal used train=4200000 / dev=4300000, but those effective-seed
# intervals overlap h1-matched-outer-v2 (train seed 4100000, 300001 resets).
# Independence verification remaps to the next free non-overlapping windows.
PROPOSED_TRAIN_SEED = 4_200_000
PROPOSED_DEV_SEED = 4_300_000
TRAIN_SEED = 4_500_000
DEV_SEED = 4_900_000
TRAIN_MEMBER = "h1-reward-c-outer-v0"
DEV_PANEL = "reward-c-dev"
BLOCK_ID = H1_REWARD_C_BLOCK_ID
EXPERIMENT = "reward-c-v0"
RESOURCES = {
    "wall_seconds": 180 * 60,
    "settle_seconds": 60,
    "min_free_bytes": 10 * (1 << 30),
    "max_scratch_bytes": 8 * (1 << 30),
    "publication_reserve_bytes": 2 * (1 << 30),
    "min_available_ram_bytes": 2 * (1 << 30),
    "max_working_set_bytes": 8 * (1 << 30),
}


def build_registry():
    reg = read_json(PREV_REG)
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
    reg["blocks"][DEV_PANEL] = {
        "role": "development",
        "reservation": {
            "phase": "val",
            "seed": DEV_SEED,
            "start_case": 0,
            "resets": 20,
            "case_size": 100,
        },
    }
    write_json(REG, reg)
    write_json(CFG, {
        "seed": NETWORK_SEED,
        "steps": 300000,
        "checkpoint_every": 50000,
        "shard_size": 10000,
        "threads": 1,
        "validation_seed": DEV_SEED,
        "validation_episodes": 20,
        "validation_start_case": 0,
        "sac_profile": "legacy",
    })


def make_auth(*, arm, shared_ratio, attempt, identity, cfg_sha, reg_sha, runner_sha, scenario, execution_order):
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
            "user Authorize Reward C Transfer Experiment; "
            "two-arm O vs F exploratory cross-reward transfer screen; "
            "dual ceiling 300k scientific + 2k waste; development 36k; wall 180 min/arm; "
            "quality freeze 9/20 clean and 3/20 unsafe"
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
            "development_panel_id": DEV_PANEL,
        },
        "identity": identity,
        "reward_id": CANDIDATE_C_REWARD_ID,
        "shared_ratio": shared_ratio,
        "scientific_committed_horizon": H1_REWARD_C_SCIENTIFIC_HORIZON,
        "recovery_waste_allowance": H1_REWARD_C_WASTE_ALLOWANCE,
        "physical_training_ceiling": H1_REWARD_C_PHYSICAL_CEILING,
        "interactions": dict(H1_REWARD_C_PHYSICAL_INTERACTIONS),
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
        "execution_order": execution_order,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    reward = candidate_c_reward_identity()
    if reward["composer_sha256"] != EXPECTED_C or reward["reward_id"] != CANDIDATE_C_REWARD_ID:
        raise SystemExit(f"Reward C identity mismatch: {reward}")

    # Preflight resource gates
    avail, _, _ = memory_bytes()
    free = shutil.disk_usage(ROOT).free
    if avail is not None and avail < RESOURCES["min_available_ram_bytes"]:
        raise SystemExit(f"Insufficient available RAM: {avail}")
    if free < RESOURCES["min_free_bytes"]:
        raise SystemExit(f"Insufficient free disk: {free}")

    write_json(OUT / "SEED_INDEPENDENCE_REMAP.json", {
        "generated_at": now_iso(),
        "proposed": {
            "train_env_seed": PROPOSED_TRAIN_SEED,
            "development_panel_seed": PROPOSED_DEV_SEED,
        },
        "effective": {
            "train_env_seed": TRAIN_SEED,
            "development_panel_seed": DEV_SEED,
            "network_seed": NETWORK_SEED,
            "learner_seed": LEARNER_SEED,
        },
        "reason": (
            "study_panels isolation rejects effective-seed overlap with existing registry "
            "train block h1-matched-outer-v2 (seed 4100000, 300001 resets ⇒ span through ~4402000). "
            "Proposed 4200000/4300000 fall inside that span. Remapped to 4500000/4900000 "
            "to preserve independence without changing network/learner seeds."
        ),
        "network_learner_unchanged": True,
    })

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
        "development_panel_id": DEV_PANEL,
        "network_seed": NETWORK_SEED,
        "learner_seed": LEARNER_SEED,
    }
    scenario_contract = {**scenario, "registry_sha256": reg_sha}
    panels = study_panels(registry, scenario_contract, config)
    if panels.partitions["train"][0].seed != TRAIN_SEED:
        raise SystemExit("Train seed mismatch")
    if panels.partitions["development"][0].seed != DEV_SEED:
        raise SystemExit("Development panel seed mismatch")

    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=CANDIDATE_C_REWARD_ID,
            scenario_contract=scenario_contract,
        )
    identity = json.loads(json.dumps(identity, default=str))
    if identity["reward_sha256"] != EXPECTED_C:
        raise SystemExit("identity reward mismatch")

    # Randomize arm order before observing results.
    order = ["treatment", "control"]
    random.SystemRandom().shuffle(order)
    write_json(OUT / "ARM_EXECUTION_ORDER.json", {
        "generated_at": now_iso(),
        "execution_order": order,
        "mapping": {"control": "O_independent", "treatment": "F_shared"},
        "randomization": "SystemRandom.shuffle before launch",
    })

    treatment_auth = make_auth(
        arm="treatment", shared_ratio=0.5, attempt="attempt-treatment",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha,
        scenario=scenario, execution_order=order,
    )
    control_auth = make_auth(
        arm="control", shared_ratio=0.0, attempt="attempt-control",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha,
        scenario=scenario, execution_order=order,
    )
    treatment_path = OUT / "AUTHORIZATION_TREATMENT.json"
    control_path = OUT / "AUTHORIZATION_CONTROL.json"
    write_json(treatment_path, treatment_auth)
    write_json(control_path, control_auth)
    treatment_hash = file_sha256(treatment_path)
    control_hash = file_sha256(control_path)

    freeze = {
        "frozen_at": now_iso(),
        "experimental_block_id": BLOCK_ID,
        "classification": "EXPLORATORY_CROSS_REWARD_TRANSFER_SCREEN",
        "execution_order": order,
        "matching": {
            "network_seed": NETWORK_SEED,
            "learner_seed": LEARNER_SEED,
            "train_member": TRAIN_MEMBER,
            "train_env_seed": TRAIN_SEED,
            "development_panel_id": DEV_PANEL,
            "development_panel_seed": DEV_SEED,
        },
        "rewards": {
            "recipient_c": CANDIDATE_C_REWARD_ID,
            "reward_c_sha256": EXPECTED_C,
            "donor_digest": EXPECTED_DONOR,
        },
        "dual_ceilings": {
            "scientific_committed_horizon": H1_REWARD_C_SCIENTIFIC_HORIZON,
            "recovery_waste_allowance": H1_REWARD_C_WASTE_ALLOWANCE,
            "physical_training_ceiling": H1_REWARD_C_PHYSICAL_CEILING,
            "interactions": H1_REWARD_C_PHYSICAL_INTERACTIONS,
        },
        "quality_target": {"min_clean": 9, "max_unsafe": 3},
        "bindings": {
            "configuration_sha256": cfg_sha,
            "registry_sha256": reg_sha,
            "runner_sha256": runner_sha,
            "supervisor_sha256": supervisor_sha,
            "treatment_auth_sha256": treatment_hash,
            "control_auth_sha256": control_hash,
            "train_seed_verified": panels.partitions["train"][0].seed,
            "development_seed_verified": panels.partitions["development"][0].seed,
        },
        "scientific_limitation_preserved": {
            "donor_label_near_equality_frac": 0.9873,
            "quadratic_activation_frac": 0.0119,
            "stall_activation_frac": 0.0008,
        },
    }
    write_json(OUT / "REWARD_C_PROTOCOL_FREEZE.json", freeze)
    write_json(OUT / "AUTHORIZATION_RECEIPTS.json", {
        "generated_at": now_iso(),
        "treatment": {"path": str(treatment_path.relative_to(ROOT)).replace("\\", "/"), "sha256": treatment_hash},
        "control": {"path": str(control_path.relative_to(ROOT)).replace("\\", "/"), "sha256": control_hash},
        "system_conditions": {
            "available_ram_bytes": memory_bytes()[0],
            "working_set_bytes": memory_bytes()[1],
            "disk_free_bytes": free,
        },
        "ledger": "runs/h1/.authorization_ledger/seals.jsonl",
    })

    ledger = authorization_ledger(ROOT, family="h1")
    for key in (f"h1/{EXPERIMENT}/attempt-treatment", f"h1/{EXPERIMENT}/attempt-control"):
        if ledger.find(attempt_key=key):
            raise SystemExit(f"Prior seal exists for {key}; refuse overwrite")

    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    state["updated_at"] = now_iso()
    state["phase_status"] = "REWARD_C_TRANSFER_EXECUTION_IN_PROGRESS"
    state["next_action"] = "REWARD_C_TRANSFER_EXECUTION_IN_PROGRESS"
    state["active_h1_execution"] = {
        "status": "approved",
        "experimental_block_id": BLOCK_ID,
        "authorized_by": "user Authorize Reward C Transfer Experiment",
        "classification": "EXPLORATORY_CROSS_REWARD_TRANSFER_SCREEN",
        "execution_order": order,
        "quality_target": {"min_clean_successes_per_20": 9, "max_unsafe_episodes_per_20": 3},
        "matching": freeze["matching"],
        "dual_ceilings": freeze["dual_ceilings"],
        "evidence": str(OUT.relative_to(ROOT)).replace("\\", "/"),
        "arms": {
            "treatment": {
                "authorization_sha256": treatment_hash,
                "authorization_path": str(treatment_path.relative_to(ROOT)).replace("\\", "/"),
                "experiment_id": EXPERIMENT,
                "attempt_id": "attempt-treatment",
                "output": f"runs/h1/{EXPERIMENT}/attempt-treatment",
                "shared_ratio": 0.5,
                "label": "F_shared",
            },
            "control": {
                "authorization_sha256": control_hash,
                "authorization_path": str(control_path.relative_to(ROOT)).replace("\\", "/"),
                "experiment_id": EXPERIMENT,
                "attempt_id": "attempt-control",
                "output": f"runs/h1/{EXPERIMENT}/attempt-control",
                "shared_ratio": 0.0,
                "label": "O_independent",
            },
        },
        "current_arm": order[0],
    }
    acc = state.setdefault("acceptance", {})
    acc["reward_c_execution"] = "IN_PROGRESS"
    acc["reward_c_protocol_design"] = "PROVISIONALLY_ACCEPTED"
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">REWARD_C_TRANSFER_EXECUTION_IN_PROGRESS</code>\n\n"
        "آزمایش انتقال اکتشافی Reward C (O در برابر F) در حال اجرا است.\n\n"
        "</div>\n",
        encoding="utf-8",
    )

    info = launch_detached(
        [sys.executable, "-B", "-u", str(SUPERVISOR)],
        cwd=ROOT,
        log_path=OUT / "supervisor.log",
        receipt_path=OUT / "SUPERVISOR_LAUNCH.json",
        task_name="CARDX_RewardC_Transfer_Supervisor",
        prefer="breakaway",
    )
    if not info.get("ok"):
        raise SystemExit(f"Failed to launch detached supervisor: {info}")
    write_json(OUT / "BLOCK_LAUNCH.json", {
        "launched_at": now_iso(),
        "supervisor": info,
        "treatment_auth": treatment_hash,
        "control_auth": control_hash,
        "block_id": BLOCK_ID,
        "execution_order": order,
        "first_arm": order[0],
    })
    print(json.dumps({
        "status": "DETACHED_SUPERVISOR_LAUNCHED",
        "order": order,
        "launch": info,
        "evidence": str(OUT),
    }, indent=2))


if __name__ == "__main__":
    main()
