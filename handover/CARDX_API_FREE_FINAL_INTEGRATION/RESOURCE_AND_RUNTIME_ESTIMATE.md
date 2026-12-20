# Resource and runtime estimate

| Measurement from live smoke | Value |
|---|---:|
| Native donor throughput including stage overhead | 39.39 steps/s |
| Shared candidate throughput over training dispatch | 33.26 steps/s |
| Development throughput over evaluation dispatch | 71.50 physical steps/s |
| Training interactions per measured simulator second | 119.19 steps/s |
| Full smoke wall time | 329.05 s |
| Artifact bytes at completion | 139,478,306 |
| Sampled peak working set | 1,973,743,616 bytes |
| Sampled minimum available host physical RAM | 5,234,900,992 bytes |

Extrapolating the native donor rate to 300,000 steps and the shared rate to 1,350,000 steps gives 13.39 hours of training dispatch. Using the historical H10 reference count of 39,795 evaluation interactions gives 13.55 hours including evaluation. Treating all 132,000 authorized evaluation interactions as physical gives 13.90 hours. These are linear projections from short smoke stages. Full-bank I/O, provider latency, substantial restart overhead and production-scale memory contention remain unmeasured. Use the existing caps in the production preflight proposal. Measured smoke consumption and extrapolated production consumption are accounted for separately.
