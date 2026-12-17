# Repository inventory

Logical file sizes include ignored experiment runs, the native environment, scratch and Git metadata. The starting snapshot followed baseline setup. Final counts were sampled before the documentation commit. Test outputs and Git history account for growth. Absence of net space gain does not change the measured 21,552 bytes of regenerable cache removed.

| Root | Classification | Before files | Before bytes | After files | After bytes |
|---|---|---:|---:|---:|---:|
| `.` | ACTIVE | 9 | 84,318 | 9 | 84,475 |
| `.cursor` | ACTIVE | 2 | 3,367 | 2 | 3,367 |
| `.git` | HISTORICAL_EVIDENCE | 347 | 585,534,465 | 374 | 585,617,986 |
| `.pytest_cache` | REGENERABLE | 5 | 21,552 | 0 | 0 |
| `.t` | TEMPORARY | 2,184 | 426,740,243 | 3,887 | 587,957,961 |
| `.venv` | ACTIVE | 937 | 13,829,727 | 1,263 | 17,267,795 |
| `build` | REGENERABLE | 44 | 199,158 | 44 | 199,158 |
| `configs` | ACTIVE / BASELINE | 18 | 9,244 | 18 | 9,244 |
| `docs` | ACTIVE / BASELINE | 17 | 29,904 | 17 | 29,904 |
| `handover` | HISTORICAL_EVIDENCE / ACTIVE | 3,460 | 1,002,146,557 | 3,512 | 1,002,570,287 |
| `research` | ACTIVE / EXPERIMENTAL / HISTORICAL_EVIDENCE | 63 | 442,122 | 63 | 443,824 |
| `runs` | HISTORICAL_EVIDENCE | 26,628 | 8,018,975,422 | 26,628 | 8,018,975,422 |
| `scripts` | ACTIVE / SUPERSEDED / BASELINE | 81 | 1,281,014 | 85 | 1,330,060 |
| `src` | ACTIVE / BASELINE | 194 | 1,519,400 | 202 | 1,576,400 |
| `tests` | ACTIVE | 77 | 438,123 | 105 | 747,197 |
| `vendor` | ACTIVE / REGENERABLE | 29 | 8,625,799 | 29 | 8,625,799 |
| **Total** | | 34,095 | 10,059,880,415 | 36,238 | 10,225,438,879 |

## Retained categories

- Baselines include Native, Vanilla and the reference H2 policies. H3 controller proposals and TAP/WRA documents remain experimental.
- Superseded launch notes and earlier audit outputs remain historical evidence. The verification addendum supersedes pending-verification status and its original artifact paths still resolve.
- Duplicate snapshots and exports inside historical review packages retain their provenance. The only copied runtime data is the small byte-identical H4 mapping.
- The existing research archive and overlapping recovery artefacts remain at their paths because their complete reference graph has not been established.
- Out-of-tree source snapshots and Git worktrees were excluded from the workspace size. The pre-existing worktrees and empty stash list were left in place.

## Remaining files of at least 128 MiB

- `.git/objects/pack/pack-326d77a45bc0c8630bd984dddbc75f9a34740938.pack` (411,933,797 bytes)
- `handover/CARDX_H4_Live_Engineering_Qualification_Review/ARM_EXECUTION_RECEIPTS.json` (165,516,388 bytes)
- `runs/h2/independent_validation/h2-independent-validation-v1/candidates/IV_A/checkpoints/step_000000300000_782279405470_e56d12be/replay.pkl.gz` (134,654,860 bytes)
- `runs/integrated/gen1_recovery_from_150k_v1/candidates/gen1_slot_1/checkpoints/step_000000300000_d632c2bf0542_ee35742a/replay.pkl.gz` (134,562,907 bytes)
- `runs/h2/independent_validation/h2-independent-validation-v1/candidates/IV_D/checkpoints/step_000000300000_db0d3e3760a9_982f6b73/replay.pkl.gz` (134,555,539 bytes)
