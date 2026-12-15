# Final research recommendation

## Question

What is the simplest scientifically defensible selective reward-refinement mechanism for CARDX, given the closest existing implementations?

## Answer

**Evidence-gated, single local typed patch on an immutable child, compared against equal-budget continuation of the parent, with fail-closed missing-data / undertraining vetoes and rollback-by-selecting the frozen parent.**

This is already the spirit of `FUTURE_H3_H5_INTERFACES.md` and master-plan H5. Upstream code does **not** provide a ready-made superior alternative; most IRD systems always rewrite on a fixed schedule. The closest *scientific* precedent for the continue-vs-refine question is the Diagnostic paper’s matched-budget study (PAPER_ONLY), including its negative Hopper result.

## Design disposition

| Option | Verdict |
|---|---|
| Retain H5 | **YES** |
| Minimal corrections | **YES** (see corrections doc) |
| Simplify further | Optional later if taxonomy adds no value vs continuation |
| Reject H5 | **NO** — hypothesis still open and poorly covered by prior *code* |
| Expand toward Eureka/RDA/LaRes/RF-Agent/URDP | **NO** |

## What not to do next

- Do not implement H5 inside the active H4 live-qualification worktree without an isolated branch/authorization.
- Do not claim novelty for modular rewards or iterative LLM refinement.
- Do not spend sim/LLM budget until H4 live qualification and H5 protocol freeze are accepted.
- Do not treat missing official MLREF/R*/Diagnostic code as permission to invent “official” repos.

## Stop state

`WAIT_AT_H4_H5_UPSTREAM_DEEP_SOURCE_AUDIT_REVIEW`
