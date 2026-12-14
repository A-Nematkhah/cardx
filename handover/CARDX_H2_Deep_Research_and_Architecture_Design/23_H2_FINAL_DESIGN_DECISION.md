# H2 design decision

## Answers to the 22 review questions

1. **Best-supported architecture.** One persistent serial SAC engine, uniform A as the current evidence-based default and D as the constrained optimization hypothesis. The design is optimal only in the limited sense of fitting one additional probe under the specified integer budget, two finalists and three warm rounds. Empirical superiority is unknown.
2. **ORSO.** Retain separate continuing learners, discrete pulls, forced initial coverage and a global spend counter. Isolate historical averaging, coefficient doubling and minimum-potential choice in comparator C.
3. **EvoNav.** Carry immutable ancestry, per-stage metrics and independent final scrutiny. Keep one reward and learner class throughout. The inspected local implementation is unofficial.
4. **SH / Hyperband.** Adopt equal target barriers, descending population and explicit min/max ages. B halves 4→2→1 at 100/200/300k. D softens the first cut and preserves two finalists.
5. **Reject.** No peak lock, generated replacements, changing rewards, cross-policy transfer, repeated brackets, asynchronous race, optimistic slope extrapolation, GP, assumed known bias or H3 confidence controller.
6. **Initial fidelity.** Measure at 50k, warm all through 150k before D's first cut. No current-family 25/75k calibration and frequent poor early isolated outcomes.
7. **Schedule.** Measure 50/100/150/200/250/300k. D allocates to 4/4/4/3/2/2 learners at these points. Preserve the final 300k comparison.
8. **Block size.** Fixed 50k, recover internally every 10k. Variable duration affects affordability and measured benefit. No reward-dependent resizing.
9. **Elimination.** No permanent research exclusion. B alone closes nonpromoted arms as a comparator. Charge D's unfinished arms as effective omissions.
10. **Late learners.** Preserve third rank for a 50k probe. Reorder at 200k. Fourth place has no guarantee. Benchmark against no probe, full A and U3. No empirical evidence yet of probe value.
11. **Safety.** Rank by threshold excess before clean count per 11. Halt the whole study at a scheduled y≥16/20 for review. Screen at H using z≥9 and y≤2. Verify a single lock independently or abstain.
12. **Unequal ages.** D compares only matching ages, C uses potentials for allocation. Task A locks at H only. A latest-policy comparison belongs to Task C.
13. **Minimum calibration.** Four genuinely distinct lineages × one paired seed × six complete looks exercises the decision. Repeat the same four on a second bundle and reserve unrelated validation groups. Fourteen informative independent all-hit searches would just support the .80 retention lower bound.
14. **Reuse.** Historical evidence informs the hazard, prices and candidate ages. No eligible training suffix discount. Zero complete matched H2 groups exist.
15. **H1.** Start isolated. Recalibrate separately with one immutable 300k A donor and ratio .5 only after approval. Use the paired 2×2 contrasts in 16.
16. **H3.** Joint choice of training, additional evaluation, seeds, predictive uncertainty, sequential risk control and adaptive stopping remains downstream.
17. **Existing code.** Reuse learner.make_sac, checkpoint.advance and restore_checkpoint, recording links, validation, PanelRegistry, BudgetJournal, metering and matched-runner lifecycle. See 07 for locations.
18. **Minimum delta.** Five functional H2 modules, a thin launcher, a bounded helper extracted from the matched worker and five test groups. No new SAC, replay format or simulator.
19. **Smallest prospective evidence.** One disjoint 1.2M uniform group with blinded replay after calibration. If successful, independently execute A+D on another group for 2.15M training to measure live savings. Four live methods need 3.8M.
20. **Unsuccessful.** Lost feasible winner beyond the gate, quality or risk non-inferiority failure, inadequate cost reduction or a cheaper equally effective simple control defeats the proposed advantage. Unresolved integrity or insufficient groups prevent inference.
21. **Fallback.** Six complete equal rounds when funded. Otherwise stop or separately register a smaller budget task. Never infer failure from an unreached endpoint.
22. **Integration evidence.** Exact cross-worker state, no missing charges, independent lineage/seed validation with lower retention bound ≥.80 and mean safe-top-two recall ≥.80, preserved quality and safety, ≥20% physical and wall benefit under 17 and a plausible calibration payback. Shared deployment needs its own evidence key.

## Formal verdict

~~~
H2_RESEARCH_OBJECTIVE = Reduce total physical RL work and active time while preserving strong feasible reward selection on frozen pools.
H2_PRIMARY_SCIENTIFIC_TASK = Task A, recover the best feasible reward at a common 300000 committed steps per policy under a fixed search envelope.
H2_RECOMMENDED_ARCHITECTURE = Serial disk-backed same-SAC engine, pure allocation policy, complete uniform calibration and separately gated protected continuation.
H2_SELECTED_UPSTREAM_MECHANISMS = ORSO learner-local state and block clock, EvoNav stage records and lineage, synchronous SH barriers, freeze-thaw suspension, uniform round-robin control.
H2_PRIMARY_SCHEDULER = D research policy, four to 150k, top two plus third probe to 200k, best two to 300k by safety-tier then clean ordering, 19 blocks.
H2_FALLBACK_SCHEDULER = A, all four in fixed order for six full 50k rounds, 24 blocks if authorized, otherwise stop.
H2_INITIAL_FIDELITY = First observed at 50000, no differential decision before 150000 in D because early isolated ranking is unsupported.
H2_FIDELITY_SCHEDULE = Evaluate every 50000 through 300000, promotion barriers at 150000 and 200000, recovery every 10000.
H2_LATE_BLOOMER_PROTECTION = Uniform first three rounds, one 50000 rank-three probe, two terminal slots and full-trace audit.
H2_IRREVERSIBLE_PRUNING_POLICY = Disabled, preserve dormant evidence and count budget exclusions.
H2_SAFETY_POLICY = Collision OR recorded overlap, clean goal without unsafe, risk-first priority, stop at 16/20 unsafe, screen >=9 clean and <=2 unsafe, one fresh development check >=56 clean and <=4 unsafe of 100 or abstain.
H2_CALIBRATION_EVIDENCE = INSUFFICIENT
H2_FIDELITY_CALIBRATION_EVIDENCE = INSUFFICIENT
H2_REQUIRED_NEW_TRAINING = Estimate 1.2M minimum exploratory, 2.4M recommended calibration, separate 1.2M shadow and 2.15M paired live pilot, none authorized.
H2_H1_COMPATIBILITY = CONDITIONAL_DESIGN_ONLY, recalibrate with fixed donor and matched controls.
H2_H3_INTERFACE = Replaceable pure next-action policy over revisioned candidate, curve and resource views, metered execution unchanged.
H2_ENGINEERING_FEASIBILITY = CONDITIONAL, bounded continuation exists, multi-candidate exact switching and aggregate ceilings unqualified.
H2_IMPLEMENTATION_READINESS = CONDITIONAL_GO
H2_SCIENTIFIC_STATUS = NOT_VERIFIED
NEXT_AUTHORIZATION_REQUIRED = Researcher review and explicit engineering-only implementation approval with zero simulator transitions and zero SAC updates. Smoke and science require later separate approval.
~~~

WAIT_AT_H2_ARCHITECTURE_DESIGN_REVIEW
