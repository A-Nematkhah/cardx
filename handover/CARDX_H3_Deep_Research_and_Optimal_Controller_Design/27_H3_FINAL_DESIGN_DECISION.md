# H3 design decision · review copy

~~~text
H3_PRIMARY_OBJECTIVE = TASK_A_CONSTRAINED_NEAR_BEST_REWARD_AT_H
H3_PROPOSED_NOVELTY = DECISION_SENSITIVE_REMEASUREMENT_AND_MATCHED_CONTINUATION_UNVERIFIED
H3_NEAREST_COMPETITOR = LARES_AND_ORSO_WITH_MF_BAI_FEASIBLE_ARM_ID_AND_ADASTOP_AS_SUBPROBLEMS
H3_RECOMMENDED_ARCHITECTURE = D_CONSERVATIVE_HYBRID_ABOVE_H2
H3_PRIMARY_CONTROLLER = D_RULE_ONLY_SINGLE_FINALIST
H3_ADVANCED_CONTROLLER = CONDITIONAL_ROBUST_EXPECTED_RISK_REDUCTION_PER_SECOND_DISABLED
H3_FALLBACK_CONTROLLER = F0_UNIFORM_100K_THEN_ONE_ELIGIBLE_OR_ABSTAIN
H3_UNCERTAINTY_MODEL = FIXED_POLICY_CATEGORICAL_SEED_CLUSTERS_UNKNOWN_H_TRANSITION
H3_ADAPTIVE_EVALUATION_METHOD = PIVOTAL_20_PLUS_OPTIONAL_20_FINITE_LOOK_DIAGNOSTICS
H3_TRAINING_ALLOCATION_METHOD = PROTECT_THREE_TO_100K_OPTIONAL_PAIR_150K_ONE_TO_300K
H3_SEED_ALLOCATION_METHOD = DISABLED_PILOT_CONDITIONAL_BALANCED_REPLICATION_RESEARCH_ONLY
H3_SAFETY_POLICY = EMPIRICAL_SCREEN_HARM_STOP_ONE_LOCK_FRESH_CP_CHECK_OR_ABSTAIN
H3_ACTION_COST_MODEL = VECTOR_ADMISSION_MEASURED_ACTIVE_SECONDS_COMPLETE_ACCOUNTING
H3_CALIBRATION_EVIDENCE = RELATED_DEVELOPMENT_ONLY_NONCOMPLIANT_INSUFFICIENT
H3_H1_H2_COMPATIBILITY = MODE_A_REUSE_CONDITIONAL_NEW_BATCH_AND_DISPATCH_GATES_REQUIRED
H3_PENDING_H2_DEPENDENCIES = OUTCOME_AGNOSTIC_CORE_CUTS_AND_COSTS_REQUIRE_LATER_REVIEW
H3_IMPLEMENTATION_READINESS = OFFLINE_SPECIFICATION_READY_FOR_REVIEW_NO_EXECUTION_GRANT
H3_SCIENTIFIC_STATUS = FALSIFIABLE_THESIS_CANDIDATE_NOT_QUALIFIED
NEXT_AUTHORIZATION_REQUIRED = RESEARCHER_DESIGN_ACCEPTANCE_AND_SEPARATE_OFFLINE_IMPLEMENTATION_SCOPE
~~~

## Direct answers to the 25 design questions

1. **Objective.** Maximize the probability of recommending a feasible reward within δ of best expected clean success at H, or correctly abstaining on empty pools, with separate physical ceilings and one independently checked H policy. See 08. A single-seed operational search observes only a proxy.
2. **Novelty candidate.** Test whether sensitivity of the provisional one-slot choice to a categorical outcome can guide fresh measurement versus paying for another common training age under a protected completion and verification budget. No proof of novelty.
3. **Adopt.** SH's common comparisons, ORSO's persisted reward learners as a comparator, LaRes-style selection as a comparator, vector feasibility, resource rationing, independent replication units and sequentially valid monitoring. See 03–07.
4. **Reject for now.** Monotone extrapolation, bias bounds without calibration, learned curve kernels, live reward evolution, posterior safety claims, stationary regret transfer and power estimates from one seed.
5. **Uncertainty.** Per-policy categorical counts and fixed-look bounds, separate seed-level variation with UNKNOWN allowed, and a distinct unknown transition to H. See 09.
6. **TRAIN vs EVALUATE.** Protect completion and verification. Remeasure only a pivotal uncapped policy when the price veto passes. Otherwise progress at the next authorized age or stop. Reassess ambiguity once at 100k. See 13.
7. **ADD_SEED.** Only in a later separately funded replication protocol with a useful full path, matched controls and a robust variance-reduction advantage. No pilot replication.
8. **Safety.** Empirical screen, harm review at 16/20, immutable lock, fresh joint CP check and terminal rejection on failure. Conditional on the scenario law. No exploration guarantee.
9. **Forecast separation.** Key observations to immutable policies. A separate forecast field has simplex support and no authority to qualify a policy. Historical residuals are descriptive.
10. **Late learning.** Protect every 100k prefix and one possible extra paired age. Report omitted candidates and identical-prefix failure worlds. No guaranteed retention.
11. **Loss.** Hard safety/resource constraints, explicit adequacy, near-best error, omission, abstention and cost components. Use the binary decision loss only for a separately calibrated score.
12. **Estimability.** No reliable joint risk reduction per second. Prices are partly measured. Some evaluation predictions can be calculated under assumptions, but the training/seed transition law is unknown.
13. **Simplest useful controller.** Rule D without any fitted model or seed action. Test threshold A and fixed F0 alongside it.
14. **Advanced research.** Conservative one-step information value under alternative priors and independently validated transitions, including continuation obligations. Disable on ranking instability.
15. **Fallback.** F0 with a fixed 100k cut, one eligible arm to H, verification once or abstention. No fallback releases after a failed lock.
16. **Missing evidence.** Independent diverse complete paths, actual learner replication, additional fresh scenario streams, complete overhead and failure pricing, external donor replication, live H3 scope and powered comparisons.
17. **Pending H2.** Positive keeps PPT competitive, negative stresses later cuts, incomplete leaves inference open and may stop deployment. Never retune frozen H2. See 20.
18. **Donor price.** Cancel common sunk acquisition only in marginal comparisons. Report standalone, amortized and research investment totals with failed work before claiming any savings.
19. **Three candidates.** Three immutable identities plus a noncompeting external donor. Award the single nontransferable H slot before completion. No second H seed.
20. **Reuse.** Registry, contracts, adapters, replay binding, shared segment, exact recovery, frozen evaluation, authorization seal and resource journal in 19. Legacy scheduler remains a baseline.
21. **New code.** Small read-only view, pure rule, paid-batch offline connector, receipt transitions and tests. Later guard and panel extensions are separate. See 23.
22. **Smallest experiment.** One new triple with one bundle to measure mechanism use and cost, followed by a matched two-search pilot to compare outcomes. Full reference and independent confirmation require separate grants. See 21–22.
23. **Mandatory baselines.** Uniform Full and Progressive, SH, refreshed ORSO, LaRes sampler, frozen PPT ± probe, 100k Top-2, threshold A and D. Preserve incompatible historical baselines in research replay and collapse identical operational variants.
24. **Falsification.** No meaningful gain over best matched baseline, unacceptable safety or abstention, collapse at three arms, unsupported uncertainty claims or net negative economics. Inconclusive precision is distinct from equivalence. See 26.
25. **Thesis position.** Yes as a research question and falsifiable primary candidate. No as a demonstrated novel algorithm, validated safety method or proven compute saving. A careful negative result remains scientifically useful.

The next decision concerns acceptance of this specification and a separately scoped offline-only implementation. The separately observed live H2 boundary at packaging is WAIT_AT_H2_INDEPENDENT_VALIDATION_OPERATOR_SAFE_STOP. See 01 for the concurrent change. No H2 launch or resume authority follows from this report. No live H3 step follows automatically.

**WAIT_AT_H3_DEEP_ARCHITECTURE_DESIGN_REVIEW**
