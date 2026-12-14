# Upstream Code Provenance (Phase 3B)

CARD-X Shared Experience is an **independent adaptation**. No upstream modules were copied into `src/cardx`.

| Project | Path | Commit (verified) | License |
| --- | --- | --- | --- |
| LaRes | `D:\Thesis\Implementation\cardx_upstream\LaRes` | `ba7f452b7bec472854a35329394042778a71d37f` | MIT (`LICENSE`) |
| BPref / PEBBLE | `D:\Thesis\Implementation\cardx_upstream\BPref` | `f3ece2ecf04b5d11b276d9bbb19b8004c29429d1` | MIT (`LICENSE`) |
| RLPD | `D:\Thesis\Implementation\cardx_upstream\RLPD` | `c90fd4baf28c9c9ef40a81460a2e395092844f88` | MIT (project docs / audit; no separate root LICENSE file located at pack time) |

## Concepts borrowed (ideas only)

- PEBBLE: reward-channel relabel over stored transitions (not in-place global buffer mutation).
- RLPD: configurable offline/online mix ratio; matched update counts.
- LaRes: multi-reward experience reuse **without** implementing weight transfer / Thompson Sampling / std rescaling.

## Explicit non-copies

- No JAX/Flax RLPD learner code.
- No BPref preference model / custom SB3 forks.
- No LaRes Worker multiprocess population.

Audits: `handover/phase_03a/*_DEEP_SOURCE_AUDIT.md`.
