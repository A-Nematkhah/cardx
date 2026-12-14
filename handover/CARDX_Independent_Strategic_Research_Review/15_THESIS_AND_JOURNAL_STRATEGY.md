# Thesis and publication strategy

## The question worth defending

Can an inexpensive chronological prefix of a source agent's experience reduce total time to find an acceptable navigation policy from a fixed LLM-generated reward panel, after paying for acquisition, evaluation and failed searches, without materially reducing success or exceeding a specified observed-risk limit?

**Candidate thesis title**  
Cost-Aware Experience Acquisition for LLM-Assisted Reward Design in Crowd Navigation

**Candidate article title**  
When Does Cross-Reward Replay Pay for Itself? A Controlled Study of Source Training Cost in Crowd Navigation

**Provisional contribution statement.** We formulate the choice of how much prior experience to acquire as a constrained search decision. We propose to compare chronological source budgets at matched recipient updates, measure failure-inclusive break-even demand and test whether a frozen choice transfers to new reward lineages. We distinguish early policy attainment from the ability of a reward to train a fresh learner.

**Falsifiable primary hypothesis.** At a declared workload of three required recipients, a 100k source prefix with 100k recipients reduces restricted wall loss by ≥20% against independent 300k training, with the absolute risk and clean gates and ≤5-point clean and qualification-yield losses in 08. Test first-feasible stopping separately. Three recipients are a specified use case, not an assumption that all searches need three. The first experiment can expose failure but cannot confirm the hypothesis. If a mature donor wins only when its collection cost is ignored, the central cold-start hypothesis fails.

The closest system is LaRes (L2). The closest replay comparator is RLPD (L3). A fixed symmetric sampler is already known. Source length must be a controllable input with a measured price. Test an acquisition rule against the best fixed choice frozen on calibration data. If that distinction fails, a reproducible comparative study is still possible. No novel algorithm claim remains.

## Skeptical editorial assessment

|Axis|Current judgment|Minimum upgrade|
|---|---|---|
|Originality|Weak for shared replay alone|Discriminate source-price choice against fixed prior and retain-source alternatives.|
|Technical depth|Strong measurement infrastructure, thin method|Ablate source maturity, volume and simple transfer.|
|Mathematical formulation|Proposed estimands only|Freeze a failure loss, declared workload, safety family and admissible information.|
|Rigor|One source and closely aligned recipients|Prospective arms across distinct sources and high-contrast programs.|
|Baselines|Own-only matched, incomplete competition|Pooled, prior-data, actor and no-search comparisons. Include LaRes and Orso for system claims.|
|Statistics|Few outer units|Power analysis, paired intervals, independent search replicates or narrower conclusions.|
|Safety|Small repeated panels|Fresh locked evaluation, multiplicity control and explicit abstention.|
|Efficiency|Warm signals, incomplete historical accounting|Same runtime, total-cost ledgers and independent cold comparison.|
|Reproducibility|Receipts and hashes useful, changed tree|Freeze runnable snapshot, provenance and release recipe, including failures.|
|Generalization|One H10 setup|Unseen programs, then density or reactive-agent stress if claiming navigation breadth.|
|Clarity|Five hypotheses compete|Lead with source acquisition. Put scheduling and repair outside the main paper.|

## Contribution-to-evidence map

Each price references 11 and overlaps the other rows. Do not sum them.

|Exact claim and standing|Experiment and comparator|Required statistical evidence|Present / missing|Alternative explanation and falsifier|Price|
|---|---|---|---|---|---|
|The archived offline rankings disagreed with short-run progress, supported conditionally|C2–5, same legacy archive and uniform top five|Finite-panel ranks and means, no population claim|Recomputed, no untouched cohort|Wrong target or short horizon. A positive new study would limit generality but cannot change archived ranks.|0 new RL|
|Full replay passed the historical screen earlier in three observed pairs, supported descriptively|X6–9, X13–15 versus own|Exact counts and censoring by pair|Three matched recurrences, one bank|Repeated small panels, source compatibility. Falsified descriptively by row/protocol mismatch.|0|
|A poor early donor is already useful, open|L2 P vs O and F, L3 early vs late|Paired early differences by family and source|No prefix recipients yet|Demo quality or high volume. P fails while F wins.|900k then mechanism contrasts|
|Cost recovery survives negative transfer, open|L3 with acquisition and retries vs scratch and pooled|Upper bound for cost contrast, lower bounds for noninferiority, failure mass|Only illustrative break-even|Source could solve task alone. Cheaper incumbent or no feasible workload defeats claim.|6M plus optional 2.4M|
|An adaptive menu beats fixed d, unsupported|Independent L4 frozen menu vs best fixed option|Paired outer loss and simultaneous quality bounds|Proposed only, requires calibration|Overfit price rule. Frequent fallback or fixed d ties.|L4 plus new blocks if underpowered|
|LLM-driven searches return qualifying policies more cheaply, unsupported|L4 shared generation vs Vanilla and Native, stronger schedulers if claimed|Replicated yield, abstention and cost intervals, L5 independent gates|Only mock loop and adapted archive|Manual common reward explains gain. Loss disappears under same budget or live costs.|≤10.2M initial study plus API and L5|
|Selected reward trains better from scratch, explicitly excluded for now|Retrain locked winner and Vanilla on fresh seeds without data transfer|Paired learner-level bounds|Missing|Bank dependence. Ranking reverses after reset.|600k per paired seed|
|Deployment is safe, outside scope|Would need validated sensing, swept geometry and deployment distribution|Application-specific assurance|No such evidence|Endpoint misses or reactive crowds invalidate extrapolation.|Unpriced, no deployment claim|

## Paper narrative and venue

Begin with why a cheap proxy mismatches training. Establish the exact reward and event contract. Show warm curves and the single-consumer reversal. Test a priced source prefix against stronger explanations. End with a demand curve, failures, abstentions and explicit limits. If short sources fail, a careful estimate of when conventional transfer becomes a net loss across tasks is more defensible than a controller built around an unverified benefit. An isolated failed run or a restatement of the cost identity would not suffice.

[Transactions on Machine Learning Research](https://www.jmlr.org/tmlr/) explicitly emphasizes technical correctness in ML research. It is a plausible target for a rigorous transferable empirical or methodological result. The current single-donor record is not ready. No acceptance forecast. A master's thesis can remain narrower if it states the conditional setting, runs genuine controls and documents a reproducible negative region.
