# H10 archive composition analysis

The verified frozen native basis and three Gen1 training archives support an offline analogue using the DEB sampler. H15 bank ingestion requires the pinned H15 contract and campaign-local checkpoints.

| Requested native anchor | Realized native / three candidate shares (thousand rows) | Repeated factual fingerprints | Unique positions in 100k uniform replay draws | Estimated compressed MiB |
| --- | --- | ---: | ---: | ---: |
| 25% | 100 / 75 / 50 / 75 | 115 (0.038%) | 85,063 | 126.36 |
| 50% | 150 / 50 / 50 / 50 | 75 (0.025%) | 85,063 | 126.04 |
| 75% | 225 / 25 / 25 / 25 | 27 (0.009%) | 85,063 | 125.58 |
| 100% | 300 / 0 / 0 / 0 | 0 | 85,063 | 125.11 |

All alternatives had zero duplicate archive-step identities. Repeated factual fingerprints cover observations, actions and done flags. Their frequency is distinct from duplicate source identities. At 50%, the uniform draw reached 42,535 distinct native rows and 14,217, 14,222 and 14,089 distinct rows across candidates. Equal total coverage across the table follows from drawing with the same seed over 300,000 positions.

At 50%, unsafe strata contained 6,596 transitions, success-only strata 6,051 and remaining terminal strata 1,161. Ordinary early, middle and late strata held 69,985, 116,572 and 99,635 rows. The reported collision and geometric flags overlap. The native-only analogue had 1,278 unsafe stratum rows. This composition and the increase in terminal events motivate a prospective check of distribution shift.

Each mixture sampled 48 labels per contributing source (192 in total, or 48 for the native-only control) for float32 H4 parity against direct canonical composition. Maximum absolute difference was 0.0. This verifies replay-label behavior on the sampled facts and provides no estimate of learned performance.

[Source hashes, event strata and sampling measurements](H10_OFFLINE_METRICS.json)
