# Proposed H5 selective-refinement pilot v0.2

Status: `PROPOSED_NOT_AUTHORIZED`.

This is a separate prospective protocol. It does not amend `h5_selective_refinement_v0.1`, the Phase A freeze, or the current parent blocks.

## Why a new protocol

The current two-block pilot did not exercise a selective edit. Slot 0 was structurally eligible and met the narrow trigger on both looks, but the ordered improving rule deferred the edit. Slot 1 already contains `progress_clip@1`, so the authorized goal-component addition cannot fire. A Phase B continuation of those same parents would mostly compare always-edit with never-edit.

## Freeze before execution

1. Parent pool: only RewardSpecs that omit all three goal components.
2. Selection rule: predeclared structural filter, then a predeclared seed schedule. No selection after development looks.
3. Seeds: new parent, child, development, and endpoint reservations, disjoint from Phase A seeds 4100001/4100002/4200001/7100001/7100101 and 5100001/5100002/5200001/7200001/7200101.
4. Looks: 50k and 100k development looks under one grant per block.
5. Decision rule: keep H5-v0.1 unless a new decision version is frozen before any look is observed.
6. Arms: NEVER_REFINE, ALWAYS_REFINE, SELECTIVE_REFINE, with the selective receipt sealed before any proposal is revealed.
7. Denominator: declare the block count before launch. Do not drop a block after seeing its looks.
8. Accounting: charge failed attempts, recovery, evaluation, reconstruction, donor share, and proposal cost separately.

## Non-goals

- No retrospective replacement of gen1_slot_0 or gen1_slot_1.
- No threshold tuning against the observed Phase A looks.
- No held-out access, TAP, WRA, or H3.
- No execution authority from this proposal.
