# H1 Donor-Inclusive Economics

Offline analysis only. No donor retraining. No new simulator spend.

## 1. Recovered donor-generation resource records

### Primary scientific donor (Reward A / RQ-2 fresh)

| Field | Value | Source |
| --- | --- | --- |
| Archive | `runs/rq2/scout/attempt-fresh-postfrq/transitions` | H1 donor receipts |
| Content digest | `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f` | Block 1/2 receipts |
| Settled train_probe | 300000 | `RQ2_VERIFICATION.json` |
| Settled development | 15883 | same |
| Settled reconstruction | 0 | same |
| Gradient updates | 299900 | RQ-2 report |
| Wall seconds | **5775.746458499998** | settle / verification |
| Peak RSS (settle) | 1854349312 bytes | RQ-2 report |
| Status | COMPLETE exploratory scout | GO_EXPLORATORY_PROMISING |

### Related generation costs (allocation notes, not double-counted as the H1 bank)

| Receipt | Train | Notes |
| --- | --- | --- |
| Historical failed RQ-2 attempt | 30000 | no valid checkpoint; campaign overhead if charged |
| RQ-3 Reward B unpaired scout | 300000 settled; wall sum ≈6126.34 s | **not** the H1 donor bank; physical cost NOT_FULLY_VERIFIED |
| H1 bank build (Block 2 treatment receipt) | build_seconds ≈4.12; spot_relabel 500 rows ≈0.022 s | on-demand relabel during shared sampling additional / not fully itemized per checkpoint |
| Block 1 bank build | ≈5.665 s | same digest |

Charge the **RQ-2 donor once** when analyzing sequential discovery that uses this bank. Do not add RQ-3 as donor cost for the existing H1 bank.

## 2. Recipient incremental (warm-start) costs — donor already exists

### Block 2 measured to quality confirmation

| Arm | Confirmed step | Active wall s | Active CPU s | Physical wasted train |
| --- | ---: | ---: | ---: | ---: |
| Control | 250000 | 5120.202 | 5111.506 | 0 |
| Treatment | 100000 | 2283.208 | 2267.281 | 0 |

Warm / incremental deltas (Block 2, to confirmation):

- Train interactions: **60.0%** fewer for treatment.
- Active wall: **55.41%** lower for treatment.
- Development through confirmation (strategic reconstruction of receipts): control ≈13421 vs treatment ≈3530 (fewer eval steps because earlier confirmation).

### Full 300k fixed-horizon (not a savings claim)

| Arm | Train | Dev | Wall (profiler active) | Clean@300k | Unsafe@300k |
| --- | ---: | ---: | ---: | ---: | ---: |
| Control | 300000 | 15892 | 6126.403 | 11/20 (55%) | 3/20 (15%) |
| Treatment | 300000 | 8829 | 7192.144 | 20/20 (100%) | 0/20 (0%) |

Treatment finishes the fixed horizon **slower** (~+17.4% active wall) while finishing with higher clean / lower unsafe. Fixed-horizon wall is therefore **not** a savings endpoint.

### Block 1 (reconstructed timings; include waste)

| Arm | Confirm / first target | Physical train min | Wall note |
| --- | --- | ---: | --- |
| Control | first at 300k; no consecutive confirm | 300000 | ~6264–6270 s reconstructed |
| Treatment | confirm 100k | **100617** at confirm; **300617** full | ~2520 s at confirm (composite); ~7206 s full |

Block 1 Control confirmation is right-censored for consecutive confirmation. Do not average Block 1 reconstructed walls with Block 2 profiler walls.

## 3. Cold-start, warm-start, amortized definitions

Let:

- \(D_t, D_w\) = donor train / wall (300000 / 5775.746 s)
- \(T_t, T_w\) = treatment train / wall **to confirmation** (100000 / 2283.208 s)
- \(C_t, C_w\) = control train / wall **to confirmation** (250000 / 5120.202 s)
- \(m\) = number of identical always-needed Reward-B recipients that can reuse the same bank

| Scenario | Formula (train) | Formula (wall) |
| --- | --- | --- |
| Warm-start (donor sunk) | \(T_t\) vs \(C_t\) | \(T_w\) vs \(C_w\) |
| Cold-start single recipient | \(D_t + T_t\) vs \(C_t\) | \(D_w + T_w\) vs \(C_w\) |
| Amortized over \(m\) recipients | \((D_t + m T_t)/(m C_t)\) | \((D_w + m T_w)/(m C_w)\) |

Bank build / spot-relabel seconds (~4–6 s) are negligible next to thousands of training seconds and are omitted from break-even arithmetic; still charge them in a full ledger.

## 4. Numerical cold / warm / amortized results (Block 2 confirmation endpoint)

### Warm-start (m irrelevant; donor exists)

| Metric | Treatment | Control | Savings fraction |
| --- | ---: | ---: | ---: |
| Train to confirm | 100000 | 250000 | **+60.0%** |
| Wall to confirm | 2283.208 s | 5120.202 s | **+55.41%** |

### Cold-start (m=1, charge full RQ-2 donor once)

| Metric | Shared path | Independent path | Relative |
| --- | ---: | ---: | --- |
| Train | 400000 | 250000 | **+60% more** for shared |
| Wall | 8058.95 s | 5120.20 s | **+57.40% more** for shared |

One dedicated cold recipient **does not** pay for the donor under a savings interpretation.

### Amortized savings fraction \(1 - (D + m T)/(m C)\)

| m | Train savings | Wall savings |
| ---: | ---: | ---: |
| 1 | −60.0% | −57.40% |
| 2 | 0.0% | −0.99% |
| 3 | +20.0% | +17.81% |
| 4 | +30.0% | +27.21% |
| 5 | +36.0% | +32.85% |
| 6 | +40.0% | +36.61% |

### Break-even recipient counts

- Train: \(m^*_t = D_t / (C_t - T_t) = 300000 / 150000 =\) **2.0**
- Wall: \(m^*_w = D_w / (C_w - T_w) ≈ 5775.746 / 2836.994 ≈\) **2.036**

Interpretation: under a **to-confirmation** workload identical to Block 2, donor-inclusive wall break-even requires slightly more than two always-needed recipients. ≥20% wall savings needs about **four** such recipients in this stylized model.

### Fixed full-horizon amortization (both arms run to 300k)

Using profiler finals 7192.144 vs 6126.403 plus donor wall: savings fractions remain **negative** for m=1…4 (e.g. m=1 ≈ −111.7%, m=4 ≈ −41.0%). No finite m saves wall time for a mandatory fixed-H policy when treatment’s full-horizon wall exceeds control’s.

## 5. Remaining uncertainties

1. RQ-3 and interrupted segments may hide physical tails; upper bounds in final qualification are envelopes, not measurements.
2. On-demand shared relabel CPU is not fully itemized per checkpoint.
3. Block 1 waste (+617) and reconstructed walls bias any pooled multi-block cost claim.
4. Break-even assumes every recipient needs the quality target, always benefits similarly, and never requires a fallback full independent run after negative transfer.
5. Sensitivity (from strategic review arithmetic): if a bad transfer consumes ~7192 s then still needs a full independent attempt, positive expected savings need a high useful-transfer fraction; this is **not** an estimated probability.
6. If Reward A itself is an admissible solution for the search, both methods may stop on A and shared replay may have no marginal campaign value.
7. Failed attempts (RQ-2 30k; H1 v0 14.2k) belong in campaign ledgers when those campaigns are costed end-to-end.

## 6. Limitation: one fixed donor and one recipient reward family

All positive H1 signals are conditional on:

- a single Reward-A policy trajectory used as the bank,
- a single Reward-B recipient family (linear clearance hinge on the same progress backbone),
- two matched recipient seeds,
- one reused development panel.

This cannot identify donor-seed variance, reward-family transfer risk, or robustness to poor donors. Economic break-even numbers above are **scenario arithmetic for this bank and Block-2 confirmation endpoint**, not a certified computational-savings result.

## 7. Savings claim status

**NOT_VERIFIED.** Warm incremental Block-2 evidence is promising. Donor-inclusive cold-start for one recipient is adverse. Amortized savings appear only under multi-recipient assumptions that H1 has not experimentally realized.
