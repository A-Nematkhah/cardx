# Smoke Accounting Correction

## Classification

STALE_IN_MEMORY_SEARCHSTATE_SNAPSHOT (not a journal defect).

## Authoritative figures (BudgetJournal settlements)

| Metric | Journal | Stale search_cost | Corrected search_cost |
|---|---:|---:|---:|
| Recipient train | 10000 | 2000 | 10000 |
| Gradient updates | 9700 | 0 | 9700 |
| Reconstruction | 7 | 0 | 7 |
| Peak RAM (bytes) | max(settlement peaks) | parent field 0 | 4835168256 |

## Root cause

1. The finish path used --continue-from restore, which rebuilt a fresh in-memory SearchState.
2. Only the restore-worker train delta (+2000) and 
estore_ops were applied to state.cost.
3. Prior segment costs (R_A 4000, S_A 2000, S_B 2000) lived only in the journal.
4. Parent peak_rss_bytes stayed 0 because the continue path did not sample RSS during parent training; settlement peak_working_set_bytes remain authoritative (max ≈ 4835168256 bytes).

## Correction policy

- Original RESOURCE_RECONCILIATION.json preserved unchanged.
- Corrected sibling: RESOURCE_RECONCILIATION_CORRECTED.json.
- Scientific runners must persist search_cost_ledger.json after every segment and reconcile from the journal at finish.
- Worker receipts must not be added on top of journal settlements (double-count risk).

## Regression

	ests/test_h2_search_accounting.py locks the 10000 / 9700 / 7 journal identity.
