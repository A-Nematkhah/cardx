# Event-Aware Reward Contract Proposal

Generated: 2026-12-09T00:07:49.317147+03:30
Status: **PROPOSAL ONLY**.

## Existing flat-observation numeric ABI

compute_dense_reward(self, action, obs) / compiled (pre_obs, action, obs) -> scalar.
Cannot see success, 	imeout, 	erminated, 	runcated, sim_collision unless proxied via obs geometry.

## Proposed event-aware ABI (minimal)

`	ext
compute_reward(pre_obs, action, next_obs, events) -> float | (float, components)
events: success, native_collision, geometric_overlap, terminated, truncated, timeout,
        minimum_clearance (optional duplicate of obs[7] for clarity)
`

### Recorder fields

Already recorded in 	ransitions.SCHEMA: success, timeout, sim_collision, geometric_overlap, terminated, truncated, minimum_clearance, pre_obs, action, next_obs, executed_velocity, simulator_reward, sac_reward.

### Required changes (future, not now)

- Compiler/AST whitelist for event-aware signature.
- Online env path: pass factual events after step (from info / cardx_event_v1) into reward.
- Offline relabel: reconstruct from archive columns with **exact parity** tests.
- SharedReplayBuffer / RelabelCache: key must include event-aware reward identity; bank transitions already contain events → compatible if relabel uses them.
- Checkpoint: reward source digest already in identity; new ABI version field needed.
- Privileged-info risk: events are factual outcomes of the transition, not future leakage, if limited to current step’s realized flags.
- Native reconstruction: **cannot** claim event-aware rewrite equals stateful Native potential without the live potential state — keep Native non-relabelable reference.

## Non-goals

- Do not alter simulator dynamics or termination semantics.
- Do not approximate Native and label it Native.
