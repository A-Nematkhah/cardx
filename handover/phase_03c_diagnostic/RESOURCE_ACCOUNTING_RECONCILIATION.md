# Resource Accounting Reconciliation

Generated: 2026-12-09T00:07:49.317147+03:30

## Primary source

handover/phase_03c1/evidence/budget/attempts.jsonl

## Match to independent review

| Quantity | Review | Local | Match |
| --- | ---: | ---: | --- |
| Successful scientific training | 125000 | 125000 | YES |
| Failed Goal A | 9632 | 9632 | YES |
| Total attempted train | 134632 | 134632 | YES |
| Development | 15637 | 15637 | YES |
| Updates incl. failed | 134032 | 134032 | YES |
| Recorded attempt wall (s) | ~2506.23 | 2506.22830 | YES |

## Separations

- Successful-run train cost: 125000 interactions (donor 25k + 4×25k).
- Failed-attempt cost: 9632 train_probe (charged; not reset).
- Authorized top-up: +10656 train_probe (ceiling 135656) — see PROTOCOL_BUDGET_AMENDMENT.json.
- Total recorded attempt wall: ~2506.23 s across settled attempts.
- Orchestration / packaging / CSV repair wall: UNAVAILABLE.
- Cache hits/misses, relabel seconds, bank construction, checkpoint I/O beyond settlement field checkpoint_seconds (0.0 in receipts): UNAVAILABLE.

## Restored artifacts

- handover/phase_03c1/evidence/RESOURCE_ALL.csv rewritten from settlements.
- handover/phase_03c1/TOTAL_COST_ANALYSIS.md reconciled.
