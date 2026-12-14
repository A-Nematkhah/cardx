# Unified Checkpoint Publication Design (Proposal)

Generated: 2026-12-09T00:20:49.745957+03:30
Do not repair historical incomplete 3C.1 shared checkpoints.

## Gap

`recording.publish_checkpoint` does not call `publish_shared_sidecar`. Pilot/production shared runs can eval from `model.zip` but cannot exact-continue shared state.

## Proposed shared transaction

1. pending json with mode/abi/reward/bank digests  
2. `save_checkpoint`  
3. if shared: sidecar + sha256 + complete marker  
4. verify all artifacts  
5. update `checkpoint_link` only after success  
6. clear pending  

Ordinary Native/Vanilla skip shared artifacts. Recovery must reject incomplete shared pubs. Future RQ-1 tests: production runner + interruption + real cross-process continuation (**not executed now**).
