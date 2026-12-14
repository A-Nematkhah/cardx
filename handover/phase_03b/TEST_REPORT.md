# Phase 3B Test Report

## Suites

| Suite | Result |
| --- | --- |
| `tests/test_shared_experience.py` | 20 passed |
| `tests/test_transition_archive.py` + `tests/test_foundation.py` | 7 passed |
| Combined captured run | **27 passed** |

## Mandatory coverage map

| # | Requirement | Test / evidence |
| ---: | --- | --- |
| 1 | Identical reward relabel parity | `test_01` |
| 2 | Cross-reward relabel | `test_02` |
| 3 | Non-finite rejection | `test_03` |
| 4 | Missing input rejection | `test_04` |
| 5 | Native non-relabelable | `test_05` |
| 6 | Schema incompatibility | `test_06` |
| 7 | Eval ingestion rejection | `test_07` |
| 8 | Cross-replicate leakage | `test_08` |
| 9 | Sampling ratio | `test_09` |
| 10 | Sampling reproducibility | `test_10` |
| 11 | Zero-ratio SAC parity | `test_11` |
| 12 | Terminal observation | `test_12` |
| 13 | Timeout mask | `test_13` |
| 14 | Buffer wraparound | `test_14` |
| 15 | Cache identity/invalidation | `test_15` |
| 16 | Shared samples in gradients | `test_16_and_17` + smoke B |
| 17 | No extra updates vs control | `test_16_and_17` + smoke A/B both 156 updates |
| 18 | Checkpoint continuation | `test_18` (sidecar) |
| 19 | Corrupt donor rejection | `test_19` |
| 20 | Resource accounting | `test_20` + smoke journal |
| 21 | Existing regressions | foundation + transition archive |

## Engineering smoke

See `ENGINEERING_SMOKE_RESULTS.csv` and `evidence/SMOKE_SUMMARY.json`.

## End-to-end checkpoint qualification

See `CHECKPOINT_RECOVERY_VERIFICATION.json` and `evidence/checkpoint_e2e/E2E_CHECKPOINT_RESULT.json`.

- Continuous vs interrupted shared SAC: `final_equal=true`
- Post-resume shared samples reached gradients
- Rejection suite: missing/corrupt sidecar, incompatible donor, unbound bank
