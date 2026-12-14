# Nearest competitors and scope of originality

Refer to linked papers and pin rows in [06](06_UPSTREAM_MECHANISM_EXTRACTION_MATRIX.csv) and [03](03_ORSO_AND_LARES_DEEP_AUDIT.md). Legend A adaptive, F fixed/exogenous, M structurally different measurement, — no corresponding decision identified in the inspected mechanism. The table concerns the allocation loop. A reported test set in an experiment does not imply a verification action.

|Method|Training or fidelity|Extra frozen evaluation|Independent training seed|Reuse|Safety evidence|Protected verification|End|
|---|---|---|---|---|---|---|---|
|ORSO budget driver|A|M task series|—|per learner state|—|—|budget or later-generation regret exit|
|LaRes|A collector, population updates|M interaction|—|shared + transfer|—|—|budget/evolution|
|SH / Hyperband|A|F metric|—|prefix possible|—|—|bracket|
|IISE / MF-GRAD|M fidelity query|A repeated observations|—|—|—|—|confidence|
|Rising BAI|A rested pulls|M pull feedback|—|age|—|—|horizon|
|Feasible Arm ID|—|A vector pulls|—|—|A facets|—|budget|
|Safe BAI|M dose|A|—|—|A exploration|—|confidence|
|OCBA / CapsAndRuns|M run length|A replications|M simulation/instances|—|—|—|budget/accuracy|
|Freeze-thaw|A|M curve points|—|resumption|—|—|cost horizon|
|H2 Shared PPT|A fixed cuts|F 20|F|frozen|F empirical|design only|H|
|H3 proposed pilot|A matched continuation|A pivotal screen|F one|fixed H1|A screen + fixed gate|F 100 once|H/abstain|
|H3 optional research|same|same|A separate replication stage|same|same|same|finite cap|

Closest application comparator is LaRes for sharing and selection, ORSO for selecting the next learner. Closest mathematical challenges are joint arm/fidelity queries, vector feasibility, capped replication and risk-priced BAI. Adjacent work invalidates sweeping claims about discovering allocation, resumption, separate noise components, cost-aware risk or shared replay.

Specific candidate contribution: decide whether the provisional single-finalist choice is sensitive to one categorical result on the current checkpoint. Buy a bounded batch only on such decisions and only if a feasible completion path survives. If ambiguity persists, move a matched pair to a new age rather than claiming that more scenes identify H. There is no separate learned score in this claim. Files 13 and 21 define the intervention and matched contrasts. This is presently an application-specific hypothesis and an engineering combination. A reproducible gain against the best fixed-look, equal-information and fixed-cost schedules is necessary. A priority claim would also require a renewed full-text search across configuration racing, nested simulation and reward selection before publication.

Search scope covered the 54-entry repository index (35 mapped rows, 34 distinct checkouts because B-Pref and PEBBLE share one), thesis bank, author proceedings and preprints, including searches for reward selection, adaptive training vs evaluation, allocation of repetitions and costs. The 19 rows with no checkout and additional paper-only items in 06 have no verified local implementation for these methods. No exhaustive negative literature claim. Full supplement/config parity remains open where no executable pin or complete settings exist.

Two additional close comparators narrow this statement. [AdaStop](https://arxiv.org/html/2306.10882v3) adapts independent run counts and stops comparisons. [Costly reward observations](https://proceedings.mlr.press/v216/tucker23a.html) already make measurement a paid decision. Neither is evidence for prioritizing remeasurement over advancing a specific immutable SAC learner at a binding one-finalist cut. No priority claim is made for selective observation, statistical stopping or adaptive replication separately.
