# Upstream reference audit — Phase 2A scope

Focused checks only. No clones, no Phase 3 LaRes implementation, no bulk audits.

## Index consulted

`D:\Thesis\Implementation\cardx_upstream\REPOSITORY_INDEX.csv`

## Relevant pins for Native H10 / SAC pilot

| Method | Local path | Recorded commit | Phase 2A use |
| --- | --- | --- | --- |
| CrowdNav++ | `cardx_upstream\CrowdNav-PlusPlus` | `390773137be04ed14e27620dc5fd7c5e1a5b1f62` | Provenance context for vendored simulator lineage; CARD-X does not import this tree at runtime |
| CrowdNav (original) | `cardx_upstream\CrowdNav` | `20d678085c06831e658a65b9e20c8bb6f6ecdc10` | Historical SARL reference only |
| DS-RNN / CrowdNav family | present in index | pinned | Not executed |
| LaRes | `cardx_upstream\LaRes` | `ba7f452b7bec472854a35329394042778a71d37f` | Deferred — experience-reuse work is Phase 3+; not started |
| stable-baselines3 | installed package 2.9.0 | Phase 1 library manifest | Effective SAC settings taken from CARD-X `explicit-sb3-2.9` profile, matched to Phase 1 resolved config |

## Compatibility notes

- CARD-X remains independently executable via vendored CrowdNav adapter + SB3; no runtime dependency on `cardx_upstream`.
- Phase 2A does not copy upstream training loops. Native reward, termination, observation and SAC hyperparameters are unchanged from the Phase 1 verified contract.
- LaRes replay/relabel ideas are out of scope; transition-archive readiness is documented after the Native run without implementing reuse.
