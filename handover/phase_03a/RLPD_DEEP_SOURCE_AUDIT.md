# RLPD — Deep Source Audit (Phase 3A, READ-ONLY)

**Audit date:** 2026-12-08  
**CARD-X root:** `D:\Thesis\Implementation\cardx`  
**Upstream path:** `D:\Thesis\Implementation\cardx_upstream\RLPD`  
**Pinned commit (verified HEAD):** `c90fd4baf28c9c9ef40a81460a2e395092844f88`  
**License:** MIT (`LICENCE`, Copyright (c) 2022 Ilya Kostrikov, Philip J. Ball, Laura Smith)  
**Paper locally:** not in checkout; arXiv:2302.02948 / PMLR Ball et al. 2023. Audit is **source-primary**.  
**Stack:** JAX/Flax SAC + D4RL offline datasets — **not** PyTorch SB3.  
**Scope:** READ-ONLY. No implementation. No training.

---

## 1. Execution path

Primary script: `train_finetuning.py`.

1. Load D4RL (or binary) offline dataset `ds`.
2. `SACLearner.create(...)` fresh agent (`rlpd/agents/sac/sac_learner.py`).
3. Optional offline **pretrain** loop: sample only from `ds`, `agent.update(batch, utd_ratio)`.
4. Online loop: env step → insert into online `ReplayBuffer` → if past `start_training`, sample online + offline, `combine`, update.

Pixel variant: `train_finetuning_pixels.py` (same mixing idea; not primary for CARD-X vector obs).

Effective RLPD hyper-defaults via `configs/rlpd_config.py`: `num_qs=10`, `num_min_qs=2`, `critic_layer_norm=True` on top of `sac_config.py`.

---

## 2. Shared experience collection

Two disjoint sources:

| Source | Role |
| --- | --- |
| Offline `ds` (`D4RLDataset` / `BinaryDataset`) | Fixed prior dataset; sampled every update |
| Online `replay_buffer` | Transitions from current policy interacting with env |

Online insert (`train_finetuning.py` L164–173):

```text
observations, actions, rewards, masks, dones, next_observations
```

**Masking:** `mask = 0.0` on true terminal; `mask = 1.0` if timeout (`TimeLimit.truncated`) or non-terminal (L159–162) — bootstrap through timeouts.

**No reward relabeling.** Offline rewards are dataset rewards; online rewards are env rewards. AntMaze special case subtracts 1 from rewards (L135–136, L192–193).

---

## 3. Reward relabeling

**Absent.** RLPD does not recompute rewards under a new function. Reuse is **prior data with its original reward labels** mixed into online learning.

For CARD-X Shared Experience Engine (new candidate dense rewards), RLPD is **not** a relabel reference; it is a **sample-mixing / UTD** reference.

---

## 4. Replay sample selection

After `start_training` (default `1e4`) (`train_finetuning.py` L182–195):

```text
online_n  = batch_size * utd_ratio * (1 - offline_ratio)
offline_n = batch_size * utd_ratio * offline_ratio
online_batch  = replay_buffer.sample(online_n)
offline_batch = ds.sample(offline_n)
batch = combine(offline_batch, online_batch)
agent.update(batch, utd_ratio)
```

Default `offline_ratio = 0.5` → half offline, half online in the concatenated batch.

`Dataset.sample` / buffer sample: uniform index draws (`rlpd/data/dataset.py` sampling helpers; buffer wraps same pattern).

---

## 5. Combining old / new experience

`combine(one_dict, other_dict)` (`train_finetuning.py` L66–80):

- For each array key, allocate length `n_off + n_on`.
- **Interleave:** `tmp[0::2] = offline`, `tmp[1::2] = online`.
- Assumes equal lengths from the sized samples above.

Semantics: every minibatch (before UTD split) is balanced mix of prior and current data. Not “relabel old under new reward”; **literal prior experience reuse**.

Online buffer capacity = `max_steps` (L123–125). Offline dataset length fixed by D4RL.

---

## 6. Learner initialization

`SACLearner.create` (`sac_learner.py` L47–): fresh actor, ensemble critics, target critic, temperature TrainStates, Adam/optax. Optional layer-norm critics for RLPD config.

Optional offline pretrain (`pretrain_steps`, default 0) warms the **same** agent on offline data before env interaction (L128–147). That is weight pretraining, not CARD-X “new reward fresh nets”.

---

## 7. Actor / Critic transfer

**None across reward functions** (single task reward).  

Within a run: continuous online finetuning of one agent; checkpoints optional via Flax (`checkpoint_model`). No PEBBLE-style critic reset; no LaRes elite clone.

---

## 8. Optimizer / entropy transfer

N/A across candidates. Temperature is learned continuously (`update_temperature`). Optimizers live inside Flax `TrainState` and persist for the run.

Note: RLPD default `target_entropy = -action_dim / 2` (`sac_learner.py` L78–79) vs CARD-X SB3 auto ≈ `-action_dim` — different entropy targets if ever compared naively.

---

## 9. Candidate reward introduction

Not applicable. Single reward channel from env/dataset. No LLM/preference reward search.

---

## 10. Budget allocation / UTD

- `utd_ratio` flag (default 1; paper emphasizes large UTD).
- `agent.update(batch, utd_ratio)` (`sac_learner.py` L255+): splits the large batch into `utd_ratio` chunks; **one env step → `utd_ratio` critic/actor update cycles** when called once per step.
- Offline pretrain steps are pure gradient budget without env steps — must be charged separately in any CARD-X-inspired accounting.
- `offline_ratio` allocates **sample mass**, not wall-clock or env-step budget.

---

## 11. Assumptions

1. Offline dataset dynamics match the online env (D4RL finetuning setting).
2. Offline reward labels remain valid for the learning objective.
3. High UTD + large critic ensembles + layer-norm stabilize learning from mixed data.
4. Interleaved 50/50 mixing is a good default prior/current balance.
5. JAX agent API (immutable TrainState updates) — incompatible drop-in for SB3.

---

## 12. Cost measurement

- WandB logs training/eval returns and update infos.
- Optional model/buffer checkpoint pickle.
- No CARD-X-style resource ledger (RSS, disk, attempted vs committed).
- Env steps and update counts are implicit in loop indices + `utd_ratio` (must multiply carefully: one `agent.update(..., utd)` ≈ `utd_ratio` inner updates).

---

## 13. CARD-X applicability

| RLPD idea | Phase 3 relevance |
| --- | --- |
| Configurable shared/own (offline/online) sample ratio | **High** — maps to master-plan shared/own ratio (0, 0.5, …) |
| Interleaved combine of two buffers | **High** as a sampling pattern |
| Explicit UTD accounting | **High** — CARD-X must match gradient updates across arms |
| Ensemble / layer-norm SAC | **Out of scope** for first H1 (keep pinned SB3 profile) |
| Offline dataset without relabel | **Partial** — only if donor rewards already equal candidate reward; else need PEBBLE/LaRes-style relabel first |
| JAX stack | **Do not port** — reimplement mixing against SB3 |

**Proposed adaptations (design only):**

1. Implement `shared_ratio` ∈ {0.0, 0.5} sampling: with probability/fraction `r`, draw from relabeled shared bank; else from learner’s own online buffer (or construct interleaved minibatches à la `combine`).
2. Keep SB3 `gradient_steps` / train_freq matched; if shared-only offline warm-up updates are added, mirror them in Condition A or forbid them in B.
3. Do not claim RLPD reproduction; label “RLPD-inspired mixed sampling”.
4. Timeout masks: align with SB3 `handle_timeout_termination=True` already in CARD-X `explicit_sac_kwargs`.

**License posture:** MIT — conceptual reuse OK; no JAX code copy required for CARD-X SB3 adapter.

---

## 14. Line-level map

| Concern | Path | Lines (approx.) |
| --- | --- | --- |
| `offline_ratio` / UTD flags | `train_finetuning.py` | 36–53 |
| `combine` interleave | `train_finetuning.py` | 66–80 |
| Offline pretrain | `train_finetuning.py` | 128–147 |
| Online mix update | `train_finetuning.py` | 182–195 |
| Timeout mask | `train_finetuning.py` | 159–162 |
| UTD split in learner | `rlpd/agents/sac/sac_learner.py` | 255–263+ |
| RLPD net defaults | `configs/rlpd_config.py` | 4–11 |
