# Donor-inclusive cost analysis (H1 Block 1 closure)

Generated for independent review closure. No new simulator interactions.

## Scope

Compares **incremental reuse** (donor already exists) versus **sequential discovery** end-to-end, using corrected physical accounting. A 50% shared batch ratio is **not** a 50% computational saving.

## Measured Block 1 facts

| Quantity | Control | Treatment |
| --- | ---: | ---: |
| Committed train horizon | 300,000 | 300,000 |
| Known minimum physical train | 300,000 | **300,617** |
| Unauthorized excess vs 300k ceiling | 0 | **617** |
| Gradient updates recorded | 299,900 | **300,517** |
| Development (eval) interactions | 13,434 | 9,236 |
| Physical reconstruction | 0 | 46 |
| Segment wall sum (s) | 6,264.4 | 7,197.4 |
| Segment CPU sum (s) | 6,180.7 | 7,135.8 |

Treatment waste receipt: `handover/phase_h1_execution_v1/WASTED_POST_CHECKPOINT_INTERACTIONS.json`.

Donor bank (already complete before H1):

- Archive: `runs/rq2/scout/attempt-fresh-postfrq/transitions`
- Content digest: `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`
- This-block bank build: **5.665 s** (measured in Treatment `donor_bank_receipt.json`)
- Spot relabel proxy: 500 rows in **0.031 s** (on-demand labeling during shared sample is additional and not fully itemized per checkpoint)

## Incremental reuse (donor already exists)

Cost ≈ Treatment physical H1 spend including waste, donor load/relabel overhead in-process, Shared sampling, checkpoints, and evaluation.

- Physical train min: 300,617
- Wall (settlement sum): ~7,197 s
- First observed quality target: **50k committed** (physical min **50,617** including waste)
- Confirmed consecutive: **100k committed** (physical min **100,617**)

Control incremental (no donor):

- Physical train: 300,000
- Wall: ~6,264 s
- First observed target: **300k only** (persistence unconfirmed)

## Sequential discovery (donor-inclusive end-to-end)

Independent path ≈ historical Reward A donor training cost + Control(Reward B).

Reuse path ≈ historical Reward A donor training cost + donor prep/relabel + Treatment(Reward B).

H1 does **not** remeasure the full RQ-2/RQ-3 donor training wall here. Preserve:

- `RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED` / incomplete historical physical verification where previously recorded.
- Failed H1 v0 Control upper-bound charge **14,200** as separate historical overhead (`handover/phase_h1_execution/`), not scientific success spend.

## Cost-to-quality (corrected)

See `COST_TO_QUALITY_CORRECTED.csv` and `CHECKPOINT_COST_PROFILE.csv`.

- Cumulative wall at boundaries is **reconstructed** (Control: eval mtime − launch; Treatment: measured pre-resume settlement walls + reconstructed post-resume mtime), not proportional step division.
- Cumulative CPU at boundaries: **NOT_AVAILABLE** (only segment-settle CPU totals exist).
- First-attempt reconstructed timing limitation is preserved; do not treat reconstructed walls as journal-grade measurements.

## Computational savings claim

**NOT_VERIFIED** for confirmed savings. Exploratory signal only: Treatment reached the frozen quality target at far fewer committed fresh steps (50k vs 300k) and confirmed consecutive attainment at 100k, while Control first hit only at 300k without a following checkpoint. Wall seconds were not lower for Treatment end-to-end in this single block once donor/Shared/resume overhead and waste are included.
