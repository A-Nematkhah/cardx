# Architecture comparison

The clean-sheet options in 06 came first conceptually. A single conditional actor, a feature occupancy library and exact program compression change three different resources. The last may have no inputs to remove, the second is fragile under action extrapolation. Compare the first to two serial alternatives.

## A · Conservative, fixed prior

    fixed batch → executable checks → existing donor + separate SAC learners
          → fixed checkpoint screens → one lock or abstain → independent check

    for r in precommitted order
        reject incompatible schemas and record why
        start new learner, mix fixed prior at .5, train in 50k increments
        record event counts and stop learner on two screens or at H
    select by frozen feasibility and clean score, then verify once

Objective is warm restricted time for a fixed archive. No future quality forecast. State comprises donor digest, per-arm replay, optimizers/RNG, paired starts, event rows and budget. Only prior training rows and development results are visible. Charge build/cache and maintain a separate cold ledger. Reuse existing driver, evaluator and resume machinery. Add a generic proposal binding and fixed selection contract. Contrast ordinary pooled replay, independent SAC and actor-only transfer. Ablate continued mixing after 50k. A three-arm recipient pilot costs 900k plus cold source. Low-to-medium complexity. Useful engineering baseline with limited independent novelty and no source choice.

## B · Recommended redesign, source acquisition as a decision

    locked candidate generator → typed immutable panel → declared workload
    calibration on other families → choose d or scratch → pay for d
    chronological archive → fresh recipient SAC → development lock
    total cost + independent quality decision → return or abstain

    freeze generator, ordering, task, m, B, d menu, recipient cap and decision rule
    choose d using only disjoint calibration differences, default to 0 if unsupported
    train source through d, keep eligible source in the race if allowed to all
    for each required candidate until stopping rule or budget
        train fresh SAC using only permitted source prefix and own transitions
        charge attempts and record paired development results
    freeze a single output using development only, verify independently once
    report loss including failed and abstaining searches

Optimize 08's constrained restricted cost. Source construction, learner and evaluator have separate authority. Persist prefix identity, chronological cut, sampler provenance, actual attempted work and censoring in addition to A's state. No sampling beyond the cut, including cached rewards, normalization or donor parameters. Acquisition is a batch-level decision. First test fixed options, before building any selector. Uncertain calibration may justify only a fixed-size comparison. Disjoint families and a real generated panel are required for an automatic design claim.

Ablate source length, equal-size late/uniform subsets and source-only stopping. Compare matched fixed shared replay, pooled data, scratch and serial LaRes-style population. Separate price of acquisition from the contribution of the selection rule by testing the strongest fixed d. Engineering delta is prefix validation and all-in reporting. Medium complexity, O(d+mh) fresh steps and one active SAC, stored banks O(d). Main risk is that selecting d costs more than it saves. Pilot and qualification in 10–11.

## C · Clean sheet, a single goal-conditioned learner

    typed LLM proposals → fixed feature map φ and weights W
    shared replay of φ → actor π(a|s,w), critic Q(s,a,w)
    locked actor × untrained weights → paired evaluation → select w or abstain

    partition weight families before training
    draw training weights uniformly, collect events and φ
    relabel minibatches at supported training weights and update shared SAC
    freeze network, score new w without gradients on development scenarios
    choose one pair, independently verify, bill any adaptation

Maximize feasible return under a total training cap with held-back weight families. Never add verification rows to replay. Persist feature schema, weights, shared optimizer, normalization and support maps. All weight relabels, extra gradients, failed work and LLM calls count. Compare independent actors, pooled unconditioned policy, nearest anchor and SF/GPI where feasible. Remove conditioning and cross-weight relabeling separately. Reuse only event measurement, accounting and independent evaluation. New actor, critic and replay interfaces required. Initial 1.5M pilot in D7, high complexity. A policy conditioned on reward weights does not establish that the same reward would train a new policy. Restricts the generator's expressive power.

**Choice.** B exposes a measurable source-cost boundary with a small change to existing machinery. A is its strongest trivial warm-start control. C warrants a capped trial only if many structurally compatible rewards are genuinely required. Combining all three would obscure attribution.
