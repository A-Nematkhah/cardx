# Shared-engineering blockers before future H1 requalification

Status: **UNRESOLVED — do not claim resolved.**  
These do **not** block the ordinary standalone RQ-2 path.

## Mandatory blockers

1. **Shared checkpoint hash/identity binding**  
   Completeness marker must bind and validate all required artifact hashes and scientific identities (not only presence of sidecar + marker).

2. **Shared exact continuation equality**  
   Cross-process shared resume must match uninterrupted training under the deterministic CPU contract (actor/critics/targets/optimizers/entropy/replay/sim/RNG/updates/transitions/rewards). Advancement-only tests are insufficient.

3. **Shared child-process resource accounting**  
   Reconstruction and gradient-update costs incurred in child processes must be transferred into the parent/scientific ledger. Unknown consumption must be recorded conservatively or as `UNAVAILABLE`, never as silent zero.

4. **Historical incomplete 3C.1 shared checkpoints**  
   Not repaired; exact shared resume of those artifacts remains unsupported.

## Non-blocker for RQ-2

RQ-2 uses ordinary independent SAC (no donor, no `SharedReplayBuffer`, no transfer). Standalone exact-continuation (Work Package A) and standalone preflight are the relevant gates.
