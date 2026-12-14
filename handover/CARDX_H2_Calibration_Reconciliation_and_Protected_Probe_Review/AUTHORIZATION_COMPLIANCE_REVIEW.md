# Authorization Compliance Review

## Verdict

**AUTHORIZATION_COMPLIANCE = NONCOMPLIANT**

No valid explicit researcher authorization was found for raising the physical `train_probe` ceiling from **1,208,000** to **1,250,000**.

`BUDGET_EXTENSION.json` is an engineering recovery artifact created to finish `R_E→300k` after interrupt/RAM-fail waste. It is **not** a researcher authorization receipt.

Unrelated historical file `handover/phase_03c1/BUDGET_EXTENSION_AUTHORIZATION.json` applies to a different phase and must not be reused.

## Original vs extended

| Item | Value |
|---|---|
| Original train / updates / eval / recon | 1,208,000 / 1,208,000 / 144,000 / 8,000 |
| Original total physical cap | 1,360,000 |
| Extended train ceiling | 1,250,000 |
| Physical training charged (post-extension journal attempted) | 1228196 |
| Committed training | 1200000 |
| Reservation rows rewritten | 58 |

## Why rows were rewritten

BudgetJournal validates that every reserve event's limits object equals the journal constructor limits. Raising train_probe mid-run therefore required rewriting all prior reserve.limits fields rather than an append-only extension event. This is an engineering mutation of the journal, not an authorized scientific ceiling increase.

## Preserve

- Original protocol: `handover/phase_h2_shared_50k_calibration/FROZEN_CALIBRATION_PROTOCOL.json`
- Pre-extension journal backup: see `BUDGET_EXTENSION.json.journal_backup`
- Post-extension journal: `runs/h2/calibration/h2-shared-50k-cal-v1/budget/attempts.jsonl`
- All failed / interrupted settlements retained (append-only settlements; limits mutated in-place on reserves)

## Distinction

Authorization noncompliance ≠ automatic invalidation of behavioral evaluation receipts.
