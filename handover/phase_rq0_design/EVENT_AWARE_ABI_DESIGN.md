# Event-Aware Reward ABI Design (Proposal)

Generated: 2026-12-09T00:20:49.745957+03:30
Status: **PROPOSAL ONLY — not implemented**.

## Version

`reward_abi = event_aware_v1`

## Signature

```text
compute_reward(pre_obs, action, next_obs, events) -> float | (float, components)

events:
  success, native_collision, geometric_overlap, timeout,
  terminated, truncated, minimum_clearance:float,
  unsafe_event: bool  # native_collision OR geometric_overlap
```

Events are transition reward inputs only — not policy observation channels.

## Online factual sources

| Field | Source |
| --- | --- |
| success | `info["success"]` |
| native_collision | `info["collided"]` |
| geometric_overlap | `clearance(sim) < 0` |
| timeout | `info["timeout"]` |
| minimum_clearance | `clearance(sim)` |
| truncated | current: `done and timeout and not (success or collided)` |
| terminated | `done and not truncated` |
| unsafe_event | `native_collision OR geometric_overlap` |

## Validation / precedence

1. Reject `terminated and truncated`.
2. Reject `truncated` unless `timeout`.
3. `success and unsafe`: valid; fixed-task uses unsafe precedence (−20).
4. Geo-only + timeout truncate tension must be frozen in RQ-1 without changing dynamics.
5. Unsafe need not terminate the episode.

## Offline / Shared Experience

Map archive columns → events; extend RelabelCache; Native stays non-relabelable; keep `numeric_flat_v1`.
