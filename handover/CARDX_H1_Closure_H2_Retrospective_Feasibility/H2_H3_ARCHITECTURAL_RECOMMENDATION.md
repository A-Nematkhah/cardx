# H2/H3 Architectural Recommendation

Generated: 2026-12-13T09:09:52.862237+03:30

## Progressive training justified by existing evidence?
**Partially, as an engineering motivation only.** Shared Replay already front-loads quality under H1, which reduces the marginal value of complex progressive pruning for shared recipients. Isolated search still shows expensive late confirmation — progressive allocation is more relevant there — but irreversible early elimination is not yet supported.

## Merge H2 with H3?
**Yes, prefer merging for the thesis architecture unless a strategic review demands otherwise.**
- H2 alone lacks sufficient retrospective ranking evidence (`INSUFFICIENT`).
- Building a full scheduler subsystem before a risk-aware controller (H3) risks sunk architecture.
- A **simple progressive no-prune / early-stop-for-quality-target** layer can live as a thin utility inside a later controller rather than an independent research pillar.

## Could a simple scheduler deliver most benefit?
Likely **yes** relative to sophisticated risk-aware control, given current n and curve shapes:
- For objective (2) first confirming policy under shared regime, naive stop-at-confirmation already captures large incremental savings (H1 F confirms at 100k).
- For objective (1) best-at-H isolated ranking, uniform/full curves remain the honest baseline until calibration exists.

## Calibration cost vs savings
Projected multi-lineage calibration (millions of interactions) is large versus uncertain incremental savings beyond H1 shared replay. **Do not authorize large H2 calibration until the independent strategic review settles whether H2 remains in the final thesis.**

## Constraints honored
Read-only analysis; no scheduler implementation; Master Plan not rewritten; H1–H5 not assumed permanent.
