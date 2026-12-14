# H1 Cumulative Scientific Status

## Claim level (frozen)

`scientific_h1 = NOT_VERIFIED_TWO_BLOCK_EXPLORATORY`  
`computational_savings = NOT_VERIFIED`  
`H1_END_TO_END_SAVINGS = NOT_VERIFIED`

Do **not** promote the observations below to confirmed scientific success, population generalization, or thesis-ready savings.

## Verified observations against artifacts

Sources: `handover/phase_h1_execution_v2/H1_BLOCK2_{VERIFICATION,COST_TO_QUALITY,LEARNING_CURVES,PHYSICAL_ACCOUNTING}.json/csv`, `H1_TWO_BLOCK_COMPARISON.md`, `handover/phase_h1_review_closure/COST_TO_QUALITY_CORRECTED.csv`, audit `SCIENTIFIC_IMPACT_ASSESSMENT.md`.

| Reported observation | Artifact check | Status |
| --- | --- | --- |
| Treatment confirmed quality target at **100k** in both recipient blocks | Block 1 & Block 2: earliest confirmed consecutive = 100000 | **Verified** (exploratory) |
| Block 2 Control confirmed at **250k** | Block 2 control confirmed consecutive = 250000 (first observed 200000) | **Verified** |
| Incremental recipient interaction savings **60%** | Block 2 to confirmation: (250000−100000)/250000 = **0.60** | **Verified as Block-2 warm/incremental to-confirmation metric only** |
| Active recipient wall-time savings **≈55.4%** | Block 2 profiler: (5120.202−2283.208)/5120.202 = **0.55408** | **Verified as Block-2 measured active wall to confirmation** |
| Block 2 final clean success **100% vs 55%** | Learning curves @300k: treatment 20/20; control 11/20 | **Verified** (development panel, n=20) |
| Block 2 final unsafe **0% vs 15%** | Learning curves @300k: treatment 0/20; control 3/20 | **Verified** (same panel) |
| Donor-inclusive savings | Cold-start and amortization analysis | **Remain NOT_VERIFIED** (see economics doc) |

Quality target used in H1 blocks: ≥9 clean and ≤3 unsafe per 20 development episodes, with consecutive-checkpoint confirmation.

## Two-block target table

| Block | Arm | First observed | Confirmed consecutive | At 300k |
| --- | --- | ---: | ---: | --- |
| 1 | Control | 300000 | none (censored) | True at final only |
| 1 | Treatment | 50000 | 100000 | True |
| 2 | Control | 200000 | 250000 | True |
| 2 | Treatment | 50000 | 100000 | True |

## Fixed experimental identities (do not blur)

| Item | Identity |
| --- | --- |
| Donor archive | RQ-2 Reward A transitions; digest `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f` |
| Donor reward | `fixed_task_v0__progress_clip025_v0` / SHA `7544cdd4…` |
| Recipient reward | Reward B `fixed_task_v0__progress_clip025_clearance025_v0` / SHA `24658172…` |
| Shared ratio | 0.5 treatment / 0.0 control |
| Actor/critic transfer | **off** |
| Development panel | reused `rq2-fresh-dev` (limits population interpretation) |
| Block 1 seeds | network 71001 / learner 71002 |
| Block 2 seeds | network 72001 / learner 72002 |

## Preserved historical violations and limitations

1. **Block 1 Treatment unauthorized excess ≥617** physical train interactions; known minimum physical train **300617**; updates sum **300517**. Permanent NONCOMPLIANT; not retroactively authorized.
2. **Failed H1 v0** incomplete control interruption; recorded upper-bound overhead **14200** (separate from scientific success spend).
3. **RQ3 physical cost** status `RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED` (interrupted segment durable-only settlement; possible invisible tail).
4. **Block 2 Control** interrupted supervisor/worker death; durable resume from 240k; conditional physical upper bound **362000** (qualification reconciliation), not a second confirmed violation by itself.
5. **Block 1 wall times** partly reconstructed; **Block 2** checkpoint walls measured — do not pool as equivalent measurement quality.
6. **One fixed donor + one recipient reward family + repeated development panel** ⇒ exploratory paired recurrences, not donor-population inference. Even two same-sign wins yield weak frequentist support for generalization.
7. Engineering hardening does **not** invalidate H1 behavioral curves, but also does **not** upgrade them to confirmatory status.

## Scientific boundary after this review

H1 remains a **promising exploratory** shared-experience signal under a frozen Reward A→B, fixed-bank, matched-SAC design. Closure work that can proceed offline is donor-inclusive economics, Reward C transfer *design*, and H2 dependency mapping. Confirmatory H1, transfer claims, and computational-savings certification require new authorized experiments.
