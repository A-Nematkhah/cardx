# File-level implementation handover

This is a proposed change list only. Current source evidence is in 19. No H3 package exists in the inspected src/cardx tree. Start with a pure offline layer and keep all live paths denied. Use standard-library dataclasses, fractions, math.comb/log, immutable tuples, typing and existing digest helpers. No scheduler training, new SAC, persistence service or runtime import of upstream sources.

## Future offline changes

|Proposed path|Responsibility and API|
|---|---|
|src/cardx/h3/__init__.py|No side effects or heavy imports.|
|src/cardx/h3/contracts.py|Frozen data types below, schema validation, receipt projection and reason codes. Read H2 value types only.|
|src/cardx/h3/rule.py|Pure functions for finite-look diagnostics, priority, pivotality, completion-path filtering, D/A/F0 and terminal gate. State transitions applied by owner. Optional C deliberately absent.|
|src/cardx/h3/offline.py|Prefix-only adapter to the H2 execution owner, integer batch cursors, quotes, synthetic and archive capability checks, append-only decision events. The decision object never holds this adapter.|
|src/cardx/h2/registry.py and h2/contracts.py|Factor common validated arm construction from admit_search into a small internal helper. Retain all legacy allowlists. Add separate offline-only entry for an explicitly typed external policy without enabling live flags. No new H2 baseline ID pretending to be H3.|
|src/cardx/h2/engine.py and h2/replay.py|Factor existing committed age and accounting transition to permit deferred evaluation in a new explicit offline path. Keep existing run and _apply_train behavior identical. Introduce a private paid-batch source behind the owner. Never pass PrefixReplayer to a policy. Preserve old observation on legacy path only.|
|configs/h3_offline_v1.json|After approval, translate 24 into offline schema. Unknown fields, null required inputs on attempted dispatch, mismatched H or ratio, invalid n and any live key fail closed. No auth file generated.|
|tests/test_h3_rule.py, tests/test_h3_offline.py, tests/test_h3_statistics.py|Use cases in 17 and 25. No simulator imports. Preserve tests/test_h2_policy.py, test_h2_replay.py, test_h2_registry.py, test_h2_search_accounting.py and test_h2_astra_parity.py under tests/.|

Proposed signatures below are design notation. Key and Digest are immutable value types. Use integer microseconds for comparisons and canonical serialization.

~~~text
Key(search, candidate, seed_bundle_sha, regime)
Binding(key, reward_sha, lineage, ordinal, donor_sha, ratio, age, updates, checkpoint_sha, policy_sha)
Episode(case_id, effective_seed, initial_state_sha, observation_sha, success, collision, overlap_steps, steps)
Batch(binding, panel_sha, index, episodes: tuple[Episode,...], receipt_sha, complete)
Look(binding, z, u, n, batches, descriptive_bounds)
ArmView(binding, lifecycle, resume_ok, due, excluded_reason, looks, seed_summaries, forecast_support)
Resources(train, updates, screen_steps, screen_n, verification_steps, verification_n,
          reconstruction, active_us, cpu_us, elapsed_us, disk_bytes, peak_ram_bytes)
Quote(action_id, rev, marginal_us, maxima, completion_maxima, allowed, reason, price_version)
View(header_sha, rev, phase, ordinal_keys, arms, open_obligations, free, protected, quotes, slot, lock)
Action(kind, key_or_none, target_or_n, binding_sha, batch_id, rev, reason)
Decision(view_sha, considered, rejected, chosen, reason, price_version)
project(settled_prefix, signed_header, read_only_quotes) -> View
rank(look: Look, ordinal: int) -> tuple
pivots(cut: tuple[Look,...]) -> tuple[int,...]
possible_completions(view: View, action: Action) -> tuple[Resources,...]
choose(view: View, cfg: Config) -> Decision
passes_verification(z: int, u: int, n: int, scheme: Scheme) -> bool
dispatch_offline(action, expected_rev, owner) -> Receipt | ChargedFailure
reduce_receipt(previous, receipt) -> CommittedPrefix
~~~

Considered actions include maxima, reserve check, rank and rejection reasons. Log monotone event ID, revision, previous digest, view, chosen intent, all rejected alternatives, effective exclusion, quote, admission receipt, actual counters before/after, observed batch digests, lock identity and stop status. Canonical serialization forbids NaN. Reconstruct the same action and hash from a logged view. Avoid exposing digest changes of hidden suffixes to the policy. Full archive digest belongs only to the audit owner.

## Future-blind simulator contract

World owner indexes records by regime, pool, seed bundle, candidate, age, checkpoint, batch and outcome type. Declare feasible request shapes from protocol before seeing outcome values. TRAIN spends its price and reveals committed identity only. Evaluation buys exactly the next block. Earlier looks remain visible but not re-countable. A matched comparison commits all requested partners before reading paired outcomes. ADD_SEED requires a predeclared independent path. If an archive lacks it return UNSUPPORTED before execution. If a funded observation is missing after admission, debit known actual or conservative liability, mark CENSORED and close. A real archive cannot produce a 40th scene from twenty. Bootstrapped rows are sensitivity analyses only. Never mix generated suffixes with historical returns under the same evidence label.

Precompute synthetic latent paths with keyed random streams by world, reward, seed, age and scene. Common uniform variates induce paired scenario difficulty when requested. Generate mutually exclusive outcome categories. Keep latent truth, cost shocks and censored tails outside View. Pause preserves position and charges I/O, resume checks exact binding. Exhaustion stops before negative resources. Lock consumes the single blinded synthetic verification stream. Only after irreversible closure can an auditor compare hidden winners. Use static availability metadata independent of hidden outcomes to avoid survival leakage.

## Later integration only, outside offline authorization

* Add a distinct externally approved execution scope at the resource owner. Reuse h2/adapter.py shared execution body by refactoring the approved common segment, never relabel H3 as H2_LIVE_OR_SMOKE. Add explicit approval digest, age and sidecar matching and exact donor validation. Extend existing journal/supervisor guards to non-bucket dimensions and disjoint verification liabilities. Serialize admissions independently of the policy. No generic budget allocator rewrite.
* In scenarios.py permit a sealed list of nonoverlapping blocks for development with all effective intervals and historical hashes checked. In run.py extend validate_checkpoint with an explicit authorized block descriptor selected by the owner. Check its digest against the immutable scenario roster in addition to the existing model binding. Pass only the authorized seed, start and n to evaluation.evaluate under the same frozen/RNG protections. No edits to run identity during continuation. Use unique receipts by policy and batch. Give the verifier an exclusive independent development block, never route project final data through development. Existing one-block defaults remain unchanged.
* Provision up to 3×6 base and 3×2 optional candidate/age labels before selection, each with disjoint 20-scene blocks or an outcome-independent allocator. Only 11 base and four extras can be spent. Allocate distinct validation seeds before wrap at 100 plus a separate 100 block. Preflight cross-role initial states and observations under separate authorization. Remove duplicate scenarios, never replace inconvenient outcomes. If exact identity cannot be guaranteed, stop.
* H4 can supply an immutable descriptor digest and component provenance at candidate registration. H5 can consume a redacted closed-search development summary on a later authorization. New rewards require new IDs and learners. No verifier rows, current-arm mutation, REFINE or generation-count change.
