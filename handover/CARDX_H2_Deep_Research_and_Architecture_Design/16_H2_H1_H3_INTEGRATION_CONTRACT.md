# H1 and H3 interfaces

The learner owns policy state. The executor owns exact training, publication, billing and observation. The scheduler reads an immutable prefix and returns an intent. Only the admission layer can turn that into work. H2 permits TRAIN to the next grid point with required EVALUATE, PAUSE, RESUME and terminal LOCK or ABSTAIN. There is no independent selection of another panel, seed or reward mutation.

|Proposed typed interface|Existing basis|Additional guarantee|
|---|---|---|
|register_candidate(spec,study) → ArmKey|run identity, event_aware_reward_identity, PanelRegistry|Immutable hashes, paired streams, reject duplicate lineage, sealed order before work|
|train_until(candidate_id,seed_id,target_committed_steps,grant) → Commit|LearnerSession.train_until, checkpoint.advance, matched worker|Absolute age up to H, no-op at verified equal cursor, block on any gap or lower target|
|evaluate_checkpoint(key,commit,panel,grant) → Look|validate_checkpoint and isolated_evaluation|Exact role, digest, one receipt per tuple, no training-state drift|
|pause_candidate(key,expected_revision,reason) → ArmState|checkpoint_link and verified_checkpoint|Persist restore eligibility, no live replay or hidden spend|
|resume_candidate(key,revision,grant) → Lease|restore_checkpoint or later restore_shared_checkpoint|Meter reconstruction, check ownership and full identity before exposure|
|get_candidate_state(key) → ArmState|run and checkpoint metadata|Atomic revisioned read|
|get_learning_curve(key,through) → tuple of Look|Evaluation receipts|Prefix only, reject access beyond visible frontier|
|get_resource_state(search) → ResourceView|BudgetJournal.snapshot, PhysicalWasteLedger|Search and child charges plus unresolved reservations|
|select_next_training_block(view,policy) → Intent|New pure decision function|Deterministic, no file access, no actions executed|
|finalize_search(view,task) → Lock or Abstain|New pure terminal decision|One eligible hash, independent verifier handled outside policy|

## Future 2×2 experiment, conditional only

|Replay / allocation|Uniform full A|Protected D|
|---|---|---|
|Own only|Y00 baseline|Y01 H2|
|Frozen shared|Y10 H1|Y11 H1 + H2|

For each metric use paired cells on the same reward panel, scenario manifest and seed bundle. Estimate H1 conditional contrasts Y10−Y00 and Y11−Y01, H2 contrasts Y01−Y00 and Y11−Y10. Main effects average the corresponding contrasts. Interaction = Y11−Y10−Y01+Y00. Include abstention and failures in denominators. Compare selected policies separately from matched candidate trajectories. Conditional on the fixed donor the units are searches, not recipients. A donor-general claim needs independent donor groups.

One frozen 300k donor A, verified existing digest, ratio .5, same relabeling, warm-up, sampling schedule, own replay, RNG and sidecar contracts for both shared cells. Validate compatibility of every proposed reward first. H1 changes training curves so run a separate shared calibration. For the factorial contrast keep D's numerical rule identical across cells. A newly optimized rule per regime defines another experiment. No growing pool, cross-arm insertions, schedule-derived donor evidence or restored state shared across treatments. Charge donor generation, validation, storage, loading and relabeling, publish both marginal and donor-inclusive costs and show dependence on reuse count. A future paired four-cell block costs 4.3M planned recipient interactions plus donor-related costs and evaluation before failures.

H3 may later replace select_next_training_block with a joint policy for TRAIN, EVALUATE, ADD_SEED, PAUSE, RESUME, LOCK and ABSTAIN, calibrated forecasting and sequential risk control. H2 supplies views, stable action receipts and independent safety observations. H3 must not acquire simulator handles or bypass budget checks. No H3 controller, seed allocator or refinement loop is part of this package.
