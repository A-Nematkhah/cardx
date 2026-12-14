# H2 Revised Architecture (H1 Shared Experience Integrated)

Generated: 2026-12-13T10:11:58.543281+03:30

## Decision
Master Plan v1.2 remains authoritative. H1–H5 roadmap preserved. Isolated-replay H2 remains the scientific control; integrated H1+H2 is the primary proposed operational search pipeline.

## Layers
1. Reward/candidate registry (`registry.py`)
2. Donor manager (`source.py`)
3. Shared replay bank binding (contracts + existing `cardx.experience`)
4. Progressive execution engine (`engine.py` offline; live denied)
5. Scheduler policies (`policy.py`) — Astra + SHARED_PPT*
6. Evaluation receipts (offline Look objects; live pending)
7. Search-level resource accounting (`SearchCostLedger`)
8. Final selection (`finalize_search`)
9. Offline scheduler simulation (`replay.py`)

## Regimes
- `ISOLATED_REPLAY` (control)
- `FROZEN_SHARED_REPLAY` (recipients)
- `IN_SEARCH_DONOR` (donor isolated, then recipients shared)

No second SAC, no replacement SharedReplayBuffer, no H3 controller.
