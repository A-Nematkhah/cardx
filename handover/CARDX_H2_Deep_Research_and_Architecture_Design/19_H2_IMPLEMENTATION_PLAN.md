# Conditional engineering sequence

All paths in the proposed tree below are future files. No module exists by virtue of this document. Start only after explicit engineering authorization. Respect current local changes. Preserve existing scientific and operational contracts. Use standard library and already installed dependencies. No upstream import, external service, new package manager or database required.

~~~
src/cardx/h2/
    __init__.py
    contracts.py
    policy.py
    registry.py
    engine.py
    replay.py
scripts/run_h2_search.py
tests/test_h2_policy.py
tests/test_h2_registry.py
tests/test_h2_replay.py
tests/test_h2_continuation.py
tests/test_h2_admission.py
~~~

## Contracts • immutable values unless materialized from events

|Type|Required fields and validation|
|---|---|
|StudySpec|schema_version, unique search_id, explicit role and task, closed policy enum, ordered ArmSpec list, unique p permutation, code/config/protocol/budget digests, H, grid, recovery interval, scenario reservations, cutoff counts, evidence key, admission reference. Reject unknown keys, nonintegral counts, NaN and missing fields.|
|ArmSpec and ArmKey|candidate ID, reward SHA-256, canonical parent list and family, seed bundle ID and network/learner/stream seeds, environment and event hashes, resolved SAC hash, own/shared enum, ratio, nullable donor and relabel digests. Key includes search and seed.|
|Commit|arm key, committed t, G, progress denominator, link and manifest SHA, recorder cursor, policy digest, RNG and replay fingerprints, prefix length, journal settlement, previous digest.|
|Look|arm key, commit hash, role, panel digest, action mode, t, n, z, y, raw outcome counts, scenario receipt hashes, eval steps and timing. Require z+y≤n, exact case set and receipt identity.|
|ArmState|revision, lifecycle enum in 12, committed cursor, last visible t, commit reference, ordered look references, risk flags, probe obligation, last reason, resume eligibility, attempted train, G, eval, reconstruction, outstanding grant ID.|
|ResourceView / Grant|separate authorized, attempted, committed, wasted, outstanding and conservative counters, parent ID, child ID, worker fence, wall/CPU/bytes, scope, expiry if supplied.|
|SearchView|manifest digest, revision, immutable visible arms and receipts, p, current barrier and plan, remaining resources, ordered decisions including C pull history, no future metadata.|
|Intent|unique (search,revision,action,key,target), reason, input digest, sorted cohort and score operands. TRAIN/PAUSE/RESUME/LOCK/ABSTAIN or internal due evaluation.|
|Outcome|task, empirical lock, verification decision, reason, incomplete and censored keys, consumed cost vector, checksums. Oracle audit belongs to a separate namespace.|

Use canonical JSON serialization compatible with existing digests, sorted keys, exact integer counts, UTF-8 and a pinned float representation for C operands. Derive every policy state from the ordered prefix on replay. A stale expected revision is a conflict. For a public request to move over multiple grid points, decompose into consecutive authorized block transactions, observing every intermediate boundary and stopping for any intervening policy decision. A single worker never jumps over a scientific look. The proposal in 20 describes constants and required fields. It is intentionally nonexecutable. Implement a separate validated approved manifest. Never use a default to supply a missing authorization.

## Work order

1. **Contracts and pure policy, low–medium.** Create contracts.py and policy.py. Implement select_next_training_block and finalize_search from 11. No training imports. Use explicit mode and task, reject unsupported combinations, deterministic p. Unit tests cover enumeration and ties, probe obligation before stage two, incomplete terminal sets, B survivor finish, C guard and no eligible result.
2. **Prefix-only replay, medium.** replay.py provides a private cursor per (group,method,arm) over complete curves or supplied fixtures. grant_next(key,target) returns exactly one reached observation and charge. A separate scorer joins final outcomes after a signed close. Reconstruct A3–A5 including the synthetic cost model in 15, with clear synthetic labels. Produce the master-plan tables. Keep scheduling independent of parsing. Test by changing every future suffix.
3. **Registry and authorization, high.** registry.py implements 12 and view readers in 16 with a single writer. Build separate H2 admission from frozen scope and evidence. resources.py BudgetJournal.reserve/reconcile_interrupted and AuthorizationLedger give accounting primitives. Compose with a parent reservation event and child settlement keyed by attempt, crash reconcile under one fence. Scope all authorizations to study and target. Do not route H2 through accounting_integrity.dual_ceiling_interactions, whose whitelist is specific to H1. Use a new H2 envelope validator in registry.py and reuse metering primitives. Preserve H1 denials exactly. Unit test process faults with mocks first.
4. **Engine, high.** In scripts/run_h1_matched_arm.py isolate the already tested matched inner loop of train_and_reconcile from H1 authorization and arm completion. If approved, move just the bounded common stepping/publication portion to a small helper in src/cardx/session.py, taking explicit absolute stop_at, fixed config.steps, recovery interval and existing recorder/evaluation callbacks. H1 supplies stop_at=config.steps. Keep its public entry and guards. H2 engine.py supplies the authorized next grid target. No import from scripts into the library. Reuse make_sac, resolved_sac, checkpoint.advance/restore_checkpoint, recording.publish_checkpoint, checkpoint_link and recovery. No second SAC implementation.
5. **Evidence and resume, medium–high.** Before the first step verify reward and scenario bindings, then use explicit training.seed and separate paired network and learner streams as in the matched runner. Check get_resource_state before each grant and after recovery. Keep scout.index_checkpoint and reconcile_evaluations only for the matching scientific grid with a guarded evaluate callback. Refuse an attempted but absent evaluation. Permit a different smoke grid via an explicit engineering adapter, never by mutating global constants. Retain the latest two resumable bundles per arm, pinned pending checks and every scientific policy with receipts. If existing prune_recovery cannot prove those conditions for a given run, skip it and stop before storage limits. Preserve underlying ledgers, failed evidence and links. No rewrite of checkpoint serialization.
6. **Launcher, medium.** scripts/run_h2_search.py verifies approvals, memory and disk, supervises a child per authorized block and checks process-tree exit. Use the existing supervisor lifecycle as a pattern without Reward C path constants. Protect parent ownership for the whole search. A worker validates its own grant and current fence before simulator entry. Log watchdog sampling and charged uncertainty. Default mode offline, never discover a live run implicitly.
7. **Qualification and review.** First run only approved zero-transition tests. Separate tests with simulator or learning effects behind explicit authorization, even if named regression tests. Stage smoke in 17 requires another approval. Unchanged H1 behavior is a release condition. No live adaptive mode without the independent evidence key, exception only for explicitly authorized research pilot.

## Ceiling algorithm and complexity

For each additive dimension compute liability = settled physical plus outstanding worst-case grants plus unresolved charges not already represented. Reserve only if both physical and conservative residuals cover the action and all nonoptional remaining work under its plan. Reserve training to absolute target from durable cursor, G increment max(0,t−100) minus max(0,cursor−100), ≤4,000 development steps, one restore prefix ≤200 and required remaining terminal check ≤20,000 once. Preserve unspent recovery headroom within the approved overall cap. Never debit a grant again as a settlement. The 12k physical headroom is a study-wide allowance for one lost 10k segment and conservative precharges up to the remaining 2k. It never increases the scientific target. If a journal grant needs more, deny admission. Nonadditive disk and RAM must satisfy hard high-water and free-space checks. Precheck active time and CPU with a conservative bounded interval and monitor in flight. Stop issuing before headroom runs out. A watchdog overrun is a failed qualification even if later charged. Missing accurate timing is uncertainty, never zero cost.

Pure D costs O(K log K) per barrier and O(KL) observation storage for L grid points. C uses O(K) per decision with incremental means. Checkpoint IO scales with replay serialization, dominates policy runtime and needs measurement. Implementation effort is mostly fault-safe orchestration and verifying equivalence. Prioritize pure tests and a thin adapter. Defer compact replay, databases, forecasting, multiprocessing pools and all H3 allocation.
