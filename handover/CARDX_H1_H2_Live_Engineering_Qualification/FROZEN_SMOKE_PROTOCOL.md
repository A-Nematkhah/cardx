# Frozen Smoke Protocol\n\n`json\n{
  "experiment_id": "h2-shared-switching-smoke-v1",
  "classification": "H1_H2_LIVE_ENGINEERING_QUALIFICATION",
  "donor_mode": "EXISTING_FROZEN_MODE_A",
  "donor_path": "runs/rq2/scout/attempt-fresh-postfrq/transitions",
  "donor_digest": "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f",
  "shared_ratio": 0.5,
  "sac_profile": "legacy",
  "learning_starts": 100,
  "recovery_every": 1000,
  "recipients": {
    "A": {
      "reward_id": "fixed_task_v0__progress_clip025_clearance025_v0",
      "composer_sha256": "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3",
      "seeds": {
        "network_seed": 7100001,
        "learner_seed": 7100002,
        "train_env_seed": 7100003,
        "validation_seed": 8100001
      },
      "horizon": 4000
    },
    "B": {
      "reward_id": "fixed_task_v0__progress_clip025_quadclear03_stall005_v0",
      "composer_sha256": "1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2",
      "seeds": {
        "network_seed": 7100011,
        "learner_seed": 7100012,
        "train_env_seed": 7100013,
        "validation_seed": 8100011
      },
      "horizon": 2000
    }
  },
  "segments": {
    "R_A_0_4000": 4000,
    "S_A_0_2000": 2000,
    "S_B_0_2000": 2000,
    "S_A_2000_4000": 2000
  },
  "nominal_committed_training": 10000,
  "interaction_limits": {
    "train_probe": 12000,
    "development": 0,
    "reconstruction": 500
  },
  "all_role_physical_interaction_ceiling": 12500,
  "planned_committed_gradient_updates": 9700,
  "attempted_gradient_update_ceiling": 11700,
  "wall_ceiling_seconds": 1800,
  "peak_process_tree_ram_gib": 8,
  "device": "cpu",
  "workers": 1,
  "threads": 1,
  "evaluation_interactions": 0,
  "comparison_method": "exact_sha256_state_fingerprint",
  "equality_tolerance": "NONE_EXACT_ONLY",
  "restore_process": "FRESH_SUBPROCESS_FOR_S_A_CONTINUATION",
  "mode_b_executed": false,
  "preflight": {
    "checks": {
      "donor_digest_ok": true,
      "donor_count_ok": true,
      "reward_c_composer_ok": true,
      "reward_b_id_ok": true,
      "ram_ok": true,
      "disk_ok": true,
      "no_competing_python": true
    },
    "ram_avail_gib": 5.368247985839844,
    "disk_free_gib": 35.81830978393555,
    "donor_digest": "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f",
    "donor_count": 300000,
    "reward_b": {
      "reward_abi": "event_aware_v1",
      "fixed_task_version": "fixed_task_v0",
      "reward_id": "fixed_task_v0__progress_clip025_clearance025_v0",
      "unsafe_penalty": "-20.0",
      "success_reward": "10.0",
      "progress_scale": "2.0",
      "progress_clip": "0.25",
      "clearance_margin_m": "0.25",
      "clearance_coeff": "0.25",
      "composer_sha256": "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"
    },
    "reward_c": {
      "reward_abi": "event_aware_v1",
      "fixed_task_version": "fixed_task_v0",
      "reward_id": "fixed_task_v0__progress_clip025_quadclear03_stall005_v0",
      "unsafe_penalty": "-20.0",
      "success_reward": "10.0",
      "progress_scale": "2.0",
      "progress_clip": "0.25",
      "quad_clearance_margin_m": "0.3",
      "quad_clearance_coeff": "0.8",
      "stall_penalty": "0.05",
      "stall_speed_threshold": "0.05",
      "stall_goal_distance_m": "1.0",
      "composer_sha256": "1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2"
    },
    "git_head": "248154d3f0012b5a62a45b4388773f12a803a8af",
    "branch": "refactor/cardx-post-h1-engineering-hardening"
  }
}\n`\n