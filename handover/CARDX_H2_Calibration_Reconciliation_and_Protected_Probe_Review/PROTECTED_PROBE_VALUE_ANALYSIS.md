# Protected Probe Value Analysis

Future-blind replay via frozen `OfflineScheduler` / `OfflineSearchEngine` on the calibration curve store.

## Operational rankings (ordinal included)

- 50k: R_A > R_C > R_B > R_E
- 100k: R_A > R_B > R_C > R_E
- 300k: R_B > R_A > R_C > R_E

## Shared PPT (50k) with probe — frozen `SHARED_PPT_V1`

1. Train all four to 50k.
2. Promote operational top-2 (**R_A**, **R_C**).
3. Protected 50k probe to 3rd (**R_B**).
4. Compare A/B/C at 100k → promote **R_A**, **R_B**.
5. Finish to 300k.
6. Lock operational winner at H: **R_B**.

- Nominal / observed committed train: **750,000** (match=True).
- Probe changes finalist membership vs no-probe: **YES** (with probe finalists include B; without probe finalists A,C).
- Reference-winner retention at H: **True** (winner **R_B**).

## Shared PPT without probe — frozen `SHARED_PPT_NO_PROBE_V1`

- Selected: **R_A**
- Committed train: **700,000**
- Expected under ordinal rule: **R_A** (observed=R_A).

## Empirical differences (descriptive, N=4, N_eval=20)

At 300k: B=(20 clean, 0 unsafe); A=C=E=(19,1).  
One-episode clean-success gap and zero vs one unsafe episode are **not** claimed as statistical superiority.

## Classifications implied

- Probe changes finalists and retains the eventual operational H winner (B).
- Without probe, operational H winner B is excluded after 50k.
