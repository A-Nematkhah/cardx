# Raw formula parity and mismatch register

## Fixture suite (`tests/test_h4_parity.py`)
- Eight slots × 10 boundary fixtures: **0 float32 bit mismatches** (101 H4 tests total green with contracts/identity/mock/telemetry).

## Existing donor transition scan
- Source: `runs/h1/matched-v1/.../transitions/shard-*.npz` (and continuation shards as streamed)
- Rows compared: **300000**
- Formula evaluations (legacy + modular): **4800000** (cap)
- Float32 mismatches: **0**
- Float64 max abs diffs: see `PARITY_AND_CACHE_REPORT.json` (`float64_max_abs_diff`; expected ~0 when identical arithmetic)

## Compatibility notes (documented, not silent hash edits)
- `clearance_quadratic@1`: zero when `c < 0` (Reward C legacy gate)
- `legacy_absolute_alignment@1`: absolute goal-position alignment (archive-only)
- Legacy reward `composer_sha256` identities unchanged

## Cache decision
- Component cache: **OFF**
- Reason: no amortized gain vs existing total `RelabelCache` for offline single-candidate stage
