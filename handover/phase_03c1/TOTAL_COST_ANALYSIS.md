# Total Cost Analysis — Phase 3C.1 (reconciled)

Primary evidence: handover/phase_03c1/evidence/budget/attempts.jsonl.

## Accounting rules
- Cold-start Shared Experience charges full donor cost once.
- Do not double-count donor across recipient rewards.
- Amortized donor share uses K=2 reward families.
- Cache/relabel/bank-construction/orchestration: UNAVAILABLE (not measured), not zero.

## Reconciled totals
- Successful scientific training interactions: 125000
- Failed Goal A interactions: 9632
- Total attempted train_probe: 134632
- Development interactions: 15637
- Gradient updates including failed work: 134032
- Total recorded attempt wall seconds: 2506.228300
- Unmeasured orchestration overhead (process start/ZIP/CSV repair): UNAVAILABLE

## Per-attempt wall (from settlements)
- P03C1-donor: status=complete train=25000 dev=0 updates=24900 wall_s=448.9503500999999 peak_rss=1237254144
- P03C1-goal_A: status=BudgetExceeded train=9632 dev=0 updates=9532 wall_s=196.54113170003984 peak_rss=1310142464
- P03C1-goal_A-cont1: status=complete train=25000 dev=0 updates=24900 wall_s=465.3668648999883 peak_rss=1276760064
- P03C1-eval-goal_A-10000-cont1: status=complete train=0 dev=471 updates=0 wall_s=1.7936874000006355 peak_rss=1276760064
- P03C1-eval-goal_A-25000-cont1: status=complete train=0 dev=412 updates=0 wall_s=1.5367719000205398 peak_rss=1276760064
- P03C1-goal_B-cont1: status=complete train=25000 dev=0 updates=24900 wall_s=469.27089019998675 peak_rss=2251849728
- P03C1-eval-goal_B-10000-cont1: status=complete train=0 dev=1003 updates=0 wall_s=3.386452000006102 peak_rss=2251849728
- P03C1-eval-goal_B-25000-cont1: status=complete train=0 dev=261 updates=0 wall_s=0.9686905999551527 peak_rss=2251849728
- P03C1-safety_A-cont1: status=complete train=25000 dev=0 updates=24900 wall_s=443.502672200033 peak_rss=3204677632
- P03C1-eval-safety_A-10000-cont1: status=complete train=0 dev=3276 updates=0 wall_s=11.1977395999711 peak_rss=3204677632
- P03C1-eval-safety_A-25000-cont1: status=complete train=0 dev=2676 updates=0 wall_s=9.22781260003103 peak_rss=3204677632
- P03C1-safety_B-cont1: status=complete train=25000 dev=0 updates=24900 wall_s=430.07873259996995 peak_rss=3204677632
- P03C1-eval-safety_B-10000-cont1: status=complete train=0 dev=3598 updates=0 wall_s=11.635373900004197 peak_rss=3204677632
- P03C1-eval-safety_B-25000-cont1: status=complete train=0 dev=3940 updates=0 wall_s=12.7711307000136 peak_rss=3204677632

## Cold-start note
- Condition A at 25k fresh: 25000 recipient interactions.
- Condition B cold-start at 25k fresh: 25000 donor + 25000 recipient = 50000.
- Matched total-cost policy quality comparison: UNAVAILABLE (no A checkpoint at 50k cumulative).
- Amortized donor/K: 12500 interactions per reward family.

Generated: 2026-12-09T00:07:49.317147+03:30
