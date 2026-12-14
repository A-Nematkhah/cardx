# Executive Summary — Reward C Transfer Screen

Generated: 2026-12-13T03:43:22.682508+03:30

Classification: EXPLORATORY_CROSS_REWARD_TRANSFER_SCREEN

## Execution
- Order: ['control', 'treatment']
- Reward C SHA: 1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2
- Donor digest: 9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f

## Primary outcomes
- O confirmed: 300000
- F confirmed: 100000

## Decisions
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
  "H2_READINESS": "NOT_AUTHORIZED"
}
```

## Preserved limitation
Approximately 98.7% reward-label equality on the inspected donor sample; quadratic ~1.2%; stall ~0.08%.
Positive transfer would support related-family reuse, not broad generalization.
