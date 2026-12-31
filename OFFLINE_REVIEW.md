# Offline review of CARD-X

The evidence below refers to the original commit b443766ce5306ebf181c188741bae5980516313b. Paths beginning with an unqualified module name are relative to src/cardx/integrated. Review branch: review/offline-integration-af.

| Claim | Verdict | Baseline evidence and reproduction | Action |
| --- | --- | --- | --- |
| A. H5 disconnected | PARTIAL | search_pipeline.py:36–62, literature_fixture.py:18–29, architecture_a_feedback.py:79–85. A prompt already reached the fixed mock. Its triplet depends on the generation only. Missing schema, manual and HTTP inputs were reproduced. | cd069e1. Preserve fixed controls. Add prompt-bound manual and HTTPS responses and three total attempts per external generation. Tests in test_providers.py. |
| B. Harm or rejection discards earlier success | CONFIRMED | architecture_a.py:203–225 and search_pipeline.py:83–89,169–184. At 50k, one slot with 16 unsafe and two with one unsafe stopped the cohort. Noncomplete status cleared selection. | 669c316. Thin3 ranks harmful members last. All harmful or rejected means no nomination for this generation. A valid prior lock survives. The pair retains its safety stop. See test_mixed_harm_is_ranked_last_only_for_thin3 and test_later_harm_and_rejection_preserve_lock. |
| C. Cooperative STOP poisons resume | CONFIRMED | baseline_physical.py:164–166, src/cardx/resources.py:410,484, baseline_pipeline.py:330–335,381. A STOP file made an otherwise valid in-stage guard raise immediately. Noncomplete settlements cannot resume. | f953cfe. Observe STOP before the next operation. Immediate expiry, RAM and disk failures remain. See test_stop_waits_for_settlement_but_resource_guards_remain and RECOVERY_DESIGN.md. |
| D. Inconsistent defaults | CONFIRMED | search_pipeline.py:17–25,39. physical_config(search_config()) raised an evaluation and update overrun. | dc13f35. Default to Pm Thin3. Fixed proposals remain the safe deterministic default. Explicit full stays explicit. See test_defaults_match_declared_and_implicit_thin3. |
| E. Random veto and overlapping streams | CONFIRMED | architecture_a_protocol.py:8–28, search_pipeline.py:55. Exactly 697 of 1,000 original batches failed. Batch 2 at seed 0 equalled batch 1 at seed 1. | aa47392. Seed streams by run, generation and slot. Reject duplicate semantics and screen each draw. Fail closed after 256 draws per slot. All 1,000 post-change batches passed. This conditions the random comparator on admission. |
| F. No final verification | CONFIRMED | architecture_a.py:52,132, population_physical.py:47, search_pipeline.py:172–185. The plan included 100 episodes, the physical budget contained only 72,000 development steps and dispatch ended at lock. | fd26904. Reserve one additional 20,000-step maximum for a frozen selected model. Independent receipt and locked generation seed. No post-verification selection. Test CLI and physical fixtures use a fake environment and seed 777. |
| G. Update-to-data ratio differs | CONFIRMED | src/cardx/h2/population.py:57,185,227 and src/cardx/learner.py:13,46. The matched clock uses active count, the standalone clock uses one. | Design only. |
| H. Gate is excessively strict | NOT REPRODUCED | src/cardx/h2/contracts.py:5–7,24 and architecture_a.py:210–225. Counts 9/2 pass and 8/2 or 9/3 fail. Synthetic boundary checks cannot estimate false exclusion. | Design only. |
| I. Generation and seed confounding | PARTIAL | seed_blocks.py:25–31 and architecture_a_physical.py:43. Training seeds shift by 3,000,000 each generation. Measured bias or a gain due to luck cannot be inferred here. | Design only. |

## Offline qualification

Baseline: 26 passed, 0 failed, 0 skipped (48.32 s). Final source fd26904: 34 passed, 0 failed, 0 skipped (45.90 s). Both used CARDX_EXECUTION_SCOPE=offline, Python 3.10, repository src and pytest with plugin autoload disabled. The physical-route fixtures substitute synthetic environments and counter-only updates in a test-scoped reservation. No calls to external providers, scientific verification cases, actual optimizers, or simulators. The HTTPS client was exercised only through a fake connection. Historical fingerprints are not interchangeable.

The sweep used Counter(admission(profile("Pm","thin3",5), random_batch(i)).get("reason","pass") for i in range(1000)) on the base and the same admission predicate on the corrected generator. No simulator data were used.

## Experimental design proposals only

### G. Separate the reward comparison from discovery efficiency

Freeze the selected reward before validation. Retrain native, handwritten and selected rewards from scratch using identical standalone H10 SAC settings, replay capacity, initialization, environment seed schedule, warm-up, one update per eligible transition and 300k interactions. Pair the arms within several fresh, preregistered independent seed blocks. Include all runs, failures and abstentions. Use block-level paired differences and uncertainty intervals for clean success, unsafe and timeout rates. Report optimizer updates, evaluation, reconstruction, wall time and provider usage separately for discovery and retraining. Repeated episodes from one policy are not independent training replicates. A 3/2/1 winner versus a standalone policy cannot isolate reward quality.

### H. Calibrate outside the final panel

On separate calibration blocks, collect native and handwritten checkpoint outcomes at 100k and 300k even for hypothetical failures of the 100k gate. Replay the frozen 9/2 gate on 20-case panels. Estimate rejection of later safe successes, promotion of later unsafe policies and expected abstention by block. Quantify uncertainty with block resampling. If the gate misses too many later successes, preregister a small threshold grid and a safety constraint, select on calibration blocks only, and validate on unused development blocks before freezing a future protocol. Existing thresholds and harm stop remain unchanged.

### I. Isolate seed variation

Prefer a cross-evaluation of frozen generation rewards on the same fresh training seeds with matched budgets. Estimate within-seed reward contrasts and summarize across independent blocks. Alternatively counterbalance seed assignment to generation positions across independent searches, keeping every search's validation cases matched. Reusing one training seed throughout a search reduces immediate variance but risks overfitting that seed. Treat a lone search trajectory as descriptive.

## Limits

The original physical launcher requires a pinned authorization (baseline_physical.py:128–153). No permitted real short-run entry point or existing approval was available. Real CrowdNav/SAC smoke remains blocked. No guard was disabled for a real run. A grant for a long run is not an appropriate substitute. Approval of a distinct bounded harness, external transport qualification, failure reconciliation and scientific validation remain separate decisions. No local model, H3, adaptive generation count, or Arena changes were introduced.
