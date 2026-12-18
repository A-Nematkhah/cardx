# H5 prospective pilot · Phase A

The two-block paired design, three arms, H5 v0.1 thresholds, proposal constraints, advancement criteria and statistical analysis are incorporated from the [pilot protocol](../CARDX_H5_FINAL_ENGINEERING_QUALIFICATION/H5_SCIENTIFIC_PILOT_PROTOCOL.md) and [qualified pilot proposal](../CARDX_H5_FINAL_ENGINEERING_QUALIFICATION/execution/PILOT_EXECUTION_PROPOSAL.md). The launch grant binds their bytes and the exact parent specifications.

| Block | Parent family | Network / learner and sampler / train environment | Development / independent endpoint |
|---|---|---|---|
| 1 | Clearance and stall | 4100001 / 4100002 / 4200001 | 7100001 / 7100101 |
| 2 | Progress clip | 5100001 / 5100002 / 5200001 | 7200001 / 7200101 |

Development uses val cases 0–19 at 50k and 100k. Future endpoints use val cases 0–99 under their own seeds. Panel seeds were moved prospectively because proposed development and endpoint seeds could overlap the parent training reservation, including the validation check using the configured network seed. The provisional fresh-child training environment seeds are 4700001 and 5700001 to keep physical scenarios distinct from parent training. Child network and learner seeds remain as proposed. Phase A uses the qualified H10 CPU legacy SAC path and frozen donor at 0.5. The parent learner's fixed schedule is set to 300k for a possible exact continuation, while the Phase A dispatcher stops at 100k per parent. The network seed in the executable configuration equals the declared network seed.

At 50k use the existing H2 harm threshold of 16 unsafe episodes out of 20 for a block-scoped hold. A held block retains its paid checkpoint and single look. It has no paired H5 decision and requests no proposal. The independent block retains its own budget. A settled 100k severe-safety or integrity hold also makes the block ineligible for a manual proposal. If both admissible blocks complete and neither permits a selective edit, the gate is `NOT_EXERCISED`. Incomplete or held evidence is reported alongside any complete block. Thresholds, parent choices and the two-block denominator stay fixed.

Phase A authorizes at most 200,000 fresh steps, 16,000 charged development steps, 1,000 reconstruction steps and six elapsed hours. Each continuation reserves at most 200 reconstruction steps. Training at 50k and 100k uses separate worker settlements with exact-prefix recovery. No unmatched work is retried automatically. Donor acquisition, real LLM requests and API cost are zero. No endpoint or suffix work is dispatched in Phase A.
