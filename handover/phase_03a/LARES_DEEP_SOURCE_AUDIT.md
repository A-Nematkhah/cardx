# LaRes — Deep Source Audit (Phase 3A, READ-ONLY)

**Audit date:** 2026-12-08  
**CARD-X root:** `D:\Thesis\Implementation\cardx`  
**Upstream path:** `D:\Thesis\Implementation\cardx_upstream\LaRes`  
**Pinned commit (verified HEAD):** `ba7f452b7bec472854a35329394042778a71d37f`  
**License:** MIT (`LICENSE`, Copyright (c) 2025 Pengyi Li) — copyable with attribution notice for substantial portions.  
**Paper locally:** not present in upstream checkout; NeurIPS 2025 / OpenReview linked from `README.md`. Audit is **source-primary**.  
**Scope:** READ-ONLY. No CARD-X `src` edits. No Shared Experience Engine implementation. No training.

---

## 1. Execution entry points

| Script | Role |
| --- | --- |
| `LaRes_with_init.py` | Population + fixed human/expert reward slot; shared buffer; LLM refresh; Thompson Sampling allocation; multiprocess workers |
| `LaRes_from_scratch.py` | Same architecture without human-designed reward init; slightly different prompt/relabel bookkeeping |
| `sac.py` | Custom SAC (`sac_agent`): actor, twin Q, targets, Adam opts, auto `log_alpha` |
| `replay_buffer.py` | Shared multi-reward buffer |
| `utils.py` `Worker` (~L2069+) | Per-candidate learner process: buffer sync, transfer load, updates |
| `arguments.py` | Hyperparameters (`buffer_transfer`, `LLM_freq`, `pop_size`, `elite_num`, …) |
| `reward_utils.py` | dm_control-style helpers for generated rewards (not the sharing mechanism) |

Default stack: MetaWorld + custom PyTorch SAC (not SB3). Forced CPU in both mains (`CUDA_VISIBLE_DEVICES=-1`).

---

## 2. Shared experience collection

**Mechanism:** One global `All_buffer = replay_buffer(args.buffer_size)` (`LaRes_with_init.py` ~L430).

Each environment step in `evluate(...)` (`LaRes_with_init.py` ~L45–116):

1. Actor produces action; env steps; `org_info = env._env.get_dict()`.
2. For **every** population reward function, evaluate `rf(*inputs)` from `org_info` keys.
3. Apply affine reward scaling:  
   `(rf(...)[0] - Final_reward_mu_new[i]) * Final_reward_scale[i] + Final_reward_mu_elite` (~L87).
4. Append environment/expert reward as last channel (`other_rewards.append(reward)`, ~L105).
5. `buffer.add(org_info, obs, action, other_rewards, obs_, float(done))` (~L107).

Initial fill: `sac_agent._initial_exploration_and_store` (`sac.py` ~L317–357) writes the same multi-reward tuple for `init_exploration_steps` (default `1e4`, `arguments.py` L17).

**Stored tuple:** `(org_info, obs, action, reward_list, obs_, done)` — factual dynamics + **vector of rewards**, not a single scalar.

**Assumptions:**

- Reward functions are pure functions of `org_info` fields available at the transition.
- All population members share the **same dynamics** and can reuse each other’s `(s,a,s')`.
- `org_info` must remain available for later relabel (kept in buffer storage).

---

## 3. Reward relabeling

Triggered when `global_timesteps - previous_LLM >= LLM_freq` (`LaRes_with_init.py` ~L470).

Pipeline (~L582–670):

1. Rank individuals by success (else return); keep `elite_num` elites.
2. LLM generates replacements for **non-elites** only.
3. For each stored transition, recompute rewards for non-elites from `org_info`; elites keep prior channel values.
4. Compute per-individual mean/std; set  
   `Final_reward_scale[i] = best_reward_std / new_std_dev`  
   and shift means toward elite mean (`Final_reward_mu_elite`).
5. Elites forced to scale `1.0` and elite mean (~L635–637).
6. Rewrite `All_buffer.storge[data_index]` with new `other_rewards`.

**`buffer_transfer` flag** (`arguments.py` L50; refresh ~L643–666):

- `0` (default in README examples): recompute non-elite rewards with scaling.
- `1`: copy **best individual’s reward channel** into all channels (reward identity collapse, not true per-function relabel).

Worker-side mirror: when `update_model_flag` and worker not elite, overwrite local buffer rewards from `reward_list` (`utils.py` ~L2144–2151).

**Not present:** on-sample lazy relabel; reward version hashes; immutable transition IDs.

---

## 4. Replay sample selection

`replay_buffer.sample(batch_size, index)` (`replay_buffer.py` L39–42):

- Uniform `random.randint` over current storage length.
- Encodes **only** `reward_list[index]` for that learner (`_encode_sample` L33).

Optional (mostly unused in active `_update_newtork` path): `sample_with_elite` mixes own and elite rewards with `dynamic_weight` (L44–59). Active update path comments out elite mixing (`sac.py` ~L418–421) and uses plain `sample(..., agent_index)`.

**No** separate offline/online mix. **No** prioritized replay. Shared/own ratio is implicit: 100% of shared bank, channel-selected by agent index.

---

## 5. Combining old / new experience

- Circular overwrite when `next_idx` wraps (`replay_buffer.py` L12–19).
- After LLM refresh, **in-place mutation** of reward vectors; `(obs, action, obs_, done, org_info)` retained.
- New rollouts append continuously; workers also `All_buffer.add(*data)` for `added_data` (`utils.py` ~L2155–2156).
- Capacity default `1e6` (`arguments.py` L19).

There is no frozen donor snapshot: the bank is a live, mutable population buffer.

---

## 6. Learner initialization

Each population member and the RL trainer is a fresh `sac_agent(...)` (`LaRes_with_init.py` ~L394–418):

- Actor: `tanh_gaussian_actor`
- Critics: `qf1`, `qf2` + deep-copied targets
- Optimizers: Adam on actor / q1 / q2 / `log_alpha`
- `log_alpha = zeros(1)` (`sac.py` L163)
- `target_entropy = -action_dim` (L160)

Workers construct **another** independent `sac_agent` inside the process (`utils.py` L2083).

---

## 7. Actor / Critic transfer

On LLM refresh, elite/best networks are saved (`LaRes_with_init.py` ~L674–682):

- `best_actor_net.pth`, `best_qf1/2.pth`, `best_target_qf1/2.pth`
- `best_actor_optim.pth`, `best_qf1/2_optim.pth`
- `best_log_alpha` cloned from best individual

Non-elite workers then load **full** actor + critics + targets + optimizers + `log_alpha` (`utils.py` ~L2115–2135). Elites keep their own parameters (`constraint_kl=False`, L2138–2141).

Additional **L2 parameter distance** penalty toward elite nets when `constraint_kl` is True (`sac.py` `_update_newtork` L439–488). Hard-coded quirk: `if self.p_id != 5` before enabling KL (`utils.py` L2120) — population-size-sensitive bug/assumption.

**Interpretation for CARD-X:** LaRes conflates (1) shared/relabeled data and (2) **full actor–critic–optimizer–entropy transfer** after reward change. These must be separated experimentally.

---

## 8. Optimizer / entropy transfer

| State | Transferred on non-elite refresh? |
| --- | --- |
| Actor Adam state | Yes (`best_actor_optim.pth`) |
| Critic Adam states | Yes |
| `log_alpha` | Yes (`best_log_alpha`) |
| `alpha_optim` | **Not** explicitly saved/loaded in the refresh block |

Entropy temperature is therefore partially transferred (value yes, optimizer momentum for alpha unclear/incomplete).

---

## 9. Candidate reward introduction

1. Initial LLM batch: `get_reward_functions(..., real_num=pop_size)` (`LaRes_with_init.py` ~L423).
2. Periodic refresh every `LLM_freq` env steps (README examples: `200000`).
3. Elites retained; non-elites replaced with new LLM code (~L561–571).
4. Failed/NaN reward or policy → `Nan_Net`; Thompson Sampling masks those arms (~L321–328).

Reward code is `exec`’d after sandbox subprocess `"Success!"` filter — not CARD-X’s numeric AST subset.

---

## 10. Budget allocation

**Outer:** total env steps `total_timesteps` (default `1e7` in argparse; README runs use `1e6`).

**Inner interaction (Thompson Sampling):**

- `ThompsonSampling.select_arm` samples Beta posteriors from sliding success/failure windows (`LaRes_with_init.py` ~L310–343, L707+).
- Loop attempts up to `pop_size` distinct EA arms per outer iteration, then **always** runs the RL trainer episode (~L735).
- `Inter_Loop_freq`: resets TS counters (~L692–698).
- Updates per collected steps: worker trains `train_num = total_ep_reward` gradient steps (one update per env step collected in that round) (`utils.py` L2168–2172).

This is **adaptive multi-arm interaction allocation**, not CARD-X Phase 3’s fixed matched-budget H1 design. Defer to Phase 5 comparator work; do not port multiprocess TS into Phase 3.

---

## 11. Assumptions (explicit from code)

1. Dense rewards recomputable from MetaWorld `get_dict()` fields.
2. Simultaneous multi-policy data collection into one buffer is valid.
3. Reward scale matching (std alignment to elite) is required for stable transfer after relabel.
4. Multiprocess shared-parameter handoff via files + `Manager.dict` is acceptable.
5. Success binary feedback is a reliable TS signal (`reward > 0.5` in `TS.update`).
6. Custom SAC (not SB3) with UTD ≈ 1 relative to collected steps in the worker loop.

---

## 12. Cost measurement (as implemented)

Logged / timed:

- WandB: rewards, success, Q/actor/alpha losses, selected ratios, scale stats, LLM generate count (`LaRes_with_init.py` throughout).
- Per-update micro-timings inside `_update_newtork` (`sac.py` L417–506).
- Wall snippets around buffer save / train (`print("Avg train time ", ...)` ~L819).
- LLM token counts in `get_LLM_reward_function` (~L119–164).

**Missing vs CARD-X ledger needs:** process RSS, disk bytes, attempted vs committed env steps, deterministic resource ledger, matched control of donor cost. Token usage is printed but not a formal budget gate.

---

## 13. CARD-X applicability

| LaRes idea | CARD-X Phase 3 use |
| --- | --- |
| Factual `(s,a,s')` + multi-reward / relabel | **Yes** — closest inspiration for Shared Experience Engine |
| Keep `org_info` / sufficient reward inputs | **Yes** — maps to transition archive + `RewardSpec` |
| Reward std/mean rescaling on change | **Optional later** — confounding for first H1 test; master plan prefers raw deterministic relabel |
| Full actor/critic/optim transfer | **No for first experiment** — Condition D later; master plan: fresh nets per new reward |
| Thompson Sampling / multi-process pop | **No** — Phase 5+; violates serial SB3 pilot |
| LLM `exec` reward generation | **Out of Phase 3** — Phase 2B/6+; CARD-X uses numeric compile |
| Custom SAC buffer API | **Adapt conceptually** — implement against SB3 ReplayBuffer / adapter, do not import LaRes |

**Proposed CARD-X adaptations (design only):**

1. Bank of immutable factual transitions (CARD-X shards already closer than LaRes mutable list).
2. On-sample or cached relabel keyed by `(transition_id, reward_sha)` — prefer over in-place mutation.
3. Fresh SB3 SAC per candidate reward (Condition B), matched env steps and `_n_updates`.
4. Record LaRes as **close comparator narrative**, not bit-identical reproduction (different learner, env, allocation).

**License posture:** MIT — independent reimplementation preferred; if any substantial snippet is ever copied, retain copyright notice. No unresolved-license content identified at repo root.

---

## 14. Line-level map (high value)

| Concern | Path | Lines (approx.) |
| --- | --- | --- |
| Multi-reward store | `replay_buffer.py` | 12–19, 26–42 |
| Collect + scale | `LaRes_with_init.py` | 45–116 |
| Relabel + scale refresh | `LaRes_with_init.py` | 582–670 |
| Save transfer artifacts | `LaRes_with_init.py` | 674–687 |
| Load transfer + relabel worker | `utils.py` | 2115–2172 |
| Sample by reward index | `replay_buffer.py` | 39–42 |
| SAC update | `sac.py` | 414–506 |
| Init explore store | `sac.py` | 317–357 |
