# Feedback information audit

The original next request saw the prior generation's three slots, admission results, executable RewardSpecs and spec digests, lineage labels, curve ages, development looks, H2 decision, provider usage and development resource accounting. A look carried clean, unsafe, timeout, discomfort steps, median normalized goal progress, training charged/committed, training time, physical/charged development and reconstruction. Reward component diagnostics were null. The previous packet was the immediately preceding generation only. Verification clean/unsafe scores and per-case outcomes were excluded. The wholesale resource summary was outside the intended allowlist. [Exact prompt pairs](ACTUAL_SANITIZED_MESSAGES.json)

| Signal | Seen by model | Reconstruction from existing development evidence |
| --- | --- | --- |
| Episode clean and unsafe, timeout, discomfort, median normalized progress | Yes | Exact receipt counts and alternative quantiles or breakdown by case |
| Native success, native collision, geometric overlap and intersection | No | Exact per-case flags and overlap steps |
| Minimum human clearance and early termination | No | Minimum clearance and episode length per case, including clearance quantiles and short unsafe failures |
| Per-case identity | No | Registry scenario ID, effective seed and state/observation start hashes. Compare candidates on common cases within each generation only. |
| Progress over training | Age-indexed aggregate | Reconstruct at 50k and where available 100k or 300k. A candidate stopped at 50k has no later curve evidence. |
| Stalling, oscillation, velocities and turn histories | No | Unavailable from episode summaries. Poor median progress and short duration do not determine true stall or oscillation. |
| Individual reward contributions, term activation, incentive conflicts | Null | Unavailable on development. Replaying a different partition can only support mechanism hypotheses. |
| Component behavior immediately before collision | No | Cannot reconstruct from minimum clearance and terminal flags. |

The evaluation worker uses `capture_events=True` to accumulate canonical outcome statistics. It does not provide an event sink and writes episode summaries only. No suitable, ordered pre-observation, action, next-observation and canonical-event development witness was found. Candidate transition shards are from training. Independent verification and final held-out data stay outside all evolutionary memory. [Evaluation worker](../../.t/x3/scripts/_integrated_live_eval_worker.py) · [Episode summary builder](../../.t/x3/src/cardx/evaluation.py) · [18 reconstructed looks](DEVELOPMENT_TELEMETRY.json)

## Verified isolation defect

Although the source flag said verification was excluded, the runtime included the entire worker accounting summary in `resource_consumption`. In the actual Gen 2 prompt the Gen 1 packet exposes its verification attempt key and reservation. Subtracting the six development looks from the mixed ledger gives 20,000 verification-reserved interactions and 5,436 physical verification steps. The Gen 3 prompt similarly exposes Gen 2's attempt and 20,000 charged / 6,473 physical steps. Its mixed cost ledger can reveal how much independent evaluation work happened. The outcomes, scenario data and raw verification rows were not embedded. The unsent Gen 3 feedback packet also held a verification operation entry. The redesigned packet excludes all this metadata, so original isolation is partial and redesigned isolation is verified offline for the supplied case. [Per-generation isolation fields](PROMPT_AND_IDENTITY_EVIDENCE.json)

## Recurring slot_1 failure at 50k

| Generation | Native and clean successes | Native and geometric unsafe episodes | Timeout flags | Median minimum clearance | Median progress | Median steps | Discomfort steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 / 3 | 17 / 17 | 0 | −0.170 m | −0.011 | 12 | 70 |
| 2 | 1 / 1 | 19 / 19 | 0 | −0.375 m | −0.032 | 8.5 | 53 |
| 3 | 0 / 0 | 20 / 20 | 0 | −0.216 m | −0.032 | 9.5 | 67 |

Every native collision in these three looks overlapped a pedestrian geometrically. Raw discomfort counts are censored by early termination and should be shown with duration or normalized by exposure for comparison. Low discomfort counts in a short crash episode cannot certify safe navigation. Within each generation the other two slots had 0–1 unsafe at 50k. Between generations, the seed block and evaluation panel both changed. The repeated observation supports an unsafe phenotype under the tested conditions. Neither term causation nor universal risk is established. [Focused development packet](SLOT_1_REPAIR_EVIDENCE.json)
