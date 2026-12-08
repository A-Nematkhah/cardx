# CARD-X — Current state snapshot

**Subordinate document.** If this page disagrees with [`PROJECT_STATE.json`](../master_plan/PROJECT_STATE.json) or [`NEXT_ACTION.md`](../master_plan/NEXT_ACTION.md), those files win. Refresh this snapshot when live state changes.

Snapshot written: 2026-12-08 (Cursor onboarding / knowledge-base pass).

## Git

| Field | Value |
| --- | --- |
| Branch | `feature/vanilla-reward-discovery` |
| HEAD (committed) | `654444deed367eb210d9f5d6c185aa745d1b80a3` — Vanilla v0.2 baseline |
| `main` / foundation | `1c2720e9223eee67978da26f694685cb5384badf` (`foundation-v0.1`) |
| Working tree | **Dirty**: Phase 1 source/docs largely uncommitted (`learner.py`, `session.py`, `resources.py`, modified core modules, `handover/`, `research/`, `tests/test_phase1.py`, …) |

Do not discard uncommitted Phase 1 work.

## Phase status (from live state)

| Item | Status |
| --- | --- |
| Phase 0 | Closed — engineering GO; scientific NO-GO; real LLM NOT_VERIFIED |
| Phase 1 | `COMPLETE_AWAITING_USER_ACCEPTANCE` — engineering `GO_BOUNDED_CPU_CONTRACT`; scientific Native NO-GO; LLM NOT_VERIFIED |
| Phase 2 | **Not authorized** (`phase_2_authorized: false`, budget null) |
| Next action | `WAIT_FOR_EXPLICIT_PHASE_2_AUTHORIZATION` after Phase 1 acceptance |

## Verified capabilities (engineering)

- Independent CrowdNav H10 + CPU SAC foundation with receipts.
- Transition archive, relabel offline, exact CPU resume (compatible identity).
- Vanilla Mock discovery loop with feedback to second generation.
- Phase 1 contracts: panels, endpoint events, budget journal, checkpoint publication recovery tests, short parity/benchmarks.
- Upstream library present with indexes (audits mostly pending).

## Not verified / NO-GO

- Long-horizon Native scientific qualification.
- Statistical safety / compute-savings claims.
- Live LLM provider integration.
- Confirmatory thresholds (explicitly not frozen).
- Final panel access (`final_episodes: 0`).

## Canonical links

- State: `research/master_plan/PROJECT_STATE.json`
- Next: `research/master_plan/NEXT_ACTION.md`
- Freeze: `research/master_plan/PROTOCOL_FREEZE.json`
- Ledger: `research/master_plan/RESOURCE_LEDGER.jsonl`
- Phase 0/1 reports: `handover/phase_00/PHASE_00_REPORT_FA.md`, `handover/phase_01/PHASE_01_REPORT_FA.md`
- Phase 2 proposal only: `handover/phase_01/PHASE_02_PROPOSAL.md`

## Resource note

Phase 0 and Phase 1 approved budgets are **closed**. Remaining counters inside Phase 1 history are not a license to spend further steps.
