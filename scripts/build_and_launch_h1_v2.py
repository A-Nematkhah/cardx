"""Build hash-bound H1 Block 2 authorizations and launch detached Treatment→Control supervisor."""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from cardx.accounting_integrity import (  # noqa: E402
    H1_BLOCK2_PHYSICAL_INTERACTIONS,
    H1_BLOCK2_PHYSICAL_CEILING,
    H1_BLOCK2_SCIENTIFIC_HORIZON,
    H1_BLOCK2_WASTE_ALLOWANCE,
)
from cardx.config import Config  # noqa: E402
from cardx.event_reward import CANDIDATE_B_REWARD_ID, REWARD_ABI, candidate_b_reward_identity  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import ScoutLimits, authorization_ledger  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402
from detached_launch import launch_detached, now_iso  # noqa: E402

OUT = ROOT / "handover" / "phase_h1_execution_v2"
PREV = ROOT / "handover" / "phase_h1_execution_v1"
CLOSURE = ROOT / "handover" / "phase_h1_review_closure"
CFG = OUT / "H1_CONFIG.json"
REG = OUT / "H1_SCENARIO_REGISTRY.json"
RUNNER = ROOT / "scripts" / "run_h1_matched_arm.py"
SUPERVISOR = ROOT / "scripts" / "supervise_h1_block2_detached.py"
EXPECTED_B = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"
EXPECTED_DONOR = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
NETWORK_SEED = 72001
LEARNER_SEED = 72002
# Must avoid Block1 v1 (..3702000) and frozen rq2-fresh-dev (4000000..4000019).
TRAIN_SEED = 4_100_000
TRAIN_MEMBER = "h1-matched-outer-v2"
BLOCK_ID = "h1-matched-block-v2"
EXPERIMENT = "matched-v2"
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
    src = PREV / "H1_SCENARIO_REGISTRY.json"
    if not src.is_file():
        src = ROOT / "handover/phase_rq3_reward_b_prep/RQ3_SCENARIO_REGISTRY_PROPOSAL.json"
    reg = read_json(src)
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
            "user Authorize H1 Block 2 Scientific Replication; "
            "Treatment then Control; dual ceiling 300k scientific + 2k waste allowance; "
            "quality freeze 9/20 clean and 3/20 unsafe; measured checkpoint cost profiles"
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
        "scientific_committed_horizon": H1_BLOCK2_SCIENTIFIC_HORIZON,
        "recovery_waste_allowance": H1_BLOCK2_WASTE_ALLOWANCE,
        "physical_training_ceiling": H1_BLOCK2_PHYSICAL_CEILING,
        "interactions": dict(H1_BLOCK2_PHYSICAL_INTERACTIONS),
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
        "execution_order": ["treatment", "control"],
        "preserves_block1": "handover/phase_h1_execution_v1",
        "preserves_failed_v0": "handover/phase_h1_execution",
        "block1_physical_known_minimum_treatment": 300617,
        "block1_unauthorized_excess_preserved": 617,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not (CLOSURE / "H1_INDEPENDENT_REVIEW_CLOSURE_FA.md").is_file():
        raise SystemExit("Block 1 closure package missing")
    if not (PREV / "CARDX_H1_Scientific_Review.zip").is_file():
        raise SystemExit("Block 1 review ZIP missing")

    # Historical pause uncertainty note (append-only).
    write_json(OUT / "HISTORICAL_PAUSE_PHYSICAL_UNCERTAINTY.json", {
        "generated_at": now_iso(),
        "block1_known_minimum_physical_train": 300617,
        "status": "KNOWN_MINIMUM_NOT_EXACT_TOTAL",
        "note": (
            "Matching checkpoint_link and durable transition heads at the Block 1 40k pause "
            "do not alone prove zero uncommitted physical interactions without complete buffer "
            "flush and independent physical-counter evidence. Retain unknown additional physical "
            "consumption for that historical pause. Do not treat 300617 as an exact total."
        ),
        "does_not_retroactively_authorize_excess_617": True,
    })

    reward = candidate_b_reward_identity()
    if reward["composer_sha256"] != EXPECTED_B or reward["reward_id"] != CANDIDATE_B_REWARD_ID:
        raise SystemExit(f"Reward B identity mismatch: {reward}")

    build_registry()
    ScoutLimits(**RESOURCES)
    avail, _, _ = memory_bytes()
    if avail is not None and avail < RESOURCES["min_available_ram_bytes"]:
        raise SystemExit(f"Insufficient available RAM for admission: {avail}")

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

    treatment_auth = make_auth(
        arm="treatment", shared_ratio=0.5, attempt="attempt-treatment",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha, scenario=scenario,
    )
    control_auth = make_auth(
        arm="control", shared_ratio=0.0, attempt="attempt-control",
        identity=identity, cfg_sha=cfg_sha, reg_sha=reg_sha, runner_sha=runner_sha, scenario=scenario,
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
        "execution_order": ["treatment", "control"],
        "matching": {
            "network_seed": NETWORK_SEED,
            "learner_seed": LEARNER_SEED,
            "train_member": TRAIN_MEMBER,
            "train_env_seed": TRAIN_SEED,
            "development_panel_id": "rq2-fresh-dev",
        },
        "rewards": {
            "recipient_b": CANDIDATE_B_REWARD_ID,
            "reward_b_sha256": EXPECTED_B,
            "donor_digest": EXPECTED_DONOR,
        },
        "dual_ceilings": {
            "scientific_committed_horizon": H1_BLOCK2_SCIENTIFIC_HORIZON,
            "recovery_waste_allowance": H1_BLOCK2_WASTE_ALLOWANCE,
            "physical_training_ceiling": H1_BLOCK2_PHYSICAL_CEILING,
            "interactions": H1_BLOCK2_PHYSICAL_INTERACTIONS,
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
        },
        "preserves": {
            "block1": "handover/phase_h1_execution_v1",
            "failed_v0": "handover/phase_h1_execution",
            "closure": "handover/phase_h1_review_closure",
        },
    }
    write_json(OUT / "H1_BLOCK2_PROTOCOL_FREEZE.json", freeze)
    write_json(OUT / "AUTHORIZATION_RECEIPTS.json", {
        "generated_at": now_iso(),
        "treatment": {"path": str(treatment_path.relative_to(ROOT)).replace("\\", "/"), "sha256": treatment_hash},
        "control": {"path": str(control_path.relative_to(ROOT)).replace("\\", "/"), "sha256": control_hash},
        "system_conditions": {
            "available_ram_bytes": memory_bytes()[0],
            "working_set_bytes": memory_bytes()[1],
            "disk_free_bytes": shutil.disk_usage(ROOT).free,
        },
        "ledger": "runs/h1/.authorization_ledger/seals.jsonl",
    })

    ledger = authorization_ledger(ROOT, family="h1")
    for key in (f"h1/{EXPERIMENT}/attempt-treatment", f"h1/{EXPERIMENT}/attempt-control"):
        if ledger.find(attempt_key=key):
            raise SystemExit(f"Prior seal exists for {key}; refuse overwrite")

    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    if state.get("active_h1_execution"):
        state["historical_h1_execution_block1"] = state["active_h1_execution"]
    state["updated_at"] = now_iso()
    state["phase_status"] = "H1_BLOCK2_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["next_action"] = "H1_BLOCK2_SCIENTIFIC_EXECUTION_IN_PROGRESS"
    state["active_h1_execution"] = {
        "status": "approved",
        "experimental_block_id": BLOCK_ID,
        "authorized_by": "user Authorize H1 Block 2 Scientific Replication",
        "execution_order": ["treatment", "control"],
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
            },
            "control": {
                "authorization_sha256": control_hash,
                "authorization_path": str(control_path.relative_to(ROOT)).replace("\\", "/"),
                "experiment_id": EXPERIMENT,
                "attempt_id": "attempt-control",
                "output": f"runs/h1/{EXPERIMENT}/attempt-control",
                "shared_ratio": 0.0,
            },
        },
        "current_arm": "treatment",
    }
    acc = state.setdefault("acceptance", {})
    acc["scientific_h1_block2"] = "IN_PROGRESS_NOT_VERIFIED"
    write_json(ROOT / "research/master_plan/PROJECT_STATE.json", state)
    (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">H1_BLOCK2_SCIENTIFIC_EXECUTION_IN_PROGRESS</code>\n\n"
        "بلوک H1 v2 (Treatment سپس Control) در حال اجرای detached است.\n\n"
        "</div>\n",
        encoding="utf-8",
    )

    prefer = "breakaway"
    preflight = PREV / "launcher_preflight" / "DETACHED_LAUNCH_VERIFICATION.json"
    if preflight.is_file():
        prefer = (read_json(preflight).get("chosen_launch") or {}).get("prefer", "breakaway")
    info = launch_detached(
        [sys.executable, "-B", "-u", str(SUPERVISOR)],
        cwd=ROOT,
        log_path=OUT / "supervisor.log",
        receipt_path=OUT / "SUPERVISOR_LAUNCH.json",
        task_name="CARDX_H1_MatchedV2_Supervisor",
        prefer=prefer,
    )
    if not info.get("ok"):
        raise SystemExit(f"Failed to launch detached supervisor: {info}")
    write_json(OUT / "BLOCK_LAUNCH.json", {
        "launched_at": now_iso(),
        "supervisor": info,
        "treatment_auth": treatment_hash,
        "control_auth": control_hash,
        "block_id": BLOCK_ID,
        "execution_order": ["treatment", "control"],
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
