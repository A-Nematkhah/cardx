# Prompt capacity qualification

**Input verdict** `PASS_OFFLINE_PRODUCTION_PRESSURE_FIXTURES`. **Output verdict** `PENDING_PROVIDER_USAGE_QUALIFICATION`.

The campaign now renders Gen2 and Gen3 with `cardx_h15_development_memory_compact_v1`. The unmodified Gen1 H4 request uses the existing renderer. The original E1.1 wire renderer and archived requests are preserved. The compact wire payload retains all development look IDs and safety/outcome counts, selected parents and their exact canonical RewardSpecs and digests, and every known historical reward identity and component set. H4-valid rejections and abstentions keep their dispositions. Continuous measures are represented at six significant digits, and the two assigned parent looks can carry diagnostic vectors in their exact spec order. The full projected evidence and admissions are persisted locally. Validators read the full local memory and apply the existing H4, Evolution V2 and novelty rules.

| Offline input | Prompt UTF-8 bytes | Serialized HTTP JSON bytes | Conservative input tokens including framing | Token headroom |
|---|---:|---:|---:|---:|
| Gen1 H15 | 4,268 | 4,809 | 4,524 | 5,476 |
| Production-sized Gen2, three specs and six looks | 7,409 | 8,163 | 7,665 | 2,335 |
| Production-sized Gen3, six specs and 12 looks | 9,031 | 9,901 | 9,287 | 713 |
| Gen3 with a rejected proposal and an abstention | 7,703 | 8,467 | 7,959 | 2,041 |
| Original physical-smoke Gen3 | 9,380 | 10,300 | 9,636 | 364 |
| Re-encoded physical-smoke Gen3 | 6,816 | 7,538 | 7,072 | 2,928 |

The pressure fixtures use six-term H4 specs with long numeric representations, real production look counts, candidate safety failures and distinct parents. They exercise a previously over-limit Gen3 input. Reordered input maps render byte-identically. The dispatch guard still rejects an oversized compact request. The 10,000-token input authorization counts prompt content using UTF-8 bytes plus a 256-token framing allowance. Serialized HTTP JSON bytes are measured separately. No provider tokenizer ran.

The 2,048-token completion cap still requires real-provider confirmation. Two synthetic valid three-role outputs with six terms per slot measured 4,075 and 6,268 UTF-8 content bytes at different text lengths. Their bytes give a loose upper bound and cannot establish whether the provider's actual completion tokens fit. The compact prompt requests concise text and retains every required hypothesis and tradeoff field. Review actual usage, complete JSON, validated roles and zero truncation during a fresh provider-only qualification. The offline evidence calls for no input-cap increase and provides no measured reason to revise the output cap yet.

The frozen planning rates give a reserve of USD 0.01762 per request and USD 0.05286 for three requests inside the USD 0.10 campaign ceiling. Counts, retry policy and reserves are unchanged. Any rate verification belongs to the later authorized provider preflight.

[Measured body hashes and sizes](FINAL_PROMPT_CAPACITY_MEASUREMENTS.json)
