# Actual prompt comparison

The complete sanitized messages are in [ACTUAL_SANITIZED_MESSAGES.json](ACTUAL_SANITIZED_MESSAGES.json). Each request contained exactly one user message and no client-supplied system message. Source prompt text equals the stored request content for all three generations. The first four instruction lines share one SHA-256 across generations. They identify H4 generation, schema version, allowed components and the three JSON slot keys. The fifth line is a compact JSON packet ordered by key with the registry, generation number, prior development feedback, protected events and slot schema. The provider's undisclosed system framing is outside the captured record. [Request and identity audit](PROMPT_AND_IDENTITY_EVIDENCE.json)

| Request | Prior evidence | UTF-8 bytes | Billed input | Cached input | Output | Finish |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Gen 1 | null | 2,950 | 1,086 | 128 | 263 | stop |
| Gen 2 | full Gen 1 packet | 9,551 | 3,050 | 128 | 431 | stop |
| Gen 3 | full Gen 2 packet | 9,559 | 3,049 | 128 | 377 | stop |

The model was `grok-4.3` in every request, `reasoning_effort=none`, JSON object output, `max_completion_tokens=2048`, one response, no streaming, no tools. The payload omits temperature, top-p and seed. The Vanilla setting of temperature 0 was never sent through this route. Effective sampling defaults, latent model version and random state were not captured. The recorded input gate used byte-plus-framing estimates of 3,206, 9,807 and 9,815. No request reached the authorized 10,000 input or 2,048 output cap. There is no client truncation evidence or provider length stop. The provider reported a 128-token cached prefix for each call. Caching of an input prefix does not establish cached generation. The full response IDs, token counts and raw content bytes differ. [Original serialized requests and provider receipts](../CARDX_REAL_LLM_THREE_GENERATION_PILOT/XAI_FINAL_CLOSEOUT.md)

The original message mandates format only. It does not direct exploitation, repair, exploration, preservation, reproduction, minimum change, history-wide novelty or abstention. There is no worked numerical RewardSpec exemplar in Gen 1. The schema names the template and publishes registry ranges. Gen 2 and 3 include previous completed RewardSpecs verbatim in fixed slot order, with performance attached. They could anchor the model to copying actual candidates, particularly given the preserved order. This is a plausible mechanism, not a causal result. Gen 3 sees Gen 2 only, so the recurrence and previous failed variants are never joined across generations. The prior packet also copies a mixed resource object with verification-attempt IDs and totals. No verification scores appear, but this metadata contradicts strict isolation. See the corrective audit in the feedback report.

| Active term | Weight range (zero excluded) | Parameters |
| --- | --- | --- |
| clearance_linear@1 | 0–5 | margin 0.05–1 m, floor −1–0 m |
| clearance_normalized@1 | 0–2 | margin 0.05–1 m |
| clearance_quadratic@1 | 0–5 | margin 0.05–1 m |
| goal_distance_penalty@1 | 0–1 | none |
| progress_clip@1 | 0–4 | clip 0.01–1 m |
| progress_delta@1 | 0–4 | none |
| stall@1 | 0–1 | speed 0.01–0.30 m/s, distance 0.10–3 m |

H4 permits at most six terms. The registry metadata lists an additional archive-only alignment term that is excluded from active proposals. Fixed-task outcomes and protected-event precedence remain composer-owned. The JSON object setting requires JSON, while schema, component validity and identity are enforced locally.

The raw choices already matched the same terms, scalar parameters and slot order. Differences in formatting and key order canonicalize away. Local admission did not transform distinct proposals into one identity or move candidates between slots. Each raw slot digest matched its sealed executable spec and learner binding in each generation. [Source prompt builder](../../.t/x3/src/cardx/integrated/xai_generation.py) · [H4 contracts](../../.t/x3/src/cardx/h4/contracts.py)
