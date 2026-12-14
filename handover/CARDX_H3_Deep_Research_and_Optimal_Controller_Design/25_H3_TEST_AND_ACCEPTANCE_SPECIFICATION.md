# Verification and acceptance specification

These are tests to implement after approval. Numerical checks.py and fixed contrasts are the only design-time checks in this package. Neither is an H3 runtime acceptance result.

|Suite|Fixture and oracle|
|---|---|
|Blindness|Two archives identical through the paid prefix but swapped future winners, missing future seed or changed future cost. Identical current views, prices, decisions and logs except inaccessible audit metadata. No look immediately after TRAIN. Direct future requests denied.|
|Determinism|Replay bytes with reordered input dictionaries and fixed permutation. Same decisions, rank and hash. One revision consumed once. Duplicate settlement does not charge or reveal twice. Stale action denied.|
|Eligibility|Enumerate integer triples n=20,40. Check exact inequalities, lexical ties, raw collision even on goal, overlap with no collision, unknown event, timeout and missing receipt. H2 priority parity at n=20. Reject impossible z+u. Never combine older checkpoints.|
|Pivots|17 cases 1,2,6,9, permutation tie and categorical source=0, capped candidate, irrelevant loser changes. A change to ordinal-only winner counts. Count moves, not individual rows. Close threshold equality included.|
|Control|Three independent registered arms, one lease, 50k last place still has an obligation. Restore only a due candidate. D takes at most 11 training, 15 screen batches, one verification and one full slot. If cutoff has no eligible and pair cannot fit, abstain. A declined extra must not block an affordable required step.|
|Lifecycle|Fault injection before and after checkpoint/receipt publication, missing replay sidecar, wrong ratio, wrong label, stale auth, wrong seed, policy digest mismatch. Recovery of a committed receipt idempotent. No blind retraining, ledger mutation or second slot after failure.|
|Resources|Exact equality and one-unit shortage per dimension. Reject cross-subsidy, tampered seal/reserve, attempted downward correction, unknown outstanding work, second writer, RAM pressure, disk shortage and split ceiling. Synthetic e=5 vs 300 and T=1040 vs 2100. A 1500/45 observed shock against 1040/5 forecast charges actuals and rechecks caps. Emergency shutdown remains possible.|
|Sampling|Fresh effective seeds, no wrap after 100, panel/hash collisions, wrong block, duplicate receipt, unreserved call, unauthorized final role. Compare fingerprints/RNG before and after extra evaluation. Verify common panel partners registered before outcomes.|
|Statistics|Test CP tails near 55/56, 4/5, zero unsafe at n=20, eligible but unverified, n=40 zero unsafe still insufficient under simultaneous early gate. For a finite schedule generate null streams at both boundaries, measure family errors and MC uncertainty. No repeated-peeking certificate.|
|Lock|Successful H screen followed by pass, failure, missing or interrupted V. Only one token, no alternate winner. V budget short by one step denies admission. Explicitly try a competing candidate after rejection and require denial.|
|Seed|Deny ADD_SEED in pilot even with spare time. Reject checkpoint clone, reused RNG, unequal horizons, underfunded pair and variance estimate with m=1. Synthetic high seed variance leaves uncertainty after hundreds of scenes.|
|Forecast|Identical prefix late winner/loser from A6. Forecast disabled or full support. Deliberately overconfident model loses to persistence in one world. Calibration gate must reject. Whole-lineage split, no shared group leakage.|
|Regression|Existing H2 Astra, replay, accounting, registry, donor and smoke fixtures retain exact outputs. Frozen H2 digests unchanged. No production imports in offline policy.|
|Economics|Compare role counts, attempts, commits and unknown bounds against separate receipts. Simulate failed subset overlap, cold/warm switches, overhead > expected savings and fewer than break-even uses. No charge duplication.|

Offline engineering GO requires zero invariant violations, deterministic replays, no hidden-suffix influence, integer gate checks, complete censored-cost audit and preserved legacy tests. Live engineering GO additionally requires a separately authorized bounded smoke with exact frozen-policy isolation and segment equality. Missing costs or inability to enforce caps blocks live approval. Scientific GO is governed by 21 and 26. An offline pass does not imply either of the subsequent decisions.

Future Phase 5 evidence names from the Master Plan are CONTROLLER_SPEC.md, DECISION_LOG.jsonl, CALIBRATION_REPORT.md, COMPUTE_QUALITY_FRONTIER.csv and CONTROLLER_DECISION.md. Do not populate those with fictitious runs. This review package is separate from those future submissions.
