# CARD-X Replay Contract (Phase 3B)

**Status:** Binding for Shared Experience Engine v1.  
**Authority:** Phase 3B authorization; design from `handover/phase_03a/SHARED_EXPERIENCE_ADAPTATION_DESIGN.md`.

---

## 1. Identities

| Identity | Definition |
| --- | --- |
| **RewardSpec** | `reward_id`, UTF-8 `source`, `source_sha256`, `family`, `relabelable`, `required_fields` |
| **Transition identity** | `bank_id:index:fingerprint16` where fingerprint hashes `(pre_obs, action, next_obs, terminated, truncated, timeout)` |
| **Reward identity** | SHA-256 of reward source bytes (UTF-8) |
| **Environment identity** | `env_contract` string, default `crowdnav-h10-obs116-act2` |
| **Bank identity** | `BankIdentity` including donor archive path + manifest digest, replicate_id, partition, content_digest |
| **Independent replicate** | `replicate_id` string; cross-replicate sampling rejected unless explicitly allow-listed |

---

## 2. Transition kinds (must not be conflated)

| Kind | Meaning |
| --- | --- |
| Factual archived transition | Append-only shard row from `cardx.transitions` (training only) |
| Online SB3 ReplayBuffer transition | Live learner buffer (`observations`, `actions`, `next_observations`, `rewards`, `dones`, `timeouts`) |
| Original simulator reward | `simulator_reward` / ground-truth env reward at collection time |
| Original SAC reward | `sac_reward` under the **donor** reward at collection |
| Relabeled reward | Deterministic `float32` from `compile_numeric_reward` on factual `(pre_obs, action, next_obs)` under **consumer** RewardSpec |

Donor bank stores factual arrays + original rewards for provenance. Consumer training uses relabeled values only for shared samples. Online own samples keep whatever the live env returns under the consumer reward.

---

## 3. Observation / action representation

- Observation: flat `float32[116]` (CARD-X H10 contract).
- Action stored in archive / bank: executed policy action as recorded (`float32[2]`).
- SB3 buffer action scale: same as live env action space (no extra rescale in adapter).
- Executed velocity is provenance-only; not required for numeric relabel in v1.

---

## 4. Termination, truncation, timeout

| Archive field | SB3 mapping |
| --- | --- |
| `terminated \| truncated` | `dones` |
| `timeout` | `timeouts` |
| TD done mask | `dones * (1 - timeouts)` when `handle_timeout_termination=True` (pinned SAC profile) |

Terminal observation: bank uses `next_obs` as recorded by `TrainingObserver` (reward-view before DummyVecEnv auto-reset replacement). Adapter must not invent terminal obs.

Incomplete episodes: trailing open-episode rows are factual and may be ingested; they are not silently dropped.

---

## 5. Relabel rules

1. Reject if `RewardSpec.relabelable is False` (includes Native reference).
2. Reject missing required fields (especially `pre_obs` when reward reads previous obs).
3. Reject non-finite scalars / components.
4. Cache key = `(transition_id, reward_sha256)`; changing reward identity invalidates cache.
5. Do **not** mutate donor bank arrays when introducing a new reward.
6. No LaRes std matching / mean shifting in Phase 3B.

---

## 6. Sampling

- `shared_ratio=0.0`: call ordinary `ReplayBuffer.sample` (zero-ratio regression target).
- `shared_ratio=0.5`: target half shared / half own per batch once both sources are available (`round(batch * ratio)` shared).
- If shared unavailable: fall back to own; record `fallback_own_samples`.
- If own empty but shared available (pre-warmup edge): fall back to shared; record event (should be rare after `learning_starts`).
- Record **actual** proportions in `SamplerStats` / `last_batch_meta`, not only configured ratio.
- Sampler RNG is independent state restored via adapter sidecar.

---

## 7. Checkpoint compatibility

| Artifact | Role |
| --- | --- |
| Existing `model.zip` / `replay.pkl.gz` / `state.pkl` | Unchanged pilot checkpoint (SCHEMA_VERSION=2) |
| Optional `shared_experience.pkl` + `.sha256` | Adapter RNG, cache, bank/reward identities |

- Donor bank arrays are **not** pickled inside `replay.pkl.gz` (`SharedReplayBuffer.__getstate__` clears `shared_bank`). Restore path: `restore_checkpoint` → `rebind_donor` → `restore_shared_sidecar`.
- Sidecar SHA-256 is mandatory; trailing-byte pickle corruption must not be accepted.
- If `shared_ratio>0` and bank is unbound, `sample()` **raises** (no silent own-only fallback).
- Old checkpoints without sidecar remain readable for ordinary SAC.
- Restore with sharing enabled **requires** matching bank `content_digest` and reward SHA; mismatch → reject.
- Do not silently convert old checkpoints into shared format.

---

## 8. Resource accounting

All CrowdNav `reset`/`step` during tests and smoke count toward Phase 3B journal buckets:

- `train_probe`, `development` (0 authorized for 3B smoke), `reconstruction`

Archive reads and pure offline relabel do **not** consume simulator buckets but must still be timed in reports. Donor historical collection cost is **not** free in scientific comparisons (Phase 3C).

---

## 9. Forbidden

- Eval / calibration / final held-out ingestion
- Cross-replicate leakage without allow-list
- Actor/Critic/optimizer/entropy transfer (Conditions C/D)
- Extra gradient updates for Condition B
- Runtime import of `cardx_upstream`
