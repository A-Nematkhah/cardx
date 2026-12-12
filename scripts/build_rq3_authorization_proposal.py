"""Build hash-bound RQ-3 authorization proposal (offline; no simulator spend)."""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from cardx.config import Config
from cardx.event_reward import CANDIDATE_B_REWARD_ID, candidate_b_reward_identity
from cardx.run import _reward_and_identity, deterministic_cpu
from cardx.scenarios import study_panels

OUT = Path("handover/phase_rq3_reward_b_prep")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base = json.loads(
        Path("handover/cursor_final_runtime_qualification/RQ2_SCENARIO_REGISTRY_PROPOSAL.json").read_text(
            encoding="utf-8"
        )
    )
    reg = {
        "version": 1,
        "historical_intervals": list(base["historical_intervals"])
        + [
            [2002000, 2002000],
            [2002001, 2302000],
        ],
        "initial_observation_sha256": list(base["initial_observation_sha256"]),
        "initial_state_sha256": list(base.get("initial_state_sha256", [])),
        "blocks": {
            "rq3-b-outer": {
                "role": "train",
                "reservation": {
                    "phase": "train",
                    "seed": 2500000,
                    "start_case": 0,
                    "resets": 300001,
                    "case_size": 4294965295,
                },
            },
            "rq2-fresh-dev": deepcopy(base["blocks"]["rq2-fresh-dev"]),
        },
    }
    reg_path = OUT / "RQ3_SCENARIO_REGISTRY_PROPOSAL.json"
    reg_path.write_text(json.dumps(reg, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    reg_sha = hashlib.sha256(reg_path.read_bytes()).hexdigest()

    cfg = {
        "seed": 14001,
        "steps": 300000,
        "checkpoint_every": 50000,
        "shard_size": 10000,
        "threads": 1,
        "validation_seed": 4000000,
        "validation_episodes": 20,
        "validation_start_case": 0,
        "sac_profile": "legacy",
    }
    cfg_path = OUT / "RQ3_CONFIG_PROPOSAL.json"
    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    cfg_file_sha = hashlib.sha256(cfg_path.read_bytes()).hexdigest()

    config = Config(**cfg)
    scenario = {
        "outer_replicate_id": "rq3-b-outer",
        "member_id": "rq3-b-outer",
        "development_panel_id": "rq2-fresh-dev",
        "network_seed": 14001,
        "learner_seed": 14002,
        "registry_sha256": reg_sha,
    }
    study_panels(reg, scenario, config)

    with deterministic_cpu(1):
        _, identity, _, _ = _reward_and_identity(
            config,
            None,
            reward_mode="event_aware_v1",
            reward_id=CANDIDATE_B_REWARD_ID,
            scenario_contract=scenario,
        )

    runner = Path("scripts/run_rq2_300k_scout.py")
    scout = Path("src/cardx/scout.py")
    resources = Path("src/cardx/resources.py")
    proposal = {
        "status": "UNAPPROVED_PROPOSAL",
        "authorization_status": "NOT_AUTHORIZED",
        "stop_condition": "WAIT_AT_RQ3_EXECUTION_AUTHORIZATION",
        "generated_at_note": "hash-bound proposal only; no simulator spend",
        "comparison_design": {
            "kind": "exploratory_unpaired",
            "matched_seed_reuse_with_rq2": False,
            "reason": (
                "RQ-2 training block rq2-fresh-outer was admitted as an independent block without "
                "matched_members. Reusing it for Reward B would require silent reclassification. "
                "Fresh train reservation rq3-b-outer (env seed 2500000) is proposed; development "
                "panel rq2-fresh-dev is retained for the same scientific eval panel."
            ),
            "reward_a_reference": "fixed_task_v0__progress_clip025_v0",
            "reward_b_candidate": CANDIDATE_B_REWARD_ID,
            "shared_experience": False,
            "donor_experience": False,
            "network_transfer": False,
            "llm": False,
        },
        "scenario": scenario,
        "identity": identity,
        "configuration_file_sha256": cfg_file_sha,
        "registry_file_sha256": reg_sha,
        "runner_sha256": hashlib.sha256(runner.read_bytes()).hexdigest(),
        "runner_path": "scripts/run_rq2_300k_scout.py",
        "source_binding": {
            "src/cardx/scout.py": hashlib.sha256(scout.read_bytes()).hexdigest(),
            "src/cardx/resources.py": hashlib.sha256(resources.read_bytes()).hexdigest(),
        },
        "output_path_proposed": "runs/rq3/scout/attempt-reward-b-unpaired",
        "reward": {
            "id": CANDIDATE_B_REWARD_ID,
            "abi": "event_aware_v1",
            "sha256": candidate_b_reward_identity()["composer_sha256"],
            "immutable_once_authorized": True,
            "coefficient_status": "proposed_research_choice_not_optimized",
        },
        "interactions_requested": {
            "train_probe": 300000,
            "development": 24000,
            "reconstruction": 2000,
        },
        "resources_proposed": {
            "wall_seconds": 14400,
            "settle_seconds": 60,
            "min_free_bytes": 25769803776,
            "max_scratch_bytes": 8589934592,
            "publication_reserve_bytes": 2147483648,
            "min_available_ram_bytes": 2147483648,
            "max_working_set_bytes": 8589934592,
        },
        "scientific_acceptance": {
            "screen": "PROMISING exploratory (>=5 clean and <=4 unsafe / 20)",
            "metrics": [
                "clean_success",
                "unsafe_events",
                "progress",
                "clearance",
                "discomfort",
                "timeout",
                "path_efficiency",
                "total_computational_cost",
            ],
            "single_candidate_does_not_establish_superiority": True,
            "independent_multi_seed_replication_required_for_stronger_claims": True,
        },
        "authorization_binding_required_before_execution": [
            "PROJECT_STATE.active_rq3_execution with approval digest",
            "durable ledger under runs/rq3/.authorization_ledger/",
            "admit_scout family gate for RQ-3 (currently RQ-2-bound)",
        ],
        "rq3_execution_authorized": False,
        "h1_authorized": False,
        "preserve_rq2_artifacts": True,
        "preserve_unused_seal_incident": "handover/phase_rq2_fresh/UNUSED_SEAL_REMEDIATION.json",
    }
    prop_path = OUT / "RQ3_AUTHORIZATION_PROPOSAL.json"
    prop_path.write_text(json.dumps(proposal, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "wrote": str(prop_path).replace("\\", "/"),
                "proposal_sha256": hashlib.sha256(prop_path.read_bytes()).hexdigest(),
                "reward_sha256": identity["reward_sha256"],
                "configuration_sha256": identity["configuration_sha256"],
                "scenario_manifest_sha256": identity["scenario_manifest_sha256"],
                "registry_file_sha256": reg_sha,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
