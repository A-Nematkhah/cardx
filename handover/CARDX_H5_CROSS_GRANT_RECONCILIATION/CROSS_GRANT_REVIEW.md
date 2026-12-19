# H5 cross-grant evidence reconciliation

Boundary: `WAIT_AT_H5_SCIENTIFIC_DESIGN_REVIEW`.

This review spent no new training, evaluation, reconstruction, LLM, or API budget. Historical receipts, grants, checkpoints, journals, and the original slot 1 operational decision remain unchanged.

## Lineage verdict

`CONTINUITY_DEMONSTRATED`.

Slot 1 at 100k is a verified continuation of the exact slot 1 50k checkpoint. A different authorization grant is not, by itself, evidence of a different scientific lineage. Matching the candidate name alone was not used as continuity evidence.

| Layer | Identity |
|---|---|
| Scientific experiment | `h5-scientific-phase-a` |
| Logical candidate lineage | `gen1_slot_1` |
| Physical attempts | parent 50k train/eval, failed parent 100k train, unresolved recovery_01 train, recovery_02 100k train/eval |
| Authorization grants | parent `630af351…`, recovery_01 `b502649a…`, recovery_02 `08972a6e…` |

Verified facts:

- Parent RewardSpec `d5863d24…` and executable `6ce1f890…` match both looks.
- Learner configuration, SAC resolved profile, seeds 5100001 / 5100002 / 5200001, and init fingerprint are identical.
- Environment contract `crowdnav-h10-obs116-act2` and donor `9415567a…` are identical.
- Recovery_02 still holds a byte-identical copy of the parent 50k checkpoint `292846bb…`.
- Recovery_02 100k train receipt records `resume: true`, reconstruction 146, and checkpoint `b854bc32…`.
- Replay positions are 50,000 then 100,000; the first 50,000 replay rows are identical.
- Optimizer counters advance from 49,900 to 99,900 updates.
- Active transition shards 1–100 match the parent 50k prefix. Copied parent waste shards 50,001–64,382 are inactive. The active continuation chain starts at the 50k cursor head and ends at the 100k cursor head.
- Development cases, seeds, and initial-state hashes match across the two looks.
- 50k evaluation settled before recovery_02 training, which settled before the 100k evaluation.

Lineage receipt digest: `f437c27005d4c35faf7b2603abcff0431a778802ec24599c403a8de27edb1e2d`.

## H5 decisions

Original operational slot 1 decision, retained:

- Code: `HOLD_INCOMPARABLE_EVIDENCE`
- Digest: `4f0882d23e62e6be4ea28112ef6ede6bb5fa00fdcd505f03e340d8549cb3879f`
- Reason: look_0 `run_id` is the parent grant and look_1 `run_id` is the recovery_02 grant.

Versioned post-recovery reconciliation, separate and non-authorizing:

- Class: `POST_RECOVERY_RECONCILIATION`
- Schema: `h5_post_recovery_reconciliation_v1`
- Code: `NO_EDIT_EMPIRICALLY_ELIGIBLE`
- Digest: `f8c0b3861d832f4fabb002a6552fa92eea0aef65f456a399a0170d19cf4a0117`
- Looks: 50k 16 clean / 0 unsafe; 100k 20 clean / 0 unsafe
- Historical `run_id` values were not rewritten.
- Frozen H5-v0.1 thresholds were not changed.
- `src/cardx/h5/contracts.py` remains `9c3d5e80b793f1e3cf6afe73503d6d7716419d05e967179603c7a1e5a7b61af7`.

Slot 0 original operational decision remains `CONTINUE_OR_DEFER_IMPROVING`, digest `f65ea70152ebe8a02e61ea09c93bd764c4e51a9b17aca64ed01f8332a8dc8124`.

## What this reconciliation does not do

It does not convert the historical operational pair into a same-grant operational decision. It does not authorize manual refinement, Phase B, held-out evaluation, or a scientific H5 success claim.
