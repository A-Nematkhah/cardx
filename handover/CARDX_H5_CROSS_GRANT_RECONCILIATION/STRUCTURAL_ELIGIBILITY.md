# Parent structural and empirical H5 eligibility

Frozen H5-v0.1 selective addition requires all of the following, in order: comparable looks, no severe unsafe hold, not already empirically eligible, not improving, parent missing every goal component, and the narrow trigger on both looks.

Goal components: `progress_delta@1`, `progress_clip@1`, `goal_distance_penalty@1`.

## gen1_slot_0

Frozen parent: `clearance_normalized@1` margin 0.3 m weight 1.0, plus `stall@1` speed 0.05 m/s and goal distance 1.0 m weight 0.05.

| Check | Result |
|---|---|
| Structural trigger eligibility | Yes. None of the three goal components is present. |
| Empirical narrow trigger | Yes on both looks. 50k: 0 clean / 0 unsafe / 20 safe timeouts, all negative. 100k: 1 clean / 1 unsafe / 18 safe timeouts, 11 negative. |
| Actual H5 decision | `CONTINUE_OR_DEFER_IMPROVING` |
| Selective edit exercised | No |

The narrow missing-goal pattern is present, but the ordered rule records improvement first. Median progress moved from -4.9298 to -0.2305, a gain larger than 0.1. Successful continuation without an edit is not evidence that selective editing improves performance.

## gen1_slot_1

Frozen parent: `progress_clip@1` clip 0.25 m weight 2.0.

| Check | Result |
|---|---|
| Structural trigger eligibility | No. `progress_clip@1` is already present. |
| Empirical narrow trigger | No. 50k has 16 clean successes; 100k has 20. |
| Original operational H5 decision | `HOLD_INCOMPARABLE_EVIDENCE` |
| Post-recovery reconciled decision | `NO_EDIT_EMPIRICALLY_ELIGIBLE` |
| Selective edit exercised | No |

Slot 1 was designed as the goal-present control. It cannot fire the authorized goal-component addition.

## Mechanism exercise

The positive selective refinement mechanism was not exercised on either block. Abstention is the observed outcome. It is not a demonstration that selective editing improves performance.
