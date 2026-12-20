# Production memory qualification

**Verdict** `BLOCKED_BY_EXISTING_HOST_RESOURCE_GUARD`.

| Final offline admission sample | Bytes |
|---|---:|
| Available physical RAM | 2,578,567,168 |
| Required available RAM at admission with allocations reserved | 6,471,767,296 |
| Projected simultaneous replay and synthetic donor allocations | 2,176,800,000 |
| Worker working set at admission | 503,783,424 |
| Worker private commit at admission | 1,408,385,024 |
| Windows commit headroom | 3,437,428,736 |
| Free disk | 81,775,349,760 |

The RAM shortfall was 3,893,200,128 bytes. The sample comes from the actual Windows probe before allocation. The existing 4 GiB available-RAM floor, 8 GiB worker ceiling, 70 GiB free disk floor and commit-headroom check were retained. No simulator, SAC learner, replay allocation at capacity or checkpoint writing started.

The projection contains two 948,000,000-byte online replay instances for 1,000,000 rows and 280,800,000 bytes for the synthetic donor's 300,000 observation/action rows. It excludes donor metadata and other production costs. Peak memory, private commit, minimum available RAM, minimum commit headroom and disk usage across production-capacity phases remain unmeasured.

The disposable capacity probe now records sampled memory separately during allocation, gzip publication and restoration. It marks the receipt complete only after verifying round-tripped replay arrays. The probe reports the compressed synthetic file size, online uncompressed array bytes and the remaining disk. Synthetic compressibility cannot establish production snapshot size. Use a fresh output directory and keep the original receipts when protected host headroom becomes available.

[Final blocked receipt](FINAL_CAPACITY_PROBE_MEASUREMENTS.json) and [exact command](NEXT_RUN_COMMANDS.md)
