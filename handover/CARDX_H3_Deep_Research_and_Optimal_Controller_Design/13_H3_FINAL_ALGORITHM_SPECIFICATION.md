# Normative H3 rule D · proposal 1

This specification targets Task A with K=3, one fresh matched bundle across independent learners, frozen Mode A, H=300k. One external donor never competes. Use only after separate offline qualification, protocol freeze and execution approval. No current authority. B and C are separate experiments under 08.

## Decision primitives

1. Draw an outcome-independent permutation once. Dispatch sets by ascending ordinal. Use actual measured seconds as the price reference, resource vectors for admission. See 16 and 22. Check each option including the full cost of remaining obligatory work before scoring it. Let Bfree = authorized − attempted − outstanding − verification − closeout, using disjoint charged and outstanding amounts. An option fits only when its new maxima plus **one feasible completion** fit componentwise, respecting remaining episode, block and slot limits. For uncertain choice among finalists reserve the componentwise maximum across still selectable completion paths. Update after every receipt. A base reservation includes all obligatory base looks. An optional pair replaces, rather than adds to, the corresponding single continuation path.
2. At a complete same-age cut use latest policy counts (z,u,o), n=z+u+o in {20,40}. Eligible iff 20z≥9n and 10u≤n. Sort by ascending
   (1[10u>n], max(0,u/n−.10), −z/n, u/n, ordinal).
   Compare exact fractions, never rounded percentages. W(D) is the first eligible ID or ⊥. Use only competing arms at this cut. With n=20 this agrees with H2 eligibility and precedence. Rank eligibility and safety certification are distinct.
3. For each uncapped arm enumerate all legal moves of one observation between two distinct categories Y,U,O with positive source count. Compute p_i = number of moves changing W, including transitions to/from ⊥. This is sensitivity to replacement, not a probability or a prediction of the next 20 observations. For H, W uses just the finalist. A move creates no data. Never use an imputed outcome in a screen.
4. An extra batch is eligible only at the 100k or H decision, n=20, p_i>0, complete fresh block reserved, and price e_i≤.05 T, where T is the versioned price of a 50k continuation incl. normal overhead. At H use the same reference even though TRAIN is closed. Prioritize greater p_i, then smaller quoted e_i, then ordinal. Recompute W and all p after every batch, including for capped arms when testing residual ambiguity. A quote absent at freeze selects F0 before launch. A stale or invalid quote during execution disables optional acquisitions and is logged. The 5% overhead cap is a preference, test 0, 1%, 5%, 10% and uncapped in calibration. It expresses no utility exchange for safety.
5. Residual ambiguity at 100k means W=⊥, or some legal single replacement on any arm still changes W, or at least two eligible arms are within .05 absolute clean rate of the eligible leader. Thus saturation and an unstable safety tier can motivate another common age even at n=40. A 150k pair is the first two eligible in priority order, filling empty positions by priority among remaining arms. Its membership is fixed before either trains.

## Complete driver

~~~text
preflight state, seal, one worker, disjoint panels, all budgets and reserve V
if V or the protected minimum with a completion is unavailable: ABSTAIN before training
for t in (50k,100k):
    for i in ordinal(all): advance_and_measure(i,t)
    at 50k snapshot rank, pause last when switching, mark its 100k continuation due
buy_pivotal_batches(all at 100k)      # at most three calls, one per policy
if residual ambiguity AND pair path fits AND pair is enabled:
    fix pair, log third exclusion
    for i in ordinal(pair): advance_and_measure(i,150k)
    finalists_view = pair at 150k   # no extra at this cut
else:
    finalists_view = all at 100k    # log why pair omitted
i = W(finalists_view)
if i is empty: ABSTAIN(NO_ELIGIBLE_AT_CUT)
if complete route for i unavailable: ABSTAIN(INCOMPLETE_RESOURCE)
consume irreversible full-training slot for i and its seed
exclude every other arm, preserve checkpoint references
for each remaining 50k boundary to H: advance_and_measure(i,boundary)
buy_pivotal_batches(i at H)         # at most one call
if W(i at H) is empty: ABSTAIN(TERMINAL_SCREEN)
if V no longer intact or receipt incomplete: ABSTAIN(INCOMPLETE_VERIFICATION)
LOCK(i, exact H identity)
verifier runs one independent fixed 100, never returns rows to the policy
pass => verified policy with scope, else terminal unqualified
~~~

advance_and_measure first checks the route. Pause any other owner, initialize at first grant or resume only when needed. Issue separately admitted TRAIN to the absolute target and EVALUATE for the base 20. A fresh batch with ≥16 unsafe triggers global HARM_REVIEW immediately after that batch, including extra development batches. Never average away a stopped batch. No confirmation by favorable early success. Base checks at intermediate 200k/250k monitor harm and preserve baselines, without reranking against untrained rivals. For tied n=20 eligible A and B, a move affecting only the order of two losing arms has p=0 unless W changes.

buy_pivotal_batches repeatedly chooses the first affordable eligible batch by rule 4. No valid option means exit that loop. A denied discretionary quote can be skipped before dispatch. A dispatched failure is charged and closes incomplete. A missing mandatory action, unknown outstanding work, identity mismatch, failed seal, altered panel, active duplicate or invalid receipt stops all work. No voluntary restart in the pilot. Recover an already published exact receipt idempotently after reconciliation only. No replacement winner, donor or seed.

## Bounds and interpretation

Base path 3×100k+200k=500k. Pair path 3×100k+2×50k+150k=550k. Ten or eleven base looks, up to four extras, at most 300 screening episodes and 100 verification episodes. Each training action strictly increases a finite age. Each extra consumes an unrecoverable batch. Controls occur only as prerequisites of one named work grant, at most one pause and resume per transition, plus shutdown. No action refills any counter. Exclusion is administrative, never proof about H. The 100k protection improves opportunity relative to a 50k cut and gives no protection against all late learning.

## Optional replication decision, distinct research protocol

Operational ADD_SEED is always unavailable. For a later reward-level research stage, require a separately authorized balanced cohort, no one-finalist restriction silently relaxed, two prespecified contenders at the same age, a fresh matched pair of seeds across contenders (one independent new bundle per replicate, matched across arms), calibrated variance ranges and an approved replication cap m_max. Use a fixed initial m₀≥3 as a diagnostic minimum only. Define D as paired clean difference and separately unsafe difference, at a frozen horizon. If a feasibility boundary is unresolved test that coordinate first, otherwise use clean difference within δ of a decision boundary. For coordinate x compute estimated variance decreases

    G_seed=(τ²+w/n)/(m(m+1))
    G_eval=w b/(m n(n+b))

where b is the added scene count per existing learner. Compare lower G_seed divided by upper paired trajectory price against upper G_eval divided by lower balanced evaluation price using independent calibration ranges. Require lower τ²>upper w/n, the decision unresolved under the preregistered interval, and funding for the whole next matched cohort and its looks. If all true and m<m_max, issue ADD_SEED for both as one funded plan, then the prescribed jobs. Else evaluate if informative and funded, otherwise report unresolved. No reward inference from a partially completed pair. Freeze optional-look corrections and an independent equal-replication confirmation. If the calibration ranges are unavailable leave this gate closed.
