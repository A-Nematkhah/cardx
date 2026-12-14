# H2 research contract • design review • 2026-12-13

**Question.** On a fixed pool of four reward identities, can serial allocation of actual SAC training retain the best feasible 300k reward while reducing physical work and active time against exhaustive evaluation? Use the same learner per reward and seed throughout. A single search estimates performance conditional on its seed. A claim about expected performance over seeds requires a different scale of evidence.

## Authority and provenance

Examined AGENTS.md, research/agent_context/{START_HERE,UPSTREAM_REFERENCE_GUIDE}.md, research/master_plan/{PROJECT_STATE.json,NEXT_ACTION.md,MASTER_IMPLEMENTATION_PLAN.md} (v1.2 §§9–10), protocol and authorization records. Snapshot on refactor/cardx-post-h1-engineering-hardening at 248154d3f0012b5a62a45b4388773f12a803a8af with local edits. Line references refer to working files. The live boundary remains WAIT_AT_H2_RETROSPECTIVE_FEASIBILITY_REVIEW. This package proposes a design review boundary only. No scientific budget follows from it. Neither historical overruns nor unspent allocations confer authority.

Context checks include D:/Thesis/Chapter_01_v1.0.pdf (ch. 1), Literature_Review_v1.0.md (B11), handover/phase_03a deep audits, native qualification and independent audit, RQ evidence, H1 execution packages and Reward C review, engineering audit and final qualification, H1 closure/H2 feasibility and independent strategic review. Treat historical engineering approvals as scoped. The strategic review supplies objections to test. Retain the researcher's H1 through H5 sequence. Gate-1 in ../card-v1.0/research/gate1_v3/baseline_audit.md and ../card-v1.0/research/gate1_v3/gate1_v4/reports/v4_3/REPORT.md warns against using a cheap surrogate without a predictive check. An actual policy at 50k can still be such a surrogate.

## Contract

* H1 changes experience available within a learner. H2 changes which fixed learner receives its next block. H3 may later choose among training, evidence collection, seeds and stopping under uncertainty. Freeze generation, family tags, hashes, replay, training streams, development panels, resource limits, candidate order, decision policy and analysis in advance.
* Primary estimand and operational safety are in 08 and 11. Use independent replay first. No winner-only calibration, reward edits, new donor, alternate learner proxy, production scheduler, adaptive evaluation or final test access.
* Windows CPU, 16 GB, one training process with one live SAC learner. All deferred state on disk. A no-op switch is cheaper than an extra evaluation only if measured. Count all work including crashes. Measure incremental and program-wide costs separately.
* Minimum evidence for any saving is valid terminal selection plus a paired physical and wall comparison with uncertainty. A shorter failed search is a failure. A reference checkpoint at H is compulsory for Task A. Failure to identify the best can be established on fully observed calibration searches even where there is no deployable policy.
* The calibration stage must remain informative if the answer is negative. Archive LEARNING_CURVES.csv, FIDELITY_CALIBRATION.md, SCHEDULER_COMPARISON.csv and FALSE_ELIMINATION_REGISTER.csv under a future separately approved run. H2 may end with uniform continuation and no demonstrated adaptive advantage.

Read 02–07 for sources, 08–14 for decisions, 15 and the auxiliary CSVs for evidence, 16–22 for contracts and tests, 23 for decisions and 24 for the conditional handoff. All budgets and thresholds below are design proposals.
