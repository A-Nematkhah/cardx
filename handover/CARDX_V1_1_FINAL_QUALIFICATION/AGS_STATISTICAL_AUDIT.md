# AGS_V1 statistical audit

With (n=20), p̂=k/n and (z=1.6448536269514722), the implementation uses the Wilson score inversion with center `(p + z²/(2n))/(1 + z²/n)` and half-width `z·sqrt(p(1−p)/n + z²/(4n²))/(1 + z²/n)`. The lower and upper endpoints each operate as one-sided 95% score bounds. Taken together with the same quantile, the endpoints are the central nominal 90% Wilson interval. The test inverts the score equation at all 21 possible panel counts. The bounds remain within [0,1] and hit 0 for no successes and 1 for all successes on the appropriate endpoint.

| Count / 20 | Lower endpoint | Upper endpoint |
| ---: | ---: | ---: |
| 0 | 0.0000000000 | 0.1191578374 |
| 1 | 0.0112348169 | 0.1960072368 |
| 18 | 0.7383369537 | 0.9663367764 |
| 19 | 0.8039927632 | 0.9887651831 |
| 20 | 0.8808421626 | 1.0000000000 |

At both 100k and 300k, at least 19 clean samples satisfy the 0.80 lower bound, and zero unsafe samples satisfy the 0.12 upper bound and explicit zero-event rule. The H2 Task A thresholds are also satisfied. The four clean-count pairs (19,19), (19,20), (20,19), and (20,20) pass stability. An 18-clean panel or one unsafe result prevents target attainment. A missing milestone also prevents attainment. The maximum difference of 0.05 allows one clean-count change at n=20.

The development scenarios are reused at successive checkpoints. The controller does not pool them into an independent n=40 sample, and its Wilson screen supplies no repeated-look or population safety guarantee. The separate stagnation comparison uses an optimistic difference between overlapping-stage Wilson endpoints from adjacent generations as an engineering cutoff. Its nominal per-bound confidence does not establish a simultaneous interval for the adaptively selected gain.

The production calculation, schema, thresholds and stop reasons retain AGS_V1. A separate diagnostic wrapper calls the same algorithm with the reduced Thin-3 ages, a one-episode panel and two-generation ceiling. Even perfect qualifying smoke panels cannot satisfy the production H2 count or statistical target. Offline fixtures exhaust the production target boundary cases. Independent verification data was excluded. The archived H10 retrospective remains frozen.
