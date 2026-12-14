# Interrupted Run Provenance

Settlements analyzed: **60** (status counts: {"complete": 48, "ValueError": 3, "BudgetExceeded": 8, "interrupted_upper_bound": 1}).

## Failure classes (non-complete)

| Class | Count | Notes |
|---|---|---|
| Incompatible identity | 3 | Early continue before device/source-hash / auth-digest alignment |
| Reconstruction reservation exhausted | 2 | Resume restore with recon=0 before RECON_PER_RESTORE fix |
| Available RAM below minimum | 6 | CalWallGuard mid-segment; partial train charged |
| Interrupted upper bound | 1 | Operator hard-stop; durable progress → conservative upper charge |

Detailed non-complete rows are in `INTERRUPTED_RUN_PROVENANCE_DATA.json`.

## Continuation interpretability

YES_WITH_CAVEATS: final checkpoints reach H for all four candidates; evaluation receipts exist at every GRID fidelity; failed attempts did not mutate sealed evaluation receipts. Interrupt/RAM failures charged upper-bound or partial train that inflated physical accounting but curves remain readable under absolute fidelity continuation.

## Per-candidate final checkpoints

{
  "R_A": 300000,
  "R_B": 300000,
  "R_C": 300000,
  "R_E": 300000
}
