# Feasible Recall Correction

## Definition (corrected)

Reference feasible-set recall at horizon H:

`|reference_feasible ∩ retained_and_evaluated_at_H| / |reference_feasible|`

- Reference feasible set on this panel: `['R_A', 'R_B', 'R_C', 'R_E']` (all four candidates).
- Retained and evaluated at H: candidates with age ≥ H that were not paused/closed out of the search before H.
- Distinct from: selected-policy feasibility, reference-winner retention, on-disk checkpoint preservation, or effective exclusion.

## Defect in prior reports

`COMPLETE_RETROSPECTIVE_SCHEDULER_RESULTS.csv` set `feasible_recall_at_H = 1.0` whenever the selected policy was feasible. That conflates selection feasibility with feasible-set recall.

Original reports are preserved under `handover/CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review/`.

## Corrected values (this panel)

| Policy | Corrected recall | Expected |
|---|---:|---:|
| SHARED_UNIFORM_FULL | 1.0 | 1.0 |
| SHARED_PPT_V1 | 0.5 | 0.5 |
| SHARED_PPT_NO_PROBE_V1 | 0.5 | 0.5 |
| B | 0.25 | 0.25 |
| C | 0.25 | 0.25 |
| D | 0.5 | 0.5 |
| D_no_probe | 0.5 | 0.5 |
| SHARED_100K_TOP2_ADAPT | 0.5 | 0.5 |
| SHARED_150K_TOP2_ADAPT | 0.5 | 0.5 |

## Implementation

- Helper: `cardx.h2.contracts.reference_feasible_set_recall`
- Engine exposes `retained_at_H`
- Regression: `tests/test_h2_feasible_recall.py`

FEASIBLE_RECALL_CORRECTNESS = PASS
