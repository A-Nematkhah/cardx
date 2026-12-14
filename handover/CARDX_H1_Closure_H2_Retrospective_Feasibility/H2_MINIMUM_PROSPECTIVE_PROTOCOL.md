# H2 Minimum Prospective Protocol (NOT AUTHORIZED / NOT EXECUTED)

Generated: 2026-12-13T09:09:52.862237+03:30

## Scientific question
Can progressive allocation preserve identification of promising safe reward candidates while avoiding unnecessary training?

## Design principles
- Same SAC continuation; `train_until` boundaries only.
- Fixed candidate pool; no LLM mutation during comparison.
- Start with **isolated replay**; shared-replay progressive search is a later, separate experiment.
- **No irreversible pruning** in v0; compare uniform full-horizon vs round-robin pause/resume vs optional SH as a risky comparator.
- Distinguish objectives: (1) best-at-H, (2) first confirming policy, (3) satisfactory-within-budget B.

## Smallest informative experiment
- Candidates: 3–4 fixed numeric rewards spanning weak/unsafe/delayed/strong behaviors.
- Seeds: 1 matched training seed for engineering pilot; 2 only if budget explicitly approved.
- Horizon H = 300k; checkpoints 50k grid (or onset-informed grid after calibration proposal freeze).
- Arms/schedulers: Uniform full-horizon vs conservative progressive without irreversible prune.
- Primary endpoints: feasible-set recall, false elimination count, total train interactions, constrained selection regret (prespecified), abstention rate.
- Secondary: wall time, eval interactions, rank correlation of early vs final scores.

## Explicit non-goals for the first prospective pilot
- Not H1 re-run; not Reward D hunt; not H3 risk-aware controller; not shared-replay scheduling.
- Not final-panel access.

## Success / failure interpretation
- Engineering GO: pause/resume correctness + fair ledger.
- Research GO: prospective benefit vs uniform with acceptable false-elimination under frozen tolerances.
- Else: retain no-pruning fallback; do not claim H2 savings.
