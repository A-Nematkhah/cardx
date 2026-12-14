# PEBBLE (via BPref) — Deep Source Audit (Phase 3A, READ-ONLY)

**Audit date:** 2026-12-08  
**CARD-X root:** `D:\Thesis\Implementation\cardx`  
**Upstream path:** `D:\Thesis\Implementation\cardx_upstream\BPref`  
**Pinned commit (verified HEAD):** `f3ece2ecf04b5d11b276d9bbb19b8004c29429d1`  
**Method entry:** `train_PEBBLE.py` (PEBBLE algorithm shipped inside B-Pref benchmark)  
**License:** MIT (`LICENSE`, Copyright (c) 2021 rll-research). Nested env packages under `custom_dmc2gym/`, `custom_dmcontrol/` have additional notices — **do not copy nested trees**; PEBBLE core files audited here are under root MIT.  
**Paper locally:** not in checkout; PEBBLE arXiv:2106.05091 / B-Pref arXiv:2111.03026. Audit is **source-primary**.  
**Scope:** READ-ONLY. No implementation. No training.

---

## 1. Execution path

1. Hydra config: `config/train_PEBBLE.yaml` (+ `config/agent/sac.yaml`).
2. `train_PEBBLE.py` builds env, `ReplayBuffer`, preference `RewardModel`, SAC `agent`.
3. Main loop `Workspace.run` (`train_PEBBLE.py` ~L168–317):
   - seed random actions (`num_seed_steps`)
   - unsupervised exploration with state-entropy critic target (`num_unsup_steps`)
   - first preference reward fit → **buffer relabel** → **critic reset** → burst updates
   - online PEBBLE: periodic feedback + relabel; SAC updates with predicted rewards

Agent implementation: `agent/sac.py` (custom SAC, **not** the vendored `stable_baselines3/` tree used by PrefPPO paths).

---

## 2. Shared experience collection

**Single-agent** replay, not multi-policy sharing like LaRes.

On each step (`train_PEBBLE.py` ~L293–309):

- Env returns true `reward` (teacher/task).
- Predicted `reward_hat = reward_model.r_hat(concat(obs, action))`.
- Preference dataset: `reward_model.add_data(obs, action, reward, done)` (true reward for labeling).
- Replay: `replay_buffer.add(obs, action, reward_hat, next_obs, done, done_no_max)`.

**Timeout handling:** `done_no_max = 0` if episode hit max length, else `done` (~L297–298) — infinite-bootstrap style; stored as `not_dones` / `not_dones_no_max` (`replay_buffer.py` L29–35).

Capacity: `replay_buffer_capacity = num_train_steps` (yaml L33–34), default train horizon `1e6`.

---

## 3. Reward relabeling

`ReplayBuffer.relabel_with_predictor(predictor)` (`replay_buffer.py` L70–87):

- Iterates buffer prefix `[0, idx)` in batches of 200.
- `inputs = concat(obses, actions)`; `pred_reward = predictor.r_hat_batch(inputs)`.
- **In-place overwrite** of `self.rewards[...]`.

Called:

1. After first `learn_reward` at end of unsupervised phase (`train_PEBBLE.py` L244–245).
2. After every subsequent feedback batch when `interact_count == num_interact` (L282–283).

**Assumptions:**

- Reward is a function of `(obs, action)` only (no next-obs / potential / latent history in `r_hat`).
- Entire buffer rewards become consistent with the **current** predictor after each update.
- Relabel covers only `idx` prefix; if `full` and wrapped, **indices beyond current `idx` after wrap are not clearly relabeled** — potential bug/limitation when buffer is full (`relabel` uses `self.idx`, not `capacity` when `full`).

---

## 4. Replay sample selection

`sample(batch_size)` (`replay_buffer.py` L89–103): uniform `np.random.randint` over `capacity if full else idx`.

`sample_state_ent` additionally returns `full_obs` for k-NN state entropy during unsupervised phase (L105–125).

**No** offline/online split. **No** shared/own ratio. Experience is “shared across time” within one agent via relabel, not across candidates.

---

## 5. Combining old / new experience

- Circular buffer overwrite (`idx % capacity`).
- After predictor update, **old transitions keep (s,a,s',done)**; rewards rewritten.
- New transitions insert with current `reward_hat` immediately.
- No separate donor bank; history = online buffer.

---

## 6. Learner initialization

Hydra-instantiated SAC (`agent/sac.py` L32–86):

- Fresh actor + twin critic + critic target (target ← critic copy).
- `log_alpha = log(init_temperature)`; Adam for actor, critic, alpha.
- `target_entropy = -action_dim`.

Unsupervised phase trains with **state-entropy** rewards via `update_state_ent` (`train_PEBBLE.py` L289–291; `agent/sac.py` L159+), not task reward.

---

## 7. Actor / Critic transfer

At first reward introduction (`train_PEBBLE.py` L247–254):

```text
reset_critic() → update_after_reset(..., gradient_update=reset_update, policy_update=True)
```

`reset_critic` (`agent/sac.py` L89–97): **re-instantiates critic + critic_target + critic_optimizer** from config. Actor and `log_alpha` **kept**.

`reset_actor` exists (L99–113) but is **not** called in the PEBBLE train loop audited here.

Later preference updates: relabel only; **no** critic reset on every feedback (L282–286).

**CARD-X mapping:** PEBBLE’s closest “transfer” policy is **retain actor, reset critic once** after unsupervised→preference transition — not full LaRes-style clone, and not “fresh everything”.

---

## 8. Optimizer / entropy transfer

| Component | After first reward learn |
| --- | --- |
| Actor weights | Kept |
| Actor optimizer | Kept |
| Critic weights | Re-init |
| Critic optimizer | Re-init |
| `log_alpha` / alpha optimizer | Kept |
| Critic target | Re-init to new critic |

Burst of `reset_update` gradient steps (yaml default **100**) with `policy_update=True` after reset — **extra offline updates** on relabeled buffer before continuing env interaction. Must be cost-accounted if ever compared.

---

## 9. Candidate reward introduction

Preference reward model (`reward_model.py`, used via `learn_reward`):

- Collects segments; queries teacher (scripted preference over true returns).
- Sampling modes: uniform / disagreement / entropy / k-center variants (`train_PEBBLE.py` L127–148).
- Trains until accuracy > 0.97 or `reward_update` epochs (default 200).

This is **learned preference reward**, not LLM code reward. For CARD-X Phase 3, the transferable idea is **relabel buffer when reward function changes**, not the preference teacher itself.

Defaults (`train_PEBBLE.yaml`): `num_seed_steps=1000`, `num_unsup_steps=5000`, `num_interact=5000`, `max_feedback=1400`, `reset_update=100`.

---

## 10. Budget allocation

Fixed schedules, not bandit allocation:

- Seed / unsup / interact intervals from config.
- `max_feedback` caps preference queries.
- `reward_schedule` optionally scales query batch size over training (L226–234, L263–271).
- Online SAC: `agent.update(..., gradient_update=1)` per env step after unsup (L286) — UTD ≈ 1 unless config `gradient_update` differs at call sites.

No Thompson Sampling; no multi-candidate compute sharing.

---

## 11. Assumptions

1. `(obs, action)` sufficient for reward prediction.
2. Preference labels approximate true task ranking.
3. Unsupervised pretraining actor is a useful prior when task reward appears.
4. Critic must be reset when reward semantics jump after unsupervised phase; actor may stay.
5. In-place reward overwrite is enough for off-policy SAC consistency.
6. Timeout vs termination distinguished via `done_no_max`.

---

## 12. Cost measurement

- Logger: episode reward, true reward, feedback counts, duration (`train_PEBBLE.py` L182–195).
- WandB/TB via project logger.
- No formal RSS / disk / donor-env accounting.
- Preference query count is first-class (`total_feedback`, `labeled_feedback`).

---

## 13. CARD-X applicability

| PEBBLE idea | Phase 3 relevance |
| --- | --- |
| Relabel entire replay when reward model updates | **High** — core reuse pattern |
| Distinguish timeout bootstrap flags | **High** — SB3 `handle_timeout_termination` analogue |
| Critic reset + keep actor | **Medium** — Condition C-ish; **defer**; master plan wants fresh nets for new reward |
| Unsupervised entropy pretrain | **Low** for Phase 3 H1 |
| Preference / human feedback loop | **Out of scope** for Shared Experience Engine pilot |
| Vendored old SB3 under `stable_baselines3/` | **Do not import** — CARD-X uses pinned SB3 2.9.0 |

**Proposed adaptations (design only):**

1. Treat PEBBLE as the cleanest **relabel-in-buffer** reference for a **single** reward change event.
2. For CARD-X Condition B: relabel shared factual bank into a **fresh** SB3 SAC (stronger isolation than PEBBLE’s keep-actor).
3. If a later Condition C is authorized: PEBBLE-style keep-actor/reset-critic is a better first transfer probe than LaRes full transfer.
4. Match any `update_after_reset`-style offline burst explicitly in the control arm’s update budget.

**License posture:** Root MIT OK for conceptual reuse. Do not copy nested custom_dm* trees or the vendored SB3 without separate review. Prefer independent SB3 adapter code in CARD-X.

---

## 14. Line-level map

| Concern | Path | Lines (approx.) |
| --- | --- | --- |
| Relabel | `replay_buffer.py` | 70–87 |
| Sample | `replay_buffer.py` | 89–103 |
| First reward + reset | `train_PEBBLE.py` | 224–257 |
| Periodic relabel | `train_PEBBLE.py` | 258–286 |
| Insert reward_hat | `train_PEBBLE.py` | 293–309 |
| `reset_critic` / `reset_actor` | `agent/sac.py` | 89–113 |
| `update_after_reset` | `agent/sac.py` | 277–295 |
| Defaults | `config/train_PEBBLE.yaml` | 10–17 |
