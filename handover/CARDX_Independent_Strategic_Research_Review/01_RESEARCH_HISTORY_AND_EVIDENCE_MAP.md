# What survived the successive research designs

Independent review | 12–13 December 2026 | Read-only science boundary

Evidence IDs resolve in 18. INDEPENDENTLY_VERIFIED means a calculation or inspection here. VERIFIED_FROM_RAW_ARTIFACTS refers to recorded rows or receipts and does not guarantee simulator truth. REPORTED_NOT_INDEPENDENTLY_VERIFIED includes prior test results. EXPLORATORY denotes inference scope even when arithmetic is independently verified. CONTRADICTED, NOT_VERIFIED and MISSING_EVIDENCE distinguish contrary evidence, insufficient validation and missing observations. These categories apply to claims, not whole projects.

## 1 · CARD++ and what the failed rankings measured

**C1–C3.** A proposal passed static and dynamic checks before offline Gate 1, short online training at Gate 2 and continued finalists at Gate 3. In the dedicated H10 path selection among passers used the legacy composite without the optional learnability bonus. Its 150k short and 1M finalist defaults are different from the labeling archive. The latter used 50k per reward and seed (1, 2), 50 common deterministic development cases per trial, 60 trials, legacy SAC warmup 1,000, initial entropy 0.1 and legacy reward normalization defaults. Earlier selection, rewrites and four archive concentrations (16/8/1/1 LLM programs) prevent random-sample interpretation. Distinct syntax does not imply independent designs.

I filtered baseline_metrics.rewards by kind=llm (26 of 30), ranked the profile composite against online.mean_progress, recomputed Spearman and intersected descending top-five indices. Controls excluded here. No rescoring or simulator calls.

|Bank / profile|ρ|Shared top five|
|---|---:|---:|
|480 legacy_effective|−0.645812|0|
|480 v2|−0.815385|0|
|Balanced 240 legacy_effective|−0.374359|0|
|Balanced 240 v2|−0.731282|0|

Minimum archived mean collision among those 26 was 45%. None can have both seed rates ≤10%. Constrained recall with no feasible positives is undefined. Progress on the same scenes was fairly rank-stable across two seeds (audit reports +.936), yet success occupied only 0–8% in that short archive. Inverting the score post hoc would optimize the wrong target. Frozen-policy trajectory separation cannot see how a new actor changes occupancy, exploration and the critic's targets.

**C4–C5.** Across all 30 I averaged the archived within-reward CPS agreement values at 1 and 20 steps (0.853276, 0.789624). The corresponding top-five archived collision means, weighting ties by fractional shortlist membership, were 59.8% and 62.9%. Pair labels were aggregated within anchors and scenarios, not 570 independent trials. Six anchors, three development scenarios, 36 branches and no goals severely limit coverage. Expanded Step 7 still had directional goal information from one anchor. Good local agreement can reward fast hazardous movement.

For Step 8 I sorted the same 30 by balanced pooled effective support and averaged the five highest archived outcomes. Success/collision = 2.60/54.60%, versus population means 2.733/53.267%, the expected uniform five without replacement. Stored early/late critic-loss rank correlations are −.8505/−.9132. A small or consistently scaled TD target can lower loss independently of task value. There was no untouched compatible validation family at Step 9.1.

**C6–C7.** Older observations could miss the native pre-motion collision on the transition being rewarded. Commands and clipped motion differ. The feasibility pilot stopped before its first 200k checkpoint. These are separate implementation and missing-data problems. The later Mini Clef comparison screened three rewards at 1/5/10k on two seeds, then took only the prespecified 22M seed to 650k, skipping Gate 2. Stage-aware V4.3 replay exhausted its conservative acquisition allowance without a nomination. Crediting that cohort with validating Gate 2, or with an independent-seed learning-curve predictor, would be incorrect. The old H10 B velocity feature depended on the world origin (3,622/19,666 sign disagreements in two prefixes reported by the separate autonomous lab). This supports semantic testing. I could not verify the attribution to a JRAS H10 environment defect or a subsequent controlled policy benefit. Historical B is unrelated to CARD-X B.

## 2 · JRAS

**J1–J3.** The reference JRAS checkout and the Jiras campaign workspace are separate. Diagnostic and repair routing can expose a wrong sign, an aliased observation, a poor exploration strategy or a faulty backend. Solving an injected defect does not estimate savings over direct repair. The learnability report found tabular Q passing two families with no PPO configuration passing. In the 7-hour study the summary's listed B/C learning phases sum to 310 runs. The A register contributes the other 60. Recorded total 370 runs, 1,919,220 train, 9,180 evaluation, plus 786,400 planning updates. On a hard finite family experienced-state resets moved the reported fresh-seed outcome from 0/5 to 5/5, while Dyna tied reset alone at 1,228. Phase D was gated out. A table over finite observations and reset access cannot simply be assumed for continuous actions with hidden simulator state.

Overnight v2 separately reports 4,984,640 measured training and 466,526 evaluation in ANALYSIS. Adding conservative reservations of 15,000 and 1,500 reconciles the final charged 4,999,640 and 468,026. Positive reset evidence did not establish general semantic selection or safe navigation transfer. Decision NO_DEFENSIBLE_FINALIST. Retain the intervention/control discipline and bill failed work. Drop automated fault routing as a thesis dependency.

## 3 · CARD-X

|Stage and source|Evidence|Interpretation|
|---|---|---|
|X1, phases 0–1|Two mock proposals through SAC and feedback, NO_SELECTION. Phase 1 attempted 1,668 training/probe, 818 development, 697 reconstruction.|Bounded CPU engineering only. No verified live LLM loop.|
|X2, Native|At 100k clean/unsafe 40/20% and 30/50%. Prior audit found 869 common training starts despite different nominal seeds.|Short Native remains unqualified. Neither independence nor a universal 300k requirement follows.|
|X3, 3C.1|25k recipients. Goal A/B training collision .9914/.9588, safety A/B success zero, safety B timeout .7312.|Reducing collision by waiting is inadequate. The bank, objectives and horizon changed later.|
|X4, RQ-0/1|Protected events plus shaping, offline/online parity. Correction downgraded continuation claims. Later small standalone continuation qualified.|Preserve event separation. Never infer long-run equivalence from a short restart.|
|X5, RQ-2/3|Failed seed-13 scout spent 30k with no usable checkpoint. Fresh A reached 13 clean and 3 unsafe. Unpaired B 9 and 3, at 300k.|Both exploratory. B pause leaves physical uncertainty. A was selected after observing viability.|
|X6–X9, H1|Initial interrupted control, two completed paired blocks in opposite order. Both shared arms reached consecutive screens at 100k. See 09 for all counts.|Repeated conditional learning signal. Block 1 exceeded the physical limit. Block 2 control has an uncertain tail.|
|X10–X11, engineering|Initial post-H1 NO_GO then conditional serial GO after hardening.|No lifting of the scientific boundary. No authorization inherited.|

**Implication.** Implementation error, restricted coverage, few independent families, misaligned endpoints, horizon censoring and actual optimization difficulty all have evidence. Their separate shares in the negative outcomes are unidentified. An adequate replication must change one scientific factor within a pair, preserve event semantics and include all failed attempts.

## 4 · Evidence arriving during review, 13 December

X13–X15 supersede the earlier snapshot. An independently initiated two-arm Reward C execution completed before delivery. No part of it was run by this review. A new initialization and a different 20-start development panel support a third conditional recurrence. C is an adaptation of hist_llm_r60369b51, preserving protected events, clipped progress and adding quadratic discomfort and stall. The source archive rarely activates these terms. The donor remains the same. See 09 for reaggregation. The source changes, elapsed project state and C outcome are disclosed because they change the next experiment. A protocol amendment proposed here cannot be attributed to the C run.
