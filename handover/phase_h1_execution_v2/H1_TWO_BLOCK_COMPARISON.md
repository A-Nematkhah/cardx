# H1 two-block comparison

Generated: 2026-12-12T20:27:13.142937+03:30

## Timing quality distinction
- Block 1 checkpoint wall times are **reconstructed** (see closure package).
- Block 2 checkpoint wall/CPU times are **measured** via checkpoint_cost_profile.jsonl.
Do not pool these as equivalent-quality measurements without qualification.

## Target attainment
| Block | Arm | First observed | Confirmed consecutive | At 300k |
| --- | --- | --- | --- | --- |
| 1 | Control | 300000 | None | True |
| 1 | Treatment | 50000 | 100000 | True |
| 2 | Control | 200000 | 250000 | True |
| 2 | Treatment | 50000 | 100000 | True |

## Limitations
- Two recipient blocks with a fixed donor remain exploratory.
- Do not claim donor-level generalization.
- Block 1 Treatment known minimum physical train 300617 with unauthorized excess 617 preserved.
