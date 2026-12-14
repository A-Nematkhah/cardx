# Fixed-Task + Shaping Reward Architecture Proposal

Generated: 2026-12-09T00:07:49.317147+03:30
Status: **PROPOSAL ONLY — not implemented; not authorized**.

## Proposed decomposition

R_total = R_fixed_task + R_generated_shaping

### R_fixed_task (immutable navigation contract)

Suggested minimal terms (coefficients to be frozen before training):

- Success: positive terminal when Native success is true.
- Collision: negative terminal when Native sim_collision / authorized unsafe contract fires.
- Timeout / truncate: explicit non-success accounting (0 or small penalty; must not mask collision).
- Independent unsafe geometric overlap: either folded into collision contract or reported separately without silently equating to Native collision.

**Do not claim fixed collision penalties guarantee safety.** They encode objectives; policies can still fail.

### R_generated_shaping

- Progress potential / clearance shaping / optional smoothness.
- Prefer potential-based forms where theory applies (Ng et al., 1999 PBRS) so optimal policies of the fixed task are preserved **when** shaping is a discounted potential difference of a state potential.

## Upstream reading (pinned library; no code copied into CARD-X runtime)

| Work | Local pin | Relevance |
| --- | --- | --- |
| PBRS (Ng et al. 1999) | paper-only in index | Policy invariance under potential shaping |
| Text2Reward | cardx_upstream/Text2Reward @ e7f57efc... | LLM-written dense rewards often assume task success/fail already defined by env |
| Eureka | cardx_upstream/Eureka @ 9eee4280... | Evolves reward code against task fitness; task success remains external metric |
| LaRes | cardx_upstream/LaRes @ ba7f452b... | Experience reuse + reward search; reward_utils are task helpers, not a fixed+shaping ABI |
| SD-KRE | cardx_upstream/SD-KRE @ 8179ceb6... | Structural decoupling / component reuse of reward modules |
| MLREF | **no verified repo** in index | Paper-level modular reuse only; no local code pin |

### How originals preserve task objectives

- Eureka/Text2Reward-style pipelines typically **optimize reward code** while evaluating with environment task success; they do not generally replace the env’s success definition with the generated reward alone in the outer loop.
- CARD-X current numeric path is different: generated/control rewards **replace** Native scalar reward inside the step loop.
- Therefore introducing R_fixed_task is a **new experimental version**, not a silent patch to Vanilla history.

## Versioning

- Historical Vanilla / Phase 3C.1 controls remain negative/diagnostic evidence.
- New ABI/version identifiers required before any training.
