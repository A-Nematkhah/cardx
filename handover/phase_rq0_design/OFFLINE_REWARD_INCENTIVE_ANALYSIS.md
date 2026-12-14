# Offline Reward Incentive Analysis (RQ-0)

Generated: 2026-12-09T00:20:49.745957+03:30
No new simulator interactions. See `tables/OFFLINE_PROPOSED_REWARD_CASES.csv`.

## ONE recommended first reference

`fixed_task_v0__progress_clip025_v0`

- Fixed task: −20 unsafe / +10 clean success / 0 else.
- `F_progress = 2 * clip(d_t - d_next, -0.25, 0.25)` with `d=||obs[0:2]-obs[4:6]||`.
- Zero shaping on unsafe or success.
- Timeout/normal: shaping applies.

**Not PBRS.** Classical `γΦ(s′)-Φ(s)` invariance needs matching γ, terminal potentials, and truncation bootstrap consistency; clipping breaks invariance. Do not ship PBRS in the first scout.

## Synthetic totals (fixtures)

progress+0.1→0.2; success→10; collision→-20; geo→-20; success+unsafe→-20; safe timeout with +0.1 progress→0.2; move away 0.2→-0.4; large progress clipped→0.5.

## Relabelability

Phase 3C.1 archives can be relabeled from SCHEMA event fields. Native remains non-relabelable. Offline returns ≠ learnability proof.
