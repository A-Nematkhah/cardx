# Integrity corrections (post integrated live smoke)

## A. Checkpoint digest
`live_driver.resolve_genuine_checkpoint_digest` requires an on-disk `checkpoint_link.json` whose `checkpoint_sha256` matches `checkpoint.json`. Synthetic digests from `search_id/candidate_id/age` are removed.

## B. Eval worker binding
`_integrated_live_eval_worker.py` enforces expected checkpoint digest (mandatory for verification), reward identity, scenario registry fields, kind, and settlement. Records `physical_evaluation_steps` separately from `charged_evaluation_interactions`.

## C. Authorization / execute separation
`--execute` requires an existing `--authorization` file and never creates one. `--prepare-authorization-only` is the only path that seals a new authorization.

## D. No automatic physical retries
Segment and eval dispatch refuse `-rN` re-execution unless `allow_physical_operation_retries` is explicitly true. Complete receipts may be recovered without new physical work. Historical `g1-train-4` / `-r1` rows are preserved and reconciled without journal mutation.

## E. Campaign limits
`campaign_resource_ledger.json` persists cumulative ceilings across restarts and is checked before dispatch.

## F. Physical vs charged evaluation
Receipts store both actual summed episode steps and conservative `episodes * 200` charges; budget enforcement remains conservative.

## G. Durable restore without new sim
Focused regressions plant/verify checkpoint links and receipt recovery with deterministic workers only (zero simulator spend in this package).
