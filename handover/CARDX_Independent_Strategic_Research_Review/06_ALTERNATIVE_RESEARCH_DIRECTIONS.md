# Ten candidate research programs

Each is a hypothesis. Costs are incremental exploratory training floors unless explicitly inclusive. One 300k CPU learner is about 1.7–2.0 historical active hours plus reserves. Full prospective costs are in 11. Literature codes resolve in 03. The first three designs start from the problem alone.

## D7 · A policy factory without separate candidate training

**Clean sheet I.** A constrained LLM emits weights over a fixed event feature basis. Train one actor and critic conditioned on w, stratify updates over w, and evaluate the frozen actor on unseen weights. Optimize expected clean return subject to a separate risk screen for each chosen w. UVFA and PopArt (L23) are close. The candidate contribution is measuring the crossover between conditional reuse and individually learned policies with interference-aware abstention.

If common dynamics dominate, one 300k conditioned learner could replace three. Compare it with pooled unconditioned SAC and three independent 300k policies on three fixed weights including one excluded from training (1.5M). Reject if an unseen weight loses >5 points of clean success or fails safety without retraining. High engineering burden, serial CPU plausible for small networks. Potentially broad for linear reward families and publishable with unseen tasks. A narrow basis or interference can erase both value and realism.

## D8 · Successor-feature library

**Clean sheet II.** Train two anchor policies and estimate their discounted vector feature returns ψ. For new w select actions by max over anchor critics of ψ·w using actor-proposed actions. Never maximize over unsupported arbitrary continuous actions. SF/GPI (L23) already covers the central algebra. Test whether a small action-support restriction preserves safety under a priced retraining fallback. Unlike D7, there is no shared conditioned actor.

Compare two 300k anchors, one unseen-weight independent learner and same-anchor nearest-policy selection (900k plus fitted feature updates). Reject if errors force full retraining or the best fixed anchor ties. High complexity on CPU, memory manageable in sequence. New features and changing dynamics invalidate transfer. Publication upside requires a meaningful error analysis. Too few downstream tasks make amortization implausible.

## D4 · Reduce experiments by proving redundancy

**Clean sheet III.** Ask for typed executable programs. Use exact canonical arithmetic on a bounded grammar to partition expressions before spending RL steps. Merge only programs demonstrably identical under the executed numeric, clipping and terminal rules. Use EPIC/DARD/STARC (L18) as diagnostics, never equivalence proofs for this learner. Distinct from D7/D8 because the learner remains ordinary independent SAC.

Against AST-only deduplication, measure extra identical classes across 30 frozen admissible programs with no training. Require at least two extra provable merges and a positive time balance before one matched 300k pair (600k). If none, stop. Medium implementation load, laptop-friendly, transportable to other DSLs. A proof plus meaningful prevalence could matter. Floating-point semantics and rare exact duplicates limit the payoff.

## D1 · How much donor training is worth buying?

Use a chronological prefix of length d as the only prior data. Hypothesize that useful experience precedes a competent donor policy. Compare zero, 100k and 300k acquisition with identical recipient updates and fixed .5 reuse when active. Use 08's cost inequality at a declared workload to choose a precommitted menu option only after independent calibration. Closest are RLPD, LaRes, ExORL and CDS (L2, L3, L7, L8). The candidate contribution is a prospective break-even decision under failure, safety and a stopping workload, not relabeling.

First test 16, 900k fresh. Strongest threats are ordinary prior mixing, retaining A, equivalent exploration and actor initialization. Stop short-source development if the prefix cannot preserve useful quality or total savings vanish against the strongest cheap method. Modest adapter work and feasible serially. May generalize when task events are shared. Negative results still map a useful acquisition boundary only if supported across sources. Little value if the first policy always suffices.

## D2 · Protect late learners without forecasting the winner

With no reuse, allocate equal starts to all, promote by observed constrained quality, then randomly complete one would-be reject with known probability. Estimate missed feasible mass by inverse probability weighting. The audit slot estimates risk rather than predicting eventual quality. Compare equal-cost SH, uniform and Orso (L5, L19–22). Novelty would lie in an auditable decision to disable pruning on an independent family when the false-elimination bound is too high.

Replay four fully observed lineages × two seeds to 300k (2.4M if none compatible), then validate on new families. Reject savings claims if the audit/uncertainty requires completing everyone or misses safe winners beyond the frozen tolerance. Medium implementation and high calibration cost. CPU feasible in batches. Broad relevance to noisy learning curves. Standard randomized auditing is established. Thin samples may make this a methods evaluation only.

## D3 · Price one more seed against more episodes

Decompose a paired outcome variance as between-training variance divided by seeds plus within-policy variance divided by seeds × episodes under nesting. Buy the largest estimated variance reduction per second, with a minimum seed floor. Closest adaptive replication and constrained BO (L22). Test a finite discrete design with a separate safety gate and compare fixed equal allocation and a plug-in variance ratio rule.

Two lineages × three seeds × 300k (1.8M) with 100 fresh episodes per policy for exploratory variance estimation. Reject if intervals undercover on new blocks or evaluations are too cheap to change training decisions. Medium statistical work, low RAM, portable. Potential methods contribution if stopping bias is resolved. No assurance of substantial RL savings.

## D5 · Donor-free exchange among peers

Two candidate agents alternate 50k chunks. Only after a round closes may each sample the other's immutable transitions. Compare with isolated peers and a common pooled buffer. Measure whether contemporaneous diversity substitutes for a separately trained expert. LaRes and CDS (L2,L7) dominate the prior art. A synchronous barrier under serial execution enables clean lineage attribution but is mainly engineering.

Two rewards × three regimes × 300k = 1.8M. Reject if both peers stay weak, one is harmed or switching cost dominates. High restore/I/O burden, feasible with disk headroom. Generalizes to batches sharing dynamics. Modest novelty without a principled routing rule. Interacting candidates invalidate naive logged-curve replay.

## D6 · Transfer a representation and discard the bank

Pretrain an encoder predicting next relative geometry and event flags from training-only rows, freeze it and start fresh critics. Compare scratch, frozen random features and direct prior replay. Reward-independent pretraining and ExORL (L8) are adjacent. Test whether a compact frozen state captures reusable geometry at lower deployment training cost than retaining replay.

With an existing donor, four 150k recipients cost 600k plus encoder CPU and cold donor charge. Reject if replay or raw coordinates dominate at equal cost. Medium complexity on CPU, portable across weights if observations align. A useful result needs evidence that prediction accuracy changes learning. H10's small explicit state may leave little to compress.

## D9 · Spend fewer evaluations on clearly failing policies

Use fixed scenario strata with known target weights. Randomize within strata. At a frozen policy stop for futility when even all remaining clean results cannot reach the prespecified count or unsafe counts already exclude acceptance. Compare fixed-n evaluation and valid sequential intervals (L22). The proposed narrow contribution is paired, cost-aware navigation evaluation that preserves a fixed decision under early exit.

Reorder existing development records for deterministic bounds only, then prospectively test two locked policies × 100 new starts, ≤40k eval steps, no additional training with compatible policies. Any discrepancy with the fixed rule or negligible total-time gain falsifies practical value. Low complexity and portable. Useful tooling, weak thesis because it saves little RL training.

## D10 · Diagnose by intervening on one term

Choose a single suspected frame-dependent term before seeing outcomes. Compare the edited reward with an unchanged parent reset and parent continuation, matching total data, starting states and post-branch work. Estimate the edit contrast conditional on initial state, and test fresh initialization separately. JRAS, CARD and diagnostic refinement (J1, L9,L17) are the nearest threats. The question is whether a prospective intervention predicts reductions in wasted restarts.

One parent history 100k plus three 100k branches and an independent 300k edited replication = 700k exploratory, with further matched controls required. Stop if ordinary continuation ties or sign correction changes no policy outcome. Medium-high lineage burden. CPU feasible. Broad potential only with multiple authentic defects. An injected bug or correlations alone would make this a debugging study.
