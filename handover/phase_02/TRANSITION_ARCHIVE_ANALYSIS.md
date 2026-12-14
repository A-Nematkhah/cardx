# Transition archive analysis — Phase 2A complete horizon

## Completeness
- Active training steps archived: **100000**
- Active shards: 100
- Collision semantics: crowdnav-pre-integration-v1
- Schema version: 1
- Linked checkpoint step: 100000

## Semantics
Columns retain pre/next 116-D observations, actions, executed velocity, simulator_reward, sac_reward, terminations, success/timeout, sim_collision, geometric_overlap, minimum_clearance.

## Evaluation segregation
Development evaluation transitions were not written into the training experience archive (policy-only eval).

## LaRes-relevant limitations
Experience reuse is not implemented. Archive is a single-seed Native bank through 100k. Relabel inputs exist; scientific reuse campaigns remain unauthorized.
