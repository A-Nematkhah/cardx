# RQ-2 Behavior Analysis (fresh 300k)

Generated: 2026-12-09T15:34:00.774295+03:30

## Learning trajectory

| Step | Success | CleanSuccess | Unsafe | Goal progress |
| ---: | ---: | ---: | ---: | ---: |
| 50000 | 0.050 | 0.050 | 0.350 | 0.365 |
| 100000 | 0.200 | 0.200 | 0.400 | 0.605 |
| 150000 | 0.350 | 0.350 | 0.250 | 0.701 |
| 200000 | 0.550 | 0.550 | 0.150 | 0.838 |
| 250000 | 0.650 | 0.650 | 0.150 | 0.818 |
| 300000 | 0.650 | 0.650 | 0.150 | 0.863 |

## Archive-derived reward components

- Transitions: 300000
- Fixed-task mean / sum: -0.06313333333333333 / -18940.0
- Progress-shaping mean / sum: 0.09469422027895295 / 28408.266083685885
- Total reward mean±std: 0.031560886945619614 ± 1.4225044428834694
- Fraction negative total: 0.37387333333333334
- Fraction away-from-goal steps: 0.37298
- Max consecutive unsafe: 2
- Mean consecutive unsafe when present: 1.996875

## Interpretive notes (exploratory)

- Improving 200k→250k→300k (non-decreasing clean success): True
- Late plateau: clean success 0.65 at both 250k and 300k; unsafe stable at 0.15.
- PROMISING screen: {'clean_successes': 13, 'unsafe_episodes': 3, 'pass': True, 'scope': 'exploratory development'}
- One seed only; not causal superiority vs Native/Shared historical negatives.
- H1 / compute savings: NOT_VERIFIED
