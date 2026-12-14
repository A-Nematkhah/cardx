# Shared Experience — Minimal Adaptation Design (Phase 3A)

**Status:** Design only. **Not authorized to implement** (`phase_3_implementation: NOT_AUTHORIZED`).  
**Upstream audits:** `LARES_DEEP_SOURCE_AUDIT.md`, `PEBBLE_DEEP_SOURCE_AUDIT.md`, `RLPD_DEEP_SOURCE_AUDIT.md`.  
**Authority:** `MASTER_IMPLEMENTATION_PLAN.md` §8; live `PROJECT_STATE.json` (`phase_3a_upstream_audit: AUTHORIZED`).

---

## 1. Goal (H1 only)

At matched **fresh env steps** and **gradient updates**, test whether **relabeled compatible factual experience** improves sample efficiency / time-to-quality without adverse safety vs independent learning.

Do **not** combine with LLM reward search, Thompson Sampling, or progressive schedulers in the first experiment.

---

## 2. CARD-X SB3 compatibility notes (read-only)

| Module | Relevant facts for adaptation |
| --- | --- |
| `src/cardx/learner.py` | Pinned `explicit-sb3-2.9` SAC: buffer 1e6, batch 256, `train_freq=(1,step)`, `gradient_steps=1`, `ent_coef="auto"`, `handle_timeout_termination=True`, Adam, net `[256,256]`. New reward learners should reuse this profile unless a versioned contract change is approved. |
| `src/cardx/transitions.py` | Append-only shards with `pre_obs`, `action`, `next_obs`, `sac_reward`, `terminated`/`truncated`/`timeout`, safety fields. `relabel_shards` already recomputes numeric rewards offline from `(pre_obs, action, next_obs)` via `compile_numeric_reward` — **archive-side** relabel exists; **learner replay injection does not**. |
| `src/cardx/reward.py` | Deterministic numeric subset `compute_dense_reward(action, obs)` (+ optional `self`/`pre_obs`). Stateful Native potential may **not** be reconstructible from an isolated transition — gate with `RewardSpec` / proof before bank reuse. |
| `src/cardx/checkpoint.py` | Exact CPU checkpoint includes `replay.pkl.gz`, RNG, env action prefix. Identity binds reward SHA. Same-reward resume ≠ new-reward learner. |
| `src/cardx/recording.py` | TrainingObserver writes factual rows aligned to `model.num_timesteps`. Donor banks should come from this archive (or equivalent), not eval panels. |

**Adapter implication:** Prefer injecting relabeled samples into a **fresh** SB3 `ReplayBuffer` (or a thin wrapper preserving timeout masks) over mutating a live checkpoint replay in place. Ratio `shared=0` must reproduce ordinary SAC under matched seeds/config.

---

## 3. Experimental conditions

| ID | Data | Networks on candidate reward | Intent |
| --- | --- | --- | --- |
| **A** Scratch | Own online replay only | Fresh actor, critic, targets, optimizers, entropy | Control / independent SAC |
| **B** Shared+relabel | Own online + relabeled donor bank at fixed ratio | **Fresh** everything (same as A) | Isolate **data reuse** (H1) |
| **C** Shared+actor | Same data as B | Keep/transfer **actor** (optionally PEBBLE-like critic reset) | Transfer confound — later |
| **D** Full AC transfer | Same data as B | LaRes-like actor+critic(+opt/entropy) init from donor | Transfer confound — later |

Master plan §8 already mandates fresh nets per new reward and says do not start actor/critic transfer automatically → **first Phase 3 experiment = A vs B only**.

---

## 4. Recommended first experiment: A vs B

### Why B before C/D

1. **LaRes** always couples relabel with elite weight transfer — cannot attribute gains to data alone.
2. **PEBBLE** keeps actor across a reward-model jump after unsupervised pretrain — different setting than CARD-X candidate rewards; still confounds reuse with actor prior.
3. **RLPD** motivates **ratio mixing** and UTD matching without requiring weight transfer.
4. Plan H1 falsifier explicitly warns against benefits that come only from uncounted donor experience or free offline updates — B can match updates if designed carefully; C/D add extra degrees of freedom.

### Protocol sketch (proposal-level)

- **Rewards:** 2–3 fixed numeric rewards that pass deterministic relabel from archived fields (no Native-potential-only rewards unless proven).
- **Donor:** Collect once per replicate under an authorized policy/reward (or reuse Phase 2 Native archive **only** where reward inputs suffice and contract allows). Charge donor env steps in the ledger.
- **Arms:** A and B, matched seeds, identical SAC profile, identical fresh-env horizon (e.g. exploratory 10k if informative; else authorized larger H).
- **Ratio:** B uses `shared_ratio ∈ {0.5}` primary; `0.0` sanity = A. Optional `0.25` only after approval.
- **Updates:** Equal `_n_updates` / gradient_steps accounting. **No** PEBBLE-style free `reset_update` burst unless mirrored in A.
- **Relabel:** Deterministic; bit-check float32 parity for identical reward source vs stored `sac_reward` where applicable (`transitions.relabel_shards` pattern).
- **Eval:** Same development panels; no held-out final panel.

### Minimal software surface (when implementation is later authorized)

Conceptual modules (names from master plan): `experience/bank.py`, `experience/relabel.py`, `experience/sampler.py` + SB3 replay adapter. Independent CARD-X code; **no** runtime import of `cardx_upstream`; MIT attribution only if substantial text is copied (prefer none).

---

## 5. Mapping upstream → CARD-X behavior

| Concern | LaRes | PEBBLE | RLPD | CARD-X A/B design |
| --- | --- | --- | --- | --- |
| Shared collection | Multi-policy one buffer | Single buffer over time | Offline + online | Frozen donor bank + own online |
| Relabel | Multi-channel + std scale | In-place `r_hat` | None | Deterministic numeric on factual fields; **no** silent std rescaling in v1 |
| Sample mix | Channel index only | Uniform | `offline_ratio` interleave | Configurable shared/own ratio |
| Init | Fresh then transfer | Fresh; later reset critic | Fresh | Always fresh for A and B |
| Transfer | Full AC+opt+α | Keep actor | N/A | Deferred to C/D |
| Allocation | Thompson Sampling | Fixed feedback schedule | Fixed ratio + UTD | Fixed matched budgets |

---

## 6. Assumptions to enforce

1. Donor transitions are **factual** and dynamics-compatible (same env contract / observation schema).
2. Candidate reward is a deterministic function of recorded inputs; missing state ⇒ **exclude**, never invent.
3. No cross-replicate leakage; bank scoped per independent replicate.
4. Eval / held-out data never enters the bank.
5. Timeout vs termination preserved when building SB3 transitions.
6. Identity / reward SHA invalidates caches on reward change.

---

## 7. Cost measurement (required)

Charge and report separately:

- Donor collection env steps (attempted vs committed).
- Fresh training env steps per arm.
- Gradient updates / `_n_updates`.
- Relabel wall time and cache hits.
- Checkpoint I/O, peak RSS, disk.
- End-to-end wall time on same host.

Do not attribute savings to B without full accounting. Do not add unlike units.

---

## 8. Explicit non-goals for first experiment

- Multiprocess population learners (LaRes Worker).
- Reward std matching / elite mean shift.
- Preference reward models.
- JAX/RLPD ensembles or layer-norm critics.
- Actor or critic warm-start (C/D).
- LLM candidate generation.
- Phase 5 bandit allocation.

---

## 9. Decision rule (exploratory)

- **Engineering GO:** parity tests pass; ratio 0 matches SAC; ledger complete.
- **Scientific interest:** matched A/B shows reuse benefit without safety regression on development panels → consider confirmatory seeds, then optionally C.
- **Stop / narrow:** reuse hurts safety or wall-time after correct accounting → try smaller ratio or disable sharing; do **not** “fix” with C/D transfer.
