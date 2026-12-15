# Archived mapping lineage

Eight adapted `event_aware_v1` rewards (A/B/C/E, IV_A–D) mapped to `h4_modular_v1`.

Compatibility notes applied in kernels (not silent legacy-hash reinterpretation):
- `clearance_quadratic@1` zeros when `c < 0` (Reward C legacy gate).
- `legacy_absolute_alignment@1` uses absolute goal position: `dot(v,g)/(norm(g)+1e-6)` (archive-only).
- New modular identities are distinct; frozen legacy `composer_sha256` values unchanged.
