# Scientific disposition

## Three-arm comparison on the current pilot

After the versioned reconciliation, both blocks have a scientific reading:

| Block | Selective action | Always action | Never action |
|---|---|---|---|
| gen1_slot_0 | Continue parent 100k to 300k | One bounded proposal, then child or parent fallback | Continue parent 100k to 300k |
| gen1_slot_1 | Continue parent 100k to 300k | One bounded weight-change proposal, then child or parent fallback | Continue parent 100k to 300k |

Neither block triggers selective refinement. On this pilot, `SELECTIVE_REFINE` is therefore identical to `NEVER_REFINE` unless a later authorized proposal path changes that sealed reading. `ALWAYS_REFINE` can still differ, because the common proposal protocol requests an edit even when the selective gate abstains.

That remaining contrast can measure always-edit versus never-edit. It cannot measure the H5 claim that selecting refinement versus continuation improves the net outcome over both comparators. The frozen advancement rule also requires at least one valid selective edit.

## Phase B information value

Phase B of the current protocol would spend on the order of 400,000 to 600,000 additional training interactions plus endpoint evaluations. With zero selective edits, that spend cannot support the primary H5 contrast. The original trigger, parent blocks, and two-block denominator stay fixed. Phase B is not justified by the evidence now in hand.

The current pilot remains historical evidence, including the operational hold, recovery waste, and the reconciled no-edit reading.

## Recommended next prospective experiment

A new experiment is justified only as a separately versioned protocol, not as a continuation of this pilot.

Proposed identity: `h5_selective_refinement_pilot_v0.2`.

Minimum design constraints, to be frozen before any parent is trained:

- A structurally eligible parent pool in which every admitted parent lacks `progress_delta@1`, `progress_clip@1`, and `goal_distance_penalty@1`.
- Independent parent, child, development, and endpoint seeds, reserved before execution.
- Predeclared parent selection rules that do not inspect later H5 outcomes.
- One authorization grant per scientific block, so operational H5 pairing does not depend on a post-recovery reconciliation.
- Unchanged H5-v0.1 thresholds unless a new version is explicitly frozen before outcomes.
- No reuse of the current Phase A parents as confirmatory blocks.

This proposal authorizes no training, evaluation, manual LLM call, or Phase B start.
