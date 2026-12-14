# RQ-0 Source and Contract Audit

Generated: 2026-12-09T00:20:49.745957+03:30
Mode: **read-only**. No executable modifications.

## Verified observations (current tree)

| Path | Role | Key symbols / lines | sha256 |
| --- | --- | --- | --- |
| `src/cardx/environment.py` | SACEnvironment.step | L50–63: sim step → optional `reward_fn` **replaces** Native → update `previous_obs` → derive truncated → optional `cardx_event_v1` | `9b887b6dda008f1f94731864201d9f769ba5432cf946b3339282fc23cf5fb702` |
| `src/cardx/safety.py` | event helpers | `clearance` L8–10; `event_before` L16–19; `observe_event` L22–29 (`unsafe_event = native_collision OR post_clearance<0`) | `075c711a485cdb565c33f86cd4cfa7e1ceff5b2d1bdfb06e12e2e03d4eb6c2f8` |
| `src/cardx/reward.py` | flat numeric ABI | `compile_numeric_reward`; `(pre_obs, action, obs)` only | `e031e5ae56f2c1d979618bd25ac07a40475486ad73d333e98be4a63e3d0e0480` |
| `src/cardx/transitions.py` | archive schema | `SCHEMA` L22–41 includes success/timeout/sim_collision/geometric_overlap/terminated/truncated/minimum_clearance | `5a035cfeb535250d3a69a3f9dcabcbe13f9e960c00832b1b41519acdd18270cf` |
| `src/cardx/recording.py` | TrainingObserver + publish | Observer L18–35 records factual flags; `publish_checkpoint` L39–53 **no** shared sidecar | `8dac2ef966e8559e55d97efb09816f5e23141597f8b0303f644d095a082013f6` |
| `src/cardx/checkpoint.py` | PilotEnvironment | L118–148 wraps SACEnvironment; save/restore pilot bundles | `8c984e14d26f586b1771467cd144c96ea7075915cfc9d00ac4f22273118d6fd2` |
| `src/cardx/learner.py` | SAC factory | no sidecar publication hook | `00d80254fabba494457f4d9658699a8ee97439d58f3e9770d6d40b093c2f6f02` |
| `src/cardx/evaluation.py` | development eval | factual outcomes / diagnostics | `e11e1006469a48a0e5d36cbb5f85b161c8960921289f3973855ad430898b747d` |
| `src/cardx/run.py` | production runner | numeric/native modes; `publish_checkpoint` | `d112a4ebf163d03c05f48de2e0d1e2c4137a11d76234390d40c9c6e31fdb13a6` |
| `src/cardx/discovery.py` | Vanilla discovery loop | separate from event-aware proposal | `e414aefe553f4e6ffeb71e9b6d0a2589d3c6853fbecea1547193a6b298b56eb2` |
| `src/cardx/experience/*` | bank/relabel/sampler/adapter/sidecar | MixedSampler; RelabelCache flat-only today; `publish_shared_sidecar` exists | see SOURCE_IDENTITIES.json |
| `scripts/run_phase3c1_pilot.py` | scientific pilot | `publish_checkpoint` only | `53098c8dec58d1c63fc9749210ed9f85eb784cbac0b45c9ed94c9866625db93e` |

## Event timing gap (verified)

In `SACEnvironment.step`:

1. `event_before` only if `observe_events` (default **False**, L34).
2. Simulator step yields Native reward/`info`.
3. If `reward_fn`: replace reward at **L57–58** — **before** `cardx_event_v1`.
4. Truncation L60 uses Native `collided`, not geometric overlap.
5. `observe_event` only if `before is not None` (L61–62).

**Smallest future change:** build canonical events from `info` + `clearance(sim)` **before** event-aware reward evaluation; reuse the same dict for recording and offline relabel.

## Archive representability (verified)

`transitions.SCHEMA` already stores proposed events (`sim_collision` ↔ native_collision). Extras in `cardx_event_v1` (`pre_clearance_m`, timeout-with-pre_*) are not archive columns.

## Preserved behaviors

- Terminal observation recorded before DummyVecEnv auto-reset (TrainingObserver).
- SB3 timeout bootstrap via terminated/truncated split.
- Native and legacy numeric modes remain separate.
