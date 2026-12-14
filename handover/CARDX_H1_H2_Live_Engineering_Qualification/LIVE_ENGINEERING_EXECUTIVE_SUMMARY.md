# CARD-X H1+H2 Live Engineering Qualification — Executive Summary

**Boundary:** WAIT_AT_H1_H2_LIVE_ENGINEERING_QUALIFICATION_REVIEW

**Classification:** H1_H2_LIVE_ENGINEERING_QUALIFICATION (not scientific reward selection)

## Verdict

| Decision | Result |
|---|---|
| H1_H2_LIVE_SMOKE_COMPLETENESS | PASS |
| H2_LIVE_ADAPTER_CORRECTNESS | PASS |
| SHARED_REPLAY_ACTUAL_TRAINING | PASS |
| SHARED_SAC_SWITCHING_EQUIVALENCE | PASS_EXACT |
| CANDIDATE_STATE_ISOLATION | PASS |
| CHECKPOINT_RESTORE_CORRECTNESS | PASS |
| DONOR_BINDING_CORRECTNESS | PASS |
| RESOURCE_ACCOUNTING_CORRECTNESS | PASS |
| MODE_A_LIVE_QUALIFICATION | PASS |
| MODE_B_LIVE_QUALIFICATION | NOT_EXECUTED |
| H2_ENGINEERING_READINESS | GO_FOR_BOUNDED_FOLLOW_ON |
| H2_50K_SCREENING_RELIABILITY | NOT_VERIFIED |
| H1_H2_INTEGRATED_SAVINGS | NOT_VERIFIED |
| NEXT_SCIENTIFIC_CALIBRATION_READINESS | AWAITING_REVIEW |

## Design executed

- Mode A frozen donor 9415567aa567de7e…
- Recipient A = Reward B; Recipient B = Reward C
- Shared ratio 0.5; legacy SAC; learning_starts=100
- Execution R: A 0→4000 uninterrupted
- Execution S: A 0→2000 → B 0→2000 → restore A (fresh subprocess) → 4000
- Nominal committed training: 10,000; measured committed train_probe: 10000
- Midpoint 2000 exact: True; Final 4000 exact: True
- Shared sampling exercised on R_A/S_A/S_B: True
- Wall seconds (journal+worker): 301.8 / ceiling 1800
- Evaluation interactions: 0
- Mode B: not executed

## Canonical evidence

- Run root: 
uns/h2/smoke/h2-shared-switching-smoke-v1/
- Phase evidence: handover/phase_h1_h2_live_engineering_qualification/
