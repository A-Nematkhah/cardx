# RQ-2 300k Execution Protocol (ready; NOT AUTHORIZED)

Generated: 2026-12-09T10:29:55.431846+03:30

## Gate status

- Work Package A standalone exact continuation: **PASS / GO**
- This protocol must not run until **separate explicit RQ-2 authorization**
- SharedReplayBuffer H1 blockers remain unresolved and do not block this standalone path

## Frozen scientific choices (to lock at authorization)

| Item | Value |
| --- | --- |
| Reward ABI | `event_aware_v1` |
| Reward ID | `fixed_task_v0__progress_clip025_v0` |
| SAC | Ordinary frozen hyperparameters; no SharedReplay; no donor; no transfer; no LLM |
| Proposed seed | 13 (confirm unused at auth time) |
| Train interactions | 300,000 |
| Eval checkpoints | 50k, 100k, 150k, 200k, 250k, 300k |
| Dev episodes / checkpoint | 20 |
| Prefer | One persistent learner process; policy-only eval via `validate_checkpoint` |
| Early stop on poor mid curves | Forbidden |
| Assume convergence at 300k | Forbidden |

## Evaluation

Use `cardx.run.validate_checkpoint(root, checkpoint_dir, episodes=20, ...)` for each retained boundary.
Do **not** retarget `checkpoint_link.json` merely to evaluate older policies.
Enable factual safety events; report EpisodeCleanSuccess / EpisodeUnsafe.

## Development panel caution

`CASE_SIZES['val'] == 100`. A naive 120-episode single contiguous reservation wraps.
Before execution, freeze a non-wrapping panel plan (e.g. 20 episodes × 6 checkpoints reusing the same 20-case panel, or multi-seed panels) and record it in `RQ2_PROTOCOL_FREEZE.json` at auth time.

## Resource ceilings (proposed; not spendable)

train 300000 · development episodes 120 / interactions 24000 · reconstruction 2000 · wall 240 min · CPU · RSS warn 6 / hard 8 GiB · RAM avail ≥2 GiB · free disk ≥24 GiB · LLM 0

## PROMISING screen (exploratory only)

At 300k: ≥5/20 clean successes and ≤4/20 unsafe — not final qualification, not H1, not savings.
