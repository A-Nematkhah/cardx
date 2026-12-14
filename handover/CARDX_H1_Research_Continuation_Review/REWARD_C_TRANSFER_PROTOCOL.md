# Reward C Transfer Protocol (Design Only)

**Status:** `PROPOSAL_NOT_AUTHORIZED`  
**Execution:** forbidden without explicit user authorization after offline adaptation review.  
**Donor retraining:** forbidden by this protocol (reuse existing Reward-A bank).

## Scientific question

Does factual shared experience from the frozen Reward-A donor bank transfer under a **structurally different** recipient reward (Reward C), relative to a matched independent control, without actor/critic weight transfer?

This is a **transfer / family-robustness** screen for H1, not H1 confirmation and not H2.

## Reward C identity (proposed)

| Field | Proposal |
| --- | --- |
| Catalog seed | `hist_llm_r60369b51` (`handover/phase_02b/REWARD_CATALOG.csv`) |
| Family contrast vs B | Quadratic clearance penalty below 0.3 m + stall term; B uses linear clearance hinge @0.25 on progress+clip family |
| Adaptation rule | Re-host under protected CARD-X event-aware contract; **exclude** archive geometric terminal bonuses/penalties that bypass Native/event terminals |
| Required before freeze | New reviewed reward_id, composer SHA256, units/bounds/finite-input tests, relabel parity on fixture transitions |
| If compatibility fails | Stop; record reason; do **not** substitute another candidate after seeing results |

This is an **adaptation with shared progress backbone**, not an untouched historical CARD++ winner and not a live LLM generation.

## Arms (matched three-arm block; preferred informative design)

| Arm | Data at start | Minibatch mixture |
| --- | --- | --- |
| O (control) | none | 100% own |
| P (prefix transfer) | chronological donor steps 1–100000 of A | 50% relabeled prior / 50% own (`shared_ratio=0.5`) |
| F (full-bank transfer) | all 300000 A steps | 50% / 50% |

- P vs F isolates joint bank-size / donor-maturity effects without retraining the donor.
- Equal-size random subsets are a **later** contrast, not part of this first C block.
- No actor/critic/optimizer transfer.
- No adaptive sharing schedule.

### Minimal two-arm fallback (if budget forces)

If only two arms can be authorized: **O vs F** (full bank). Information loss: cannot separate immature vs mature bank. Prefer delaying execution over dropping to an underpowered design when RAM/disk allow serial three-arm completion.

## Matched controls (must freeze before launch)

1. Identical network/learner seed tuple across arms; distinct from Block 1 (71001/71002) and Block 2 (72001/72002).
2. Unused training scenario stream; episode-index paired.
3. Independently randomized arm execution order recorded **before** launch.
4. Same SAC profile as H1 (“legacy” / resolved Phase-2 profile); identical effective hyperparameters.
5. Same device: CPU serial; one active learner at a time.
6. Donor digest binding: `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f` (verify before open).
7. Fresh output directories, runtime hashes, authorization seals (post-hardening admission).
8. Development looks during training: same 20-start schedule at 50k…300k boundaries **or** a newly reserved non-overlapping 20-start panel declared before launch (preferred: new panel to reduce H1 panel reuse). Final common 60-start panel after all arms finish is optional secondary; if used, no feedback into training.
9. Dual ceilings: scientific horizon 300000 + recovery waste allowance 2000 → physical train ceiling 302000 per arm.

## Safety and quality criteria (exploratory screens)

Primary historical H1 screen retained for continuity reporting:

- ≥9 clean and ≤3 unsafe / 20 at a boundary; consecutive confirmation required for “confirmed”.

Reward-C specific harm / stop rules (proposed):

- **Arm stop (severe harm):** ≥12 unsafe / 20 at two consecutive looks → stop that arm, charge as failure, keep missing contrasts flagged.
- **Transfer screen (example engineering-scale, not statistical certification):** at the nominated look (default 100k on a reserved panel or frozen 20-ep panel), require absolute floors and paired improvements only if a 60-ep post panel is authorized; otherwise report paired 20-ep discordances without claiming noninferiority.
- Observed episode unsafe rate >10% at the nominated transfer endpoint fails the transfer screen even if wall time is better.

Negative-transfer criteria (any one suffices to mark transfer failure for that arm):

1. Confirmed independent control reaches the H1 screen while shared arm never does by 300k.
2. Shared arm hits severe-harm stop while control does not.
3. At 300k, shared clean success is ≥5 episodes worse than control on the same panel **and** unsafe is not better.
4. Integrity failure (accounting, seal, donor mismatch) → scientific NO-GO for that attempt regardless of scores.

## Evaluation schedule and horizon

| Item | Value |
| --- | --- |
| Training horizon H | 300000 committed train_probe / arm |
| Eval boundaries | 50000, 100000, 150000, 200000, 250000, 300000 |
| Episodes / boundary | 20 (during training looks) |
| Complete planned horizon | yes, even after crossing screens (unless harm/integrity stop) |
| Interim success stop | **no** |
| Dropping bad arms | **no** |

## Resource envelope (proposal only)

See `PROPOSED_RESOURCE_BUDGET.json`. Summary for three arms:

- Committed train 900000; physical incl. waste ≤906000
- Development steps budget large enough for 6 boundaries × 20 episodes × 3 arms (+ optional final 60)
- Reconstruction ≤6000 total
- Active wall hard limit planning: ~9 h serial scientific + overhead
- LLM / paid / local LLM / held-out: **0**

## Accounting rules

1. Do **not** retrain or re-charge donor generation inside this experiment; report cold counterfactual separately using recovered RQ-2 costs.
2. Charge bank build, relabel, checkpoints, failed segments, and reconstruction explicitly.
3. Preserve dual-ceiling waste accounting from H1 Block 2.
4. Use post-qualification prospective resource path; do not reuse Block 2 authorization receipts.

## Explicit non-goals

- Not confirmatory multi-seed H1.
- Not actor transfer (Conditions C/D).
- Not H2 scheduler comparison.
- Not Master Plan v2.0 adoption.
- Not final held-out evaluation.
