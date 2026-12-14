# Frozen Experiment Protocol

```json
{
  "frozen_at": "2026-12-13T00:18:37.773574+03:30",
  "experimental_block_id": "h1-reward-c-transfer-v0",
  "classification": "EXPLORATORY_CROSS_REWARD_TRANSFER_SCREEN",
  "execution_order": [
    "control",
    "treatment"
  ],
  "matching": {
    "network_seed": 73001,
    "learner_seed": 73002,
    "train_member": "h1-reward-c-outer-v0",
    "train_env_seed": 4500000,
    "development_panel_id": "reward-c-dev",
    "development_panel_seed": 4900000
  },
  "rewards": {
    "recipient_c": "fixed_task_v0__progress_clip025_quadclear03_stall005_v0",
    "reward_c_sha256": "1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2",
    "donor_digest": "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
  },
  "dual_ceilings": {
    "scientific_committed_horizon": 300000,
    "recovery_waste_allowance": 2000,
    "physical_training_ceiling": 302000,
    "interactions": {
      "train_probe": 302000,
      "development": 36000,
      "reconstruction": 2000
    }
  },
  "quality_target": {
    "min_clean": 9,
    "max_unsafe": 3
  },
  "bindings": {
    "configuration_sha256": "f81c84cb8981eac8c5cdfbc7c14a3daef54a2e2ed7bea1eec36205e6c172f596",
    "registry_sha256": "ec6da0217258e0806a9126ca6580a7ab27a2f704fa6f9a3c2344ad15f005d770",
    "runner_sha256": "6ac4781366fcff1849c45d9d9453967b25a6d5e12b0e07c8d007c17db731f908",
    "supervisor_sha256": "145d85d21ccab893a8eb1938c762518c9f5a9850f543ef49687c7ff5fd6e2de8",
    "treatment_auth_sha256": "e6defd20d328eb262a1167cd7449266c3105a3f0c2d0041e3fd2dbd6b3306311",
    "control_auth_sha256": "7616060e8efe9993f7476838192eda30c4a4842eab603dc9ad9a55146ae53b68",
    "train_seed_verified": 4500000,
    "development_seed_verified": 4900000
  },
  "scientific_limitation_preserved": {
    "donor_label_near_equality_frac": 0.9873,
    "quadratic_activation_frac": 0.0119,
    "stall_activation_frac": 0.0008
  }
}
```
