# RQ-1 Known Limitations

Generated: 2026-12-09T10:10:30.373317+03:30  
Amended: 2026-12-09T10:19:00+03:30 (independent review corrections; prior evidence preserved)

1. **Pre-RQ0 canonical scientific state** remains unverified (historical).
2. **Scientific reward superiority / H1 / compute savings** are not claimed and not verified.
3. **RQ-2 300k scout** is draft-proposed only; Work Packages A and B are **NOT AUTHORIZED**.
4. Fixed-task magnitudes (−20 / +10) and progress clip (±0.25) are **reference engineering** coefficients, not calibrated scientific thresholds.
5. `sampler_overhead_s` and `reconstruction_interactions` recorded as `UNAVAILABLE` when not separately timed (never silent zero).
6. Historical incomplete 3C.1 shared checkpoints are **not** repaired.
7. Success ∧ geometric overlap is treated as a valid event combination; reachability is not assumed impossible.
8. SharedReplayBuffer timeout mask corrected to use `truncated` (TimeLimit.truncated); collision+timeout remains effective done.
9. Development evaluation budget for RQ-1 was 0 — EpisodeCleanSuccess covered by unit/aggregation tests + observe_events path, not a 20-episode panel.
10. **Online 256-row archive contents:** 16 unsafe, 8 native collisions, **0 success**, **0 timeout**. Success/+10 and timeout paths were not exercised by that online sample (fixture/truth-table coverage only).
11. **Cross-process “GO” retracted as exact continuation:** prior test showed advancement 128→160 after restore, **not** equality with uninterrupted training.
12. **Child-process reconstruction / gradient costs** were not fully transferred into the parent ledger.
13. **Shared checkpoint completeness** does not yet bind/validate all required artifact hashes and identities.
14. **Native/legacy regression evidence is limited** (short Native train + numeric compile/finite check).
15. Shared deficiencies in items 11–13 are **mandatory H1 blockers** (see `SHARED_ENGINEERING_H1_BLOCKERS.md`) and must **not** be claimed resolved; they do **not** by themselves block standalone RQ-2 after Work Package A + separate B auth.
