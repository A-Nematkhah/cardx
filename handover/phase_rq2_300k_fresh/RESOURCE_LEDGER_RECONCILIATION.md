# RQ-2 Resource Ledger Reconciliation (fresh)

Generated: 2026-12-09T15:34:00.774295+03:30

## Physical attempted

```json
{
  "train_probe": 300000,
  "development": 15883,
  "reconstruction": 0
}
```

## Committed / remaining

```json
{
  "committed": {
    "train_probe": 300000,
    "development": 15883,
    "reconstruction": 0
  },
  "remaining": {
    "train_probe": 0,
    "development": 8117,
    "reconstruction": 2000
  }
}
```

## Settle receipt

```json
{
  "status": "complete",
  "used": {
    "development": 15883,
    "reconstruction": 0,
    "train_probe": 300000
  },
  "committed": {
    "development": 15883,
    "reconstruction": 0,
    "train_probe": 300000
  },
  "wall_seconds": 5775.746458499998,
  "cpu_seconds": 5719.046875,
  "peak_working_set_bytes": 1854349312,
  "updates_completed": 299900,
  "reset_calls": 2380,
  "scratch_bytes_at_end": 418058352
}
```

## Notes

- Physical buckets from `account_step`; do not equate with optimizer update counts.
- Guard probe seconds (268.66329660001793) are a subset of wall, not additive.
- Historical failed RQ-2 30k and FRQ 512 (256 excess unauthorized) remain separate consumed research costs.
- No second fresh attempt; single sealed authorization.
