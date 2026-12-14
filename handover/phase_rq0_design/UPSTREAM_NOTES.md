# Upstream notes for RQ-0 (no code copied)

Generated: 2026-12-09T00:20:49.745957+03:30

| Work | Pin / status | Relevant mechanism vs CARD-X proposal |
| --- | --- | --- |
| PBRS (Ng et al. 1999) | paper in index; no repo | Policy invariance for `γΦ'−Φ`; clip progress ≠ PBRS |
| Text2Reward | `cardx_upstream/Text2Reward` @ e7f57efc... | LLM dense rewards; task success usually external |
| Eureka | `cardx_upstream/Eureka` @ 9eee4280... | Evolves reward code against task fitness |
| LaRes | `cardx_upstream/LaRes` @ ba7f452b... | Experience reuse + reward search utilities |
| SD-KRE | `cardx_upstream/SD-KRE` @ 8179ceb6... | Structural component decoupling of rewards |
| MLREF | no verified local repo | paper-level modular reuse only |

CARD-X fixed-task composer + event-aware ABI are **new proposals**, not ports.
