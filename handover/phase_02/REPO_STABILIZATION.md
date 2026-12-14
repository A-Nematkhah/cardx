# Repository stabilization — Phase 1 baseline snapshot

## Git identity

| Field | Value |
| --- | --- |
| Branch | `feature/vanilla-reward-discovery` |
| Phase 1 baseline commit | `dab22545b2a6da12923f89c75d1ae71a94d19df1` |
| Message | Establish verified Phase 1 engineering baseline and agent context. |
| Prior HEAD (Vanilla) | `654444deed367eb210d9f5d6c185aa745d1b80a3` |
| Foundation | `1c2720e9223eee67978da26f694685cb5384badf` |

## Classification

- **Committed:** verified Phase 1 `src/cardx` modules, tests, scripts, `handover/phase_00`–`phase_01` evidence/docs, `research/` agent context and master-plan live files, `AGENTS.md`, Cursor rules.
- **Left untracked:** root archival copy `CARDX_Master_Implementation_Plan_v1.0.md` (canonical plan remains `research/master_plan/MASTER_IMPLEMENTATION_PLAN.md`).
- **Excluded:** `.venv*`, checkpoints/replay dumps, credentials, held-out data, unrelated user edits.

## Source / runtime reconciliation

- Executable identity for Phase 2A: `PYTHONPATH=src` + `.venv-clean` (Torch `2.11.0+cpu`, SB3 `2.9.0`, NumPy `1.26.4`, Python `3.10.11`).
- All paths in `handover/phase_01/evidence/SOURCE_SNAPSHOT.json` matched the committed working tree at preflight (0 mismatches).
- `.venv` (CUDA torch wheel) is **not** the Phase 1 verified runtime and must not be used for Phase 2A.
- Documentation commits do not invalidate historical Phase 0/1 receipts; runtime/source digests are checked separately.

## Operations not performed

No `git add -A`, amend, force-reset, clean, rebase, or remote push.
