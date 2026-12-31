# Recovery review

Current behavior: STOP is cooperative. The controller checks before the next reservation. The current operation can take hours. An expired approval, memory or disk failure, crash or reboot can still leave an unsettled or failed reservation. Keep its journal and files intact. Ordinary resume must refuse those states.

## Proposed recovery, not implemented

1. Acquire the exclusive writer lock. Verify source, approval, manifest, seed block, journal chain, parent receipts, prefix, replay and every active member file. Quarantine unlinked output and reject conflicting histories.
2. Preserve the original attempt. For a dead writer charge outstanding durable interaction and update upper bounds, including unspent grant chunks. Reconcile only from independently verifiable evidence. Never refund by rolling back a model.
3. For a resource failure require a fresh capacity check. For expiry require independent reauthorization referencing the old identity and remaining budget. If remaining ceilings cannot fund the next complete operation, stop for review.
4. Resume from the last fully settled cohort and RNG state in a new linked attempt. Never mix partial members. Include reconstruction, API and verification costs across attempts. Do not repeat uncertain provider dispatch or held-out access without explicit reconciliation.
5. Before deployment fault-inject every reserve, publish and settle boundary and prove idempotence and unchanged ceilings.
