# Donor-Inclusive Economics (Reward C)

Generated: 2026-12-13T03:43:22.681511+03:30

## Incremental recipient (warm-start; donor sunk)
- Control confirmed step: 300000
- Treatment confirmed step: 100000
- Control wall to confirm (s): 5573.525612
- Treatment wall to confirm (s): 1852.6562806000002
- Incremental step savings to confirmation: 0.6667
- Incremental wall savings to confirmation: 0.6676

## Cold-start / amortized (historical donor counterfactual)
- Historical donor train/dev/wall: 300000 / 15883 / 5775.746s
- Cold-start train (donor+treatment confirm vs control confirm): 400000 vs 300000
- Cold-start wall: 7628.403 vs 5573.526
- Break-even recipients (train): 1.500
- Break-even recipients (wall): 1.552
- Historical donor wall is **not** directly comparable to post-hardening walls as an algorithmic effect.

## Claim status
- INCREMENTAL_RECIPIENT_SAVINGS: see verdict JSON (this screen alone).
- DONOR_INCLUSIVE_SAVINGS: NOT_VERIFIED from this experiment alone.

## Preserved limitation
- ~98.7% donor label equality; weak cross-reward stress test.
