# H1 Matched Protocol Proposal

**Status:** PROPOSAL_NOT_AUTHORIZED  
**Stop:** WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION

Do **not** execute under this file. Do not redefine RQ-3 as the matched control.

## Arms

| Arm | Learner | Reward | Shared |
|---|---|---|---|
| Control | Fresh ordinary SAC | Frozen Reward B | 0.0 (no donor) |
| Treatment | Fresh Shared SAC | Frozen Reward B | 0.5 (RQ-2 A bank) |

Both arms: matched init, learner seed 61002, network seed 61001, new block `h1-matched-block-v0`, legacy SAC, max 300k fresh interactions, shared eval boundaries.

## Predeclared quality (before outcomes)

- Promising screen: ≥5/20 clean and ≤4/20 unsafe (exploratory).
- Cost-to-quality primary: first boundary meeting that screen.
- Policies that never reach target: report full-horizon cost; no post-hoc softer threshold.
- RQ-3 9/20 clean / 3/20 unsafe is a descriptive reference only — not an equivalence margin or safety certificate.

## Cost views

1. Incremental conditional on existing donor.
2. Full sequential reward-discovery including donor creation.

Computational savings remain NOT_VERIFIED until complete accounting under separate authorization.
