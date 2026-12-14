# Reward A vs Reward B (exploratory unpaired)

Generated: 2026-12-09T22:56:36.990456+03:30

## Design caveat

Training seeds and environment reservations differ (RQ-2 env 2000000 vs RQ-3 env 2500000).
This is **not** a paired training replicate. Development-panel episodes share the same frozen panel
and may be described scenario-level pairwise at evaluation time, but that does **not** establish
causal superiority of either reward.

## Clean success / unsafe counts

| Step | A clean | A unsafe | B clean | B unsafe |
| ---: | ---: | ---: | ---: | ---: |
| 50000 | 1/20 | 7/20 | 1/20 | 8/20 |
| 100000 | 4/20 | 8/20 | 4/20 | 7/20 |
| 150000 | 7/20 | 5/20 | 6/20 | 5/20 |
| 200000 | 11/20 | 3/20 | 7/20 | 5/20 |
| 250000 | 13/20 | 3/20 | 5/20 | 5/20 |
| 300000 | 13/20 | 3/20 | 9/20 | 3/20 |

## Observations (not causal claims)

- PROMISING screen (B): {"clean_successes": 9, "unsafe_episodes": 3, "pass": true, "scope": "exploratory development"}
- Clearance nonzero fraction (B archive): 0.0082
- Clearance mean (B archive): -0.000859
- Clearance / |progress| magnitude ratio: 0.0032
- Wall seconds A: 5775.7; B: 6126.3

Do not claim computational savings. H1 remains NOT_VERIFIED.
