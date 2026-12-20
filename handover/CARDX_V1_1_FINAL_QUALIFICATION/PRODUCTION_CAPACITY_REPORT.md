# Production-capacity synthetic memory probe

The production-shape probe passed using the existing Windows preflight memory, system commit and disk guards. It loaded a 300,000-row native bank through the H15 archive path, compiled and atomically published a 300,000-row DEB bank, verified publication and reused it, and loaded that bank through the H15 worker loader. It allocated and filled the 1,000,000-row shared replay buffer, published a compressed replay and real shared sidecar, released the live replay, and restored the checkpoint replay and pinned sidecar. The synthetic base checkpoint contains declared model and simulator-state placeholders. Full SAC state publication and restoration were exercised at the separate physical smoke scale.

| Measurement | Result |
| --- | ---: |
| Peak process working set | 2.40 GiB |
| Peak sampled process private commit | 3.66 GiB |
| Minimum sampled available physical RAM | 7.28 GiB |
| Minimum sampled system commit headroom | 8.32 GiB |
| Online replay array size | 948,000,000 bytes |
| Synthetic replay checkpoint size | 4,607,416 bytes |
| Entire probe output size | 13,497,540 bytes |
| Dynamic compile, publish and pin check | 8.42 seconds |
| Replay checkpoint publication and restoration | 1.76 / 1.24 seconds |

The data are synthetic and highly compressible. Representative H15 checkpoint entropy and sustained peak memory of full-duration production training are unmeasured. Keep the 70 GiB minimum free disk and existing memory checks. Allow approximately 290 MiB uncompressed per 300,000-row bank, with up to two extra immutable versions, plus worker archives and the existing checkpoint retention. Log bank compilation separately from actor/learner time. The capacity probe used zero simulator steps, optimizer updates and API requests.

[Raw phase measurements](PRODUCTION_CAPACITY_MEASUREMENTS.json)
