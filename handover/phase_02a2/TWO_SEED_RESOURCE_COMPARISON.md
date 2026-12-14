# Two-seed resource comparison (Phase 2A / 2A.2)

| Metric | Seed 1 | Seed 2 |
| --- | ---: | ---: |
| Train steps | 100000 | 100000 |
| Dev eval steps | 10668 | 8815 |
| Reconstruction | 1362 | 244 |
| Gradient updates | 99900 | 99900 |
| Active wall seconds | 15433.3 | 1886.2 |
| CPU seconds | 2256.2 | 1874.8 |
| Peak RSS bytes | 3589316608 | 2634117120 |
| SR @100k | 0.4 | 0.3 |
| Unsafe @100k | 0.2 | 0.5 |

Seed1 wall includes a suspended early attempt. Seed2 used eval-boundary segments from scratch. Budgets are separate; historical ledger was not reset.
