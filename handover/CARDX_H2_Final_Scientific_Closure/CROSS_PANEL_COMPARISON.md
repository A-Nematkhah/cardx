# Cross-Panel Comparison

## Panel A — prior development calibration (A/B/C/E)
- AUTHORIZATION_COMPLIANCE: **NONCOMPLIANT** (preserved)
- Do not pool with Panel B as independent confirmation

## Panel B — independent validation (IV_A–D) [this closure]
- AUTHORIZATION_COMPLIANCE: COMPLIANT_WITH_BOUNDED_UNCERTAINTY_ON_ELAPSED_AND_DISK_FOOTPRINT
- Reference winner at H: **IV_A**
- Feasible set: ['IV_A', 'IV_B', 'IV_D']
- Failed/excluded at H: ['IV_C']
- SHARED_PPT_V1 retains winner: True
- 50k Spearman vs H: 0.316227766016838
- 100k Spearman vs H: 0.632455532033676

## Donor-inclusive nominal economics
- New committed train: 1200000
- Charged settlement train used: 1209347
- Hypothetical PPT schedule: 750k (replay match=True)
- Historical donor acquisition not charged to this authorization
