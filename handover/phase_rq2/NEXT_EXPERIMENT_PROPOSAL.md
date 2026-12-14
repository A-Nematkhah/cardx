# Next Experiment Proposal

Generated: 2026-12-09T10:50:19.706174+03:30

## Blocker

RQ-2 300k scout did not complete. A Windows atomic-replace `PermissionError` halted training near 30k without a verified checkpoint.

## Recommended next (requires new authorization)

1. Keep the hardened `atomic_output` retry.
2. Use recovery checkpoints denser than eval boundaries (e.g. every 10k) while still evaluating only at 50k…300k.
3. Resolve identity / deterministic thread capture inside the deterministic CPU context.
4. Authorize either:
   - a **fresh** 300k scout with a **new** full train budget, or
   - an explicit residual-budget protocol (scientifically weaker; not equivalent to the frozen 300k plan).

Do not auto-start RQ-3 / H1 / transfer / Phase 4.
