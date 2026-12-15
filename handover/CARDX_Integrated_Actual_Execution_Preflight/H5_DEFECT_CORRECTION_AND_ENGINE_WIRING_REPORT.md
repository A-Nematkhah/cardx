# H5 defect correction and actual engine wiring

## Accepted prior work
- Canonical child identity correction retained.
- Structural evidence validation retained.
- Prior package labeled PARTIAL / NO_GO pending actual engine wiring.

## Corrections in this package
1. TrustedEvidenceStore independently resolves checkpoint, evaluation, settlement, scenario registry, and review boundaries. Caller hashes alone cannot mint operational evidence.
2. bind_two_looks cannot create EVIDENCE_OPERATIONAL. Engineering fixtures are a distinct class and never authorize operational refinement or policy release.
3. DurableRefinementLedger persists claims under the execution owner root (cross-process duplicate rejection, idempotent in-flight resume).
4. Generation authorization is a sealed external document verified for generation_id, slots, parent, review boundary, and optional child identity — not a second resource authority.
5. SHARED_THIN_3_V1 implemented in the H2 OfflineScheduler (3→2→≤1). SHARED_THIN_3_SMOKE_V1 uses 500/1000/2000 milestones without mutating production GRID/BLOCK/H.
6. IntegratedExecutionOwner is the actual offline decision owner (H4 admit/seal → H2 thin → verification → optional H5).
7. Illustrative pipeline cases A–I retained but labeled ILLUSTRATIVE_CONTRACT_ONLY.

## Frozen H5 scope
- Only ADD progress_clip@1 (clip_m=0.25, weight=2.0)
- Thresholds unchanged; retrospective 8/3/1 preserved
- No child training; no causal claims; no H3
