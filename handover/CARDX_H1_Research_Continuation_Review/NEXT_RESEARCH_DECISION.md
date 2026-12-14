# Next Research Decision

**Status:** UNAPPROVED recommendation package  
**Stop boundary:** `WAIT_AT_H1_TRANSFER_DESIGN_REVIEW_BOUNDARY`

## Decision summary

1. Treat H1 two-block evidence as **exploratory / promising**, not scientifically verified.
2. Treat donor-inclusive computational savings as **NOT_VERIFIED**; warm incremental Block-2 savings are real measurements, cold-start single-recipient economics are adverse, amortized break-even ≈ **2.0–2.04** identical recipients at the confirmation endpoint.
3. Engineering foundation for *new* serial CPU experiments is **CONDITIONAL_GO** after final qualification (`248154d`); historical compliance remains NONCOMPLIANT/PARTIAL.
4. Highest-value next *designed* experiment: **Reward C transfer protocol** reusing the existing Reward-A donor (no donor retrain). Compare favorably to another B seed for information per interaction.
5. H2 remains design/dependency mapping only; do not implement or execute.
6. Preserve strategic flexibility: independent strategic review may revise H1–H5 / thesis contribution; do not freeze Master Plan v1.2 as final architecture and do not build speculative modules.

## Authorized now

- Review of this handover ZIP.
- Offline discussion / amendment of Reward C adaptation details.
- No simulator training, no LLM calls, no held-out access.

## Not authorized

- Reward C execution
- Block 3 / additional H1 scientific blocks
- H2 implementation or execution
- Donor retraining
- Actor/critic transfer
- Remote push / CARD++ edits / paid services

## Suggested user choices at this boundary

| Option | Effect |
| --- | --- |
| Accept Reward C offline adaptation review next | Unlocks a separate authorization proposal for fixtures + identity freeze (still zero scientific spend until then) |
| Prefer third Reward B seed instead | Use alternate budget in `PROPOSED_RESOURCE_BUDGET.json` |
| Wait for strategic review closure | Keep preparing analyses; avoid irreversible architecture commits |
| Reject transfer thesis for now | Keep H1 exploratory archive; consider non-sharing thesis cuts |

## Live state note

At packaging time, canonical `PROJECT_STATE.json` / `NEXT_ACTION.md` still recorded `WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY`. This package advances the **research review** stop to `WAIT_AT_H1_TRANSFER_DESIGN_REVIEW_BOUNDARY`. Update live ledgers only when the user accepts this boundary.

WAIT_AT_H1_TRANSFER_DESIGN_REVIEW_BOUNDARY
