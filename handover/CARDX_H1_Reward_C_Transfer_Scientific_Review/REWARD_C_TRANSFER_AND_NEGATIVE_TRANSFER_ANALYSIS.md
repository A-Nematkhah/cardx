# Reward C Transfer and Negative-Transfer Analysis

Generated: 2026-12-13T03:43:22.681511+03:30

## Arm mapping
- Control = O (independent)
- Treatment = F (shared ratio 0.5)

## Quality targets
- O: {"min_clean": 9, "max_unsafe": 3, "first_observed_checkpoint": 250000, "next_checkpoint_also_meets": true, "earliest_confirmed_consecutive_checkpoint": 300000, "criteria_satisfied_at_300k": true, "status": "REACHED"}
- F: {"min_clean": 9, "max_unsafe": 3, "first_observed_checkpoint": 50000, "next_checkpoint_also_meets": true, "earliest_confirmed_consecutive_checkpoint": 100000, "criteria_satisfied_at_300k": true, "status": "REACHED"}

## Verdict snapshot
```json
{
  "REWARD_C_EXECUTION_COMPLETENESS": "COMPLETE",
  "EXPERIMENT_INTEGRITY": "PASS",
  "integrity_checks": {
    "reward_c_sha_match": true,
    "donor_digest_and_count": true,
    "matched_init_fingerprints": true,
    "shared_sampling_ratio_0_5": true,
    "preflight": "PASS",
    "both_arms_result_present": true
  },
  "REWARD_C_LEARNABILITY": "YES",
  "H1_REWARD_C_TRANSFER_EFFECT": "POSITIVE_EXPLORATORY",
  "NEGATIVE_TRANSFER": "NOT_OBSERVED",
  "INCREMENTAL_RECIPIENT_SAVINGS": "PROMISING_EXPLORATORY",
  "DONOR_INCLUSIVE_SAVINGS": "NOT_VERIFIED",
  "H1_CROSS_REWARD_GENERALIZATION": "NOT_VERIFIED",
  "H1_SCIENTIFIC_CONFIRMATION": "NOT_VERIFIED",
  "H2_READINESS": "NOT_AUTHORIZED",
  "secondary": {
    "control_100k": {
      "checkpoint_step": 100000,
      "episodes": 20,
      "clean_successes": 5,
      "unsafe_episodes": 3,
      "success_rate": 0.25,
      "episode_clean_success_rate": 0.25,
      "episode_unsafe_rate": 0.15,
      "collision_rate": 0.15,
      "timeout_rate": 0.6,
      "mean_goal_progress": 0.6953409042039349,
      "mean_minimum_clearance_m": 0.4808155914872815,
      "mean_discomfort_steps": 0.7,
      "mean_geometric_overlap_steps": 0.2,
      "path_efficiency_mean_success_only": 0.42237293999177455,
      "navigation_seconds_mean_success_only": 30.15,
      "total_eval_steps": 3269,
      "meets_h1_target": false
    },
    "treatment_100k": {
      "checkpoint_step": 100000,
      "episodes": 20,
      "clean_successes": 16,
      "unsafe_episodes": 0,
      "success_rate": 0.8,
      "episode_clean_success_rate": 0.8,
      "episode_unsafe_rate": 0.0,
      "collision_rate": 0.0,
      "timeout_rate": 0.2,
      "mean_goal_progress": 0.947357348829559,
      "mean_minimum_clearance_m": 0.5707619139613576,
      "mean_discomfort_steps": 0.5,
      "mean_geometric_overlap_steps": 0.0,
      "path_efficiency_mean_success_only": 0.5906120950215158,
      "navigation_seconds_mean_success_only": 22.671875,
      "total_eval_steps": 2239,
      "meets_h1_target": true
    },
    "control_300k": {
      "checkpoint_step": 300000,
      "episodes": 20,
      "clean_successes": 12,
      "unsafe_episodes": 3,
      "success_rate": 0.6,
      "episode_clean_success_rate": 0.6,
      "episode_unsafe_rate": 0.15,
      "collision_rate": 0.15,
      "timeout_rate": 0.25,
      "mean_goal_progress": 0.8386942694383828,
      "mean_minimum_clearance_m": 0.4355755103604368,
      "mean_discomfort_steps": 0.7,
      "mean_geometric_overlap_steps": 0.2,
      "path_efficiency_mean_success_only": 0.516026703790985,
      "navigation_seconds_mean_success_only": 27.895833333333332,
      "total_eval_steps": 2488,
      "meets_h1_target": true
    },
    "treatment_300k": {
      "checkpoint_step": 300000,
      "episodes": 20,
      "clean_successes": 20,
      "unsafe_episodes": 0,
      "success_rate": 1.0,
      "episode_clean_success_rate": 1.0,
      "episode_unsafe_rate": 0.0,
      "collision_rate": 0.0,
      "timeout_rate": 0.0,
      "mean_goal_progress": 0.9792908838824733,
      "mean_minimum_clearance_m": 0.506357885985661,
      "mean_discomfort_steps": 1.3,
      "mean_geometric_overlap_steps": 0.0,
      "path_efficiency_mean_success_only": 0.6411341026484048,
      "navigation_seconds_mean_success_only": 18.1375,
      "total_eval_steps": 1451,
      "meets_h1_target": true
    },
    "control_confirmed": 300000,
    "treatment_confirmed": 100000,
    "unsafe_rate_10pct_screen_at_100k": {
      "control_unsafe_rate": 0.15,
      "treatment_unsafe_rate": 0.0,
      "threshold": 0.1,
      "note": "Exploratory transfer screen only; not population safety certification."
    }
  }
}
```

## Interpretation rules applied
- Confirmed cost-to-quality with censoring.
- Negative transfer episode rule uses **five of twenty episodes**, not percentage points.
- ~98.7% donor label equality limitation preserved: a positive result supports related-family transfer only.
