# Minimal file-level implementation

Proposed new package `src/cardx/h4/` (not present in inspected tree):
- `contracts.py`: ModularRewardSpec, TermSpec, frozen registry manifest, strict parse/canonical bytes, digest, error codes. Use existing file/identity helpers where suitable, pin full executable semantics.
- `components.py`: trusted kernels and named factual feature extraction, metadata; no simulator import. Registry versioned JSON plus code hash. Exact scalar legacy reproductions; avoid using historical absolute alignment in generated proposals.
- `composer.py`: event-aware callable and telemetry, ordered float64 computation + scalar conversion. Optional vectorized batch only if exact float32 parity proven; expose unweighted term values for cache. Reuse fixed_task_reward rather than redefining terminal logic.
- `generation.py`: strict structured three-slot parser, deterministic admission/repair status; reuse client without new API calls. Keep mock path separate.
- optional `cache.py`: only after actual benchmark supports it, bounded column store; existing total label cache default.
- `configs/h4_offline_v01.json`, proposed `tests/test_h4_contracts.py`, `test_h4_parity.py`, `test_h4_identity_restore.py`, `test_h4_mock_generation.py`, `test_h4_telemetry.py`.

Modify narrow actual paths in H1_H2_INTEGRATION_CONTRACT.md only as required. Add explicit modular artifact reference to execution RewardSpec/restore. Do not add a competing execution engine, new H2 policies, new optimizer or new simulator. Preserve existing legacy tests, versioned artifacts and H2/H3 governance. Work in separate branch/snapshot with actual uncommitted changes accounted for. No merge or remote push without researcher request. First offline adapter should be fail-closed in live path: no live use until new authorization. Report file-level diff and test results. Actual class and function signatures should follow existing contracts, not assumed static names where uninspected.
