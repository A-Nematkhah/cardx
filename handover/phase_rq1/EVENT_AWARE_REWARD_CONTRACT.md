# Event-Aware Reward Contract (`event_aware_v1`)

Generated: 2026-12-09T10:10:30.373317+03:30

## Identity

- `reward_abi`: `event_aware_v1`
- `reward_id`: `fixed_task_v0__progress_clip025_v0`
- Configurable and reversible; independent of Native / `numeric_flat_v1`
- **Not** policy-invariant PBRS; **not** a safety guarantee

## Canonical events (before reward)

`success`, `native_collision`, `geometric_overlap`, `timeout`, `terminated`, `truncated`, `minimum_clearance`, `unsafe_event`

`unsafe_event = native_collision OR geometric_overlap`

Termination semantics unchanged:
`truncated = done ∧ timeout ∧ ¬(success ∨ collided)`; `terminated = done ∧ ¬truncated`

## Fixed task

| Condition | Reward |
| --- | ---: |
| unsafe | -20 |
| else success | +10 |
| else | 0 |

Unsafe precedes success (including success ∧ geometric overlap).

## Progress shaping

`F_progress = 2 * clip(d_pre - d_next, -0.25, 0.25)`

Zero on unsafe or success. Retained on safe timeout.

## Evaluation distinction

- **StepSafeSuccess**: `success ∧ ¬unsafe` at a transition (reward path)
- **EpisodeCleanSuccess**: episode-level aggregation; independent of shaping

## Offline / Shared Experience

Archive columns map to events; `ExperienceBank` carries event fields; `RelabelCache` supports `event_aware_v1`.

Shared TD mask uses `truncated` as `TimeLimit.truncated` (RQ-1 correction vs raw `timeout`).
