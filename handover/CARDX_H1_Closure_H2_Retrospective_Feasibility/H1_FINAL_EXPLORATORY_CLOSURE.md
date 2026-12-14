# H1 Final Exploratory Closure

Generated: 2026-12-13T09:09:52.863237+03:30

## Boundary closed
Previous: `WAIT_AT_REWARD_C_SCIENTIFIC_REVIEW_BOUNDARY`  
This package advances research state to H2 retrospective feasibility review without new H1 training.

## Classifications (frozen)
| Key | Value |
| --- | --- |
| H1_ENGINEERING | QUALIFIED_WITH_EXISTING_CONDITIONS |
| H1_EXPLORATORY | REPLICATED_PROMISING |
| H1_RELATED_FAMILY_TRANSFER | POSITIVE_EXPLORATORY |
| H1_BROAD_GENERALIZATION | NOT_VERIFIED |
| H1_DONOR_INCLUSIVE_SAVINGS | NOT_VERIFIED |
| H1_SCIENTIFIC_CONFIRMATION | NOT_VERIFIED |
| H1_ADDITIONAL_EXPLORATORY_TRAINING | DEFERRED |

## Preserved components
- Shared Replay implementation and contracts (as in repo at closure).
- Donor identity: `runs/rq2/scout/attempt-fresh-postfrq/transitions` digest `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`.
- Reward A/B/C identities and composer hashes in existing freeze/qualification packages.
- Protocols, raw episodes, learning curves, ledgers, historical accounting violations, checkpoints.
- Known limitations including ~98.7% donor label equality for Reward C transfer.

## Observed exploratory block summary
- Shared Replay confirmed exploratory quality at **100k in all three** matched recipient blocks (B1, B2, C).
- Reward B Block1 Control: **no consecutive confirmation by 300k**.
- Reward B Block2 Control: confirmed at **250k**.
- Reward C Control: confirmed at **300k**.
- Reward C incremental train savings to confirmation: **66.67%**; wall: **66.76%**.
- Reward C final clean success: **100% vs 60%**; unsafe: **0% vs 15%**.
- Reward C full-horizon shared wall ≈ **4.1% slower** than isolated.
- Negative transfer: **not observed** under frozen criteria.
- Broad generalization & donor-inclusive savings: **NOT_VERIFIED**.

## Reward C environment-seed provenance
Proposed authorization used `train_env_seed=4200000`, `development_panel_seed=4300000`.
Frozen execution remapped to `train_env_seed=4500000`, `development_panel_seed=4900000` because study-panel isolation rejected overlap with H1 Block2 train span (`h1-matched-outer-v2`).
Network/learner seeds **73001/73002 unchanged**.
Source: `handover/phase_reward_c_execution/SEED_INDEPENDENCE_REMAP.json`.
Reason: study_panels isolation rejects effective-seed overlap with existing registry train block h1-matched-outer-v2 (seed 4100000, 300001 resets ⇒ span through ~4402000). Proposed 4200000/4300000 fall inside that span. Remapped to 4500000/4900000 to preserve independence without changing network/learner seeds.

## Secondary discomfort observation (Reward C)
At 300k Shared Replay: mean_discomfort_steps=1.3 with 20 clean / 0 unsafe.
Isolated Control: mean_discomfort_steps=0.7 with 12 clean / 3 unsafe.
Primary endpoints improved under sharing while mean discomfort steps were **higher**. Preserve; do not silently optimize it away.

## Explicit non-claims
H1 is **not** scientifically confirmed. No additional H1 experiments are launched by this closure.
