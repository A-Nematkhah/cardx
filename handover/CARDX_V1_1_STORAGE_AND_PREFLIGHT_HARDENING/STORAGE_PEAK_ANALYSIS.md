# H15 AGS + DEB storage peak

The budget models full use of three Thin-3 generations. Each generation's three 50k screens, two promotions to 100k and the single finalist's 150k, 200k, 250k and 300k checkpoints produce nine retained candidate bundles. Production retains all of those bundles because scheduled evaluation and settled receipt replay can refer to an older frontier. The native donor contributes six additional 50k-spaced checkpoints.

| Component | Conservative storage |
| --- | ---: |
| Native donor and candidate transition archives plus two additional immutable DEB versions | 2.12 GiB |
| 33 retained replay, learner and sidecar bundles | 31.56 GiB |
| Telemetry, independent receipts, provider payloads and final evidence | 1.16 GiB |
| Two transient checkpoint bundles | 1.91 GiB |
| Interrupted publications and superseded-prefix recovery allowance | 2.00 GiB |
| Estimated total additional peak | **38.75 GiB** |
| Existing minimum free space retained on the same volume | **70.00 GiB** |
| Initial free space needed for this estimate | **108.75 GiB** |

A checkpoint envelope uses 948,000,000 bytes for the full online replay array, 3% encoding margin and 48 MiB for model and sidecar state. Transition accounting uses 1,014 bytes per row before compression. The estimate conservatively retains full replay capacity at each bundled milestone. It is an engineering planning envelope and the recovery allowance is an estimate. Donor v1 points to the native archive. Later immutable versions each occupy at most 300,000 rows and are counted twice at most. A hard-link saving is not assumed.

The complete historical H10 comparator has 27 compressed candidate checkpoint bundles totaling 2.79 GiB, with largest bundle about 169 MiB. Its training shards total about 0.56 GiB. Those measured bytes support favorable compression in H10, with limited evidence for long-running H15 replay entropy. Existing replay checkpoints use gzip and transition shards use compressed NPZ. Changing compression, checkpoint retention or the 70 GiB floor would trade against CPU time, exact restart or the approval contract. The previous 108.75 GiB threshold is retained as a planning envelope.

[Historical file-size comparable](HISTORICAL_STORAGE_COMPARABLE.json)
