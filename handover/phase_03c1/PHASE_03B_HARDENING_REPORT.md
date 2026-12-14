# Phase 3B Hardening Report

## Review findings addressed

### Experience bank
- Arrays are write-protected (`ndarray.setflags(write=False)`).
- Scientific donor binding via `DonorProvenance` (experiment id, archive manifest SHA, source identity, scenario reservation, ingestion policy)—not path markers alone.
- Compatibility checks now include collision semantics + schema version; scientific mode requires explicit replicate allow-lists.
- Ingestion policies: `complete`, `prefix`, `stride` (default), `uniform_deterministic`—no silent earliest-only for scientific default.
- Misleading `include_incomplete_tail` removed; replaced with working `exclude_incomplete_episodes` (keeps only episodes with a terminal in the full archive).
- Duplicate archive **records** (`training_step`) rejected; content-equal transitions at different steps allowed with distinct `transition_id`s.

### Replay integration
- Done mask uses precomputed immutable `bank.dones()` indexed by sampled rows only.
- Timeout masking remains `dones * (1 - timeouts)` matching SB3 `handle_timeout_termination`.
- Unbound bank with `shared_ratio>0` raises (no silent own-only fallback).
- Condition A remains unmodified SAC (`shared_ratio=0` → `super().sample`).

### Checkpoint publication
- Atomic sidecar publish with staging dir + `shared_checkpoint_complete.json` marker.
- Incomplete publications are refused on resume.
- **Real cross-process** recovery verified (`CROSS_PROCESS_RECOVERY_VERIFICATION.json`): separate OS processes for publish / continue / continuous; `final_equal_to_continuous_worker=true`.

### Packaging
- Subsequent ZIPs must avoid duplicate entries (packer updated in Phase 3C.1 packaging).

## Remaining Phase 3B budget after hardening
See ledger; cross-process consumed additional train/recon within ceilings without reset.
