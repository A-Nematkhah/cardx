"""Minimal SB3 ReplayBuffer adapter for mixed own/shared experience."""

from __future__ import annotations

from typing import Any

import numpy as np
import torch as th
from gymnasium import spaces
from stable_baselines3.common.buffers import ReplayBuffer
from stable_baselines3.common.type_aliases import ReplayBufferSamples
from stable_baselines3.common.vec_env import VecNormalize

from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import RelabelCache
from cardx.experience.sampler import MixedSampler


class SharedReplayBuffer(ReplayBuffer):
    """
    Drop-in ReplayBuffer.

    shared_ratio=0.0 → identical to ordinary ReplayBuffer.sample (super path).
    shared_ratio>0 → deterministic mix via MixedSampler + RelabelCache labels.
    """

    def __init__(
        self,
        buffer_size: int,
        observation_space: spaces.Space,
        action_space: spaces.Space,
        device: th.device | str = "auto",
        n_envs: int = 1,
        optimize_memory_usage: bool = False,
        handle_timeout_termination: bool = True,
        *,
        shared_bank: ExperienceBank | None = None,
        shared_ratio: float = 0.0,
        relabel_cache: RelabelCache | None = None,
        sampler_seed: int = 0,
        env_contract: str = "crowdnav-h10-obs116-act2",
        consumer_replicate_id: str | None = None,
        allowed_replicate_ids: list[str] | None = None,
    ):
        if optimize_memory_usage:
            raise ValueError("SharedReplayBuffer requires optimize_memory_usage=False")
        super().__init__(
            buffer_size,
            observation_space,
            action_space,
            device=device,
            n_envs=n_envs,
            optimize_memory_usage=False,
            handle_timeout_termination=handle_timeout_termination,
        )
        self.shared_ratio = float(shared_ratio)
        self.shared_bank = shared_bank
        self.relabel_cache = relabel_cache
        self.env_contract = env_contract
        self.consumer_replicate_id = consumer_replicate_id
        self.allowed_replicate_ids = allowed_replicate_ids
        self.sampler = MixedSampler(self.shared_ratio, np.random.RandomState(int(sampler_seed)))
        self.last_batch_meta: dict[str, Any] = {}
        self.gradient_batches_with_shared = 0
        self._bank_content_digest: str | None = None
        self._scientific = False
        if self.shared_bank is not None and self.shared_ratio > 0.0:
            if self.relabel_cache is None:
                raise ValueError("relabel_cache required when shared_ratio > 0")
            self._bind_bank(self.shared_bank)

    def __getstate__(self) -> dict[str, Any]:
        """Pickle online SB3 arrays + adapter metadata; exclude donor bank arrays (rebind on restore)."""
        state = self.__dict__.copy()
        if self.shared_bank is not None:
            state["_bank_content_digest"] = self.shared_bank.identity.content_digest
        state["shared_bank"] = None
        return state

    def __setstate__(self, state: dict[str, Any]) -> None:
        self.__dict__.update(state)
        if "sampler" not in self.__dict__:
            self.sampler = MixedSampler(float(self.shared_ratio), np.random.RandomState(0))
        if "last_batch_meta" not in self.__dict__:
            self.last_batch_meta = {}
        if "gradient_batches_with_shared" not in self.__dict__:
            self.gradient_batches_with_shared = 0

    def _bind_bank(self, bank: ExperienceBank) -> None:
        obs_dim = int(np.prod(self.obs_shape))
        action_dim = int(np.prod(self.actions.shape[2:])) if self.actions.ndim >= 3 else int(self.action_dim)
        bank.assert_compatible(
            obs_dim=obs_dim,
            action_dim=action_dim,
            env_contract=self.env_contract,
            allowed_replicate_ids=self.allowed_replicate_ids,
            consumer_replicate_id=self.consumer_replicate_id,
            scientific=bool(getattr(self, "_scientific", False)),
        )
        if self._bank_content_digest is not None and bank.identity.content_digest != self._bank_content_digest:
            raise ValueError("Donor bank content digest incompatible with checkpoint adapter state")
        self.shared_bank = bank
        self._bank_content_digest = bank.identity.content_digest

    def rebind_donor(
        self,
        bank: ExperienceBank,
        *,
        relabel_cache: RelabelCache | None = None,
    ) -> None:
        """Reattach donor bank after checkpoint unpickle (bank arrays are not embedded in replay.pkl.gz)."""
        if self.shared_ratio > 0.0 and relabel_cache is None and self.relabel_cache is None:
            raise ValueError("relabel_cache required to rebind donor when shared_ratio > 0")
        if relabel_cache is not None:
            self.relabel_cache = relabel_cache
        self._bind_bank(bank)

    @property
    def own_size(self) -> int:
        return self.buffer_size if self.full else self.pos

    def adapter_state(self) -> dict[str, Any]:
        return {
            "version": 1,
            "shared_ratio": self.shared_ratio,
            "env_contract": self.env_contract,
            "consumer_replicate_id": self.consumer_replicate_id,
            "allowed_replicate_ids": self.allowed_replicate_ids,
            "bank": None if self.shared_bank is None else self.shared_bank.export_sidecar(),
            "bank_content_digest": self._bank_content_digest,
            "reward": None if self.relabel_cache is None else {
                "reward_id": self.relabel_cache.spec.reward_id,
                "reward_sha256": self.relabel_cache.reward_sha256,
                "cache": self.relabel_cache.export_state(),
            },
            "sampler": self.sampler.state_dict(),
            "gradient_batches_with_shared": self.gradient_batches_with_shared,
            "last_batch_meta": dict(self.last_batch_meta),
        }

    def load_adapter_state(self, state: dict[str, Any], *, relabel_cache: RelabelCache | None = None) -> None:
        if state.get("version") != 1:
            raise ValueError("Unsupported shared-experience adapter state version")
        if float(state["shared_ratio"]) != float(self.shared_ratio):
            raise ValueError("shared_ratio mismatch on adapter restore")
        expected = state.get("bank_content_digest") or (state.get("bank") or {}).get("identity", {}).get("content_digest")
        if expected is not None:
            self._bank_content_digest = expected
        if self.shared_bank is not None and expected is not None:
            if self.shared_bank.identity.content_digest != expected:
                raise ValueError("Donor bank identity mismatch on adapter restore")
        if relabel_cache is not None:
            self.relabel_cache = relabel_cache
        if self.relabel_cache is not None and state.get("reward"):
            if state["reward"]["reward_sha256"] != self.relabel_cache.reward_sha256:
                raise ValueError("Reward identity mismatch on adapter restore")
            self.relabel_cache.load_state(state["reward"]["cache"])
        self.sampler.load_state_dict(state["sampler"])
        self.gradient_batches_with_shared = int(state.get("gradient_batches_with_shared", 0))
        self.last_batch_meta = dict(state.get("last_batch_meta") or {})

    def sample(self, batch_size: int, env: VecNormalize | None = None) -> ReplayBufferSamples:
        if self.shared_ratio <= 0.0:
            samples = super().sample(batch_size=batch_size, env=env)
            self.last_batch_meta = {
                "n_own": batch_size,
                "n_shared": 0,
                "actual_shared_ratio": 0.0,
                "own_indices": None,
                "shared_indices": None,
                "shared_transition_ids": None,
                "notes": ("zero_ratio",),
            }
            return samples
        if self.shared_bank is None:
            raise RuntimeError(
                "SharedReplayBuffer shared_ratio>0 but donor bank is unbound; "
                "call rebind_donor() after checkpoint restore"
            )
        if len(self.shared_bank) < 1:
            raise RuntimeError("SharedReplayBuffer donor bank is empty")

        plan = self.sampler.plan(batch_size, own_size=self.own_size, shared_size=len(self.shared_bank))
        parts: list[ReplayBufferSamples] = []
        if plan.n_own:
            # Match SB3 multi-env index draw used inside _get_samples.
            parts.append(self._get_samples(plan.own_indices, env=env))
        if plan.n_shared:
            parts.append(self._shared_samples(plan.shared_indices, env=env))
            self.gradient_batches_with_shared += 1
        samples = _concat_samples(parts)
        shared_ids = (
            [self.shared_bank.transition_id(int(i)) for i in plan.shared_indices]
            if plan.n_shared else []
        )
        self.last_batch_meta = {
            "n_own": plan.n_own,
            "n_shared": plan.n_shared,
            "actual_shared_ratio": plan.n_shared / batch_size,
            "own_indices": plan.own_indices.astype(np.int64).tolist() if plan.n_own else [],
            "shared_indices": plan.shared_indices.astype(np.int64).tolist() if plan.n_shared else [],
            "shared_transition_ids": shared_ids,
            "notes": plan.notes,
            "sampler_stats": self.sampler.stats.to_dict(),
        }
        return samples

    def _shared_samples(self, indices: np.ndarray, env: VecNormalize | None = None) -> ReplayBufferSamples:
        assert self.relabel_cache is not None and self.shared_bank is not None
        bank = self.shared_bank
        obs = bank.pre_obs[indices]
        next_obs = bank.next_obs[indices]
        actions = bank.actions[indices]
        rewards = self.relabel_cache.label_batch(bank, indices).reshape(-1, 1)
        # Index only sampled rows; use precomputed immutable done mask (no full-bank rebuild).
        dones = bank.dones()[indices].astype(np.float32, copy=False)
        # RQ-1: TimeLimit.truncated ≡ truncated (not raw timeout). Collision+timeout remains done.
        # effective_replay_done = raw_done * (1 - TimeLimit.truncated)
        time_limit_truncated = bank.truncated[indices].astype(np.float32, copy=False)
        if self.handle_timeout_termination:
            dones = dones * (1.0 - time_limit_truncated)
        # SB3 stores env dimension; n_envs==1 for CARD-X pilot.
        obs_t = self._normalize_obs(obs.reshape(len(indices), *self.obs_shape), env)
        next_t = self._normalize_obs(next_obs.reshape(len(indices), *self.obs_shape), env)
        act_t = actions.reshape(len(indices), self.action_dim)
        rew_t = self._normalize_reward(rewards, env)
        done_t = dones.reshape(-1, 1)
        data = (obs_t, act_t, next_t, done_t, rew_t)
        return ReplayBufferSamples(*tuple(map(self.to_torch, data)))


def _concat_samples(parts: list[ReplayBufferSamples]) -> ReplayBufferSamples:
    if len(parts) == 1:
        return parts[0]
    return ReplayBufferSamples(
        observations=th.cat([p.observations for p in parts], dim=0),
        actions=th.cat([p.actions for p in parts], dim=0),
        next_observations=th.cat([p.next_observations for p in parts], dim=0),
        dones=th.cat([p.dones for p in parts], dim=0),
        rewards=th.cat([p.rewards for p in parts], dim=0),
    )


def attach_shared_replay(
    model,
    *,
    shared_ratio: float,
    bank: ExperienceBank | None,
    relabel_cache: RelabelCache | None,
    sampler_seed: int,
    env_contract: str = "crowdnav-h10-obs116-act2",
    consumer_replicate_id: str | None = None,
    allowed_replicate_ids: list[str] | None = None,
    scientific: bool = False,
) -> SharedReplayBuffer:
    """
    Replace model.replay_buffer with a SharedReplayBuffer that preserves existing online rows.

    Used after make_sac when replay_buffer_class cannot carry Python object bank references
    through SB3 construction cleanly. Transfers already-collected online transitions.
    """
    old = model.replay_buffer
    new = SharedReplayBuffer(
        old.buffer_size,
        old.observation_space,
        old.action_space,
        device=old.device,
        n_envs=old.n_envs,
        optimize_memory_usage=False,
        handle_timeout_termination=old.handle_timeout_termination,
        shared_bank=bank,
        shared_ratio=shared_ratio,
        relabel_cache=relabel_cache,
        sampler_seed=sampler_seed,
        env_contract=env_contract,
        consumer_replicate_id=consumer_replicate_id,
        allowed_replicate_ids=allowed_replicate_ids,
    )
    new._scientific = bool(scientific)
    if scientific and shared_ratio > 0.0:
        if not allowed_replicate_ids:
            raise ValueError("scientific attach_shared_replay requires allowed_replicate_ids")
        if bank is not None:
            new._bind_bank(bank)
    # Copy online contents (pos/full + arrays).
    stop = old.buffer_size if old.full else old.pos
    if stop:
        for name in ("observations", "next_observations", "actions", "rewards", "dones", "timeouts"):
            getattr(new, name)[:stop] = getattr(old, name)[:stop]
    new.pos = old.pos
    new.full = old.full
    model.replay_buffer = new
    model.replay_buffer_class = SharedReplayBuffer
    return new


def save_adapter_sidecar(path, buffer: SharedReplayBuffer) -> None:
    """Pickle adapter state (RNG + cache). Not a substitute for model.zip/replay.pkl.gz."""
    from hashlib import sha256
    from pathlib import Path
    import pickle

    path = Path(path)
    payload = pickle.dumps(buffer.adapter_state(), protocol=pickle.HIGHEST_PROTOCOL)
    path.write_bytes(payload)
    path.with_suffix(path.suffix + ".sha256").write_text(
        sha256(payload).hexdigest() + "\n", encoding="utf-8",
    )


def load_adapter_sidecar(path) -> dict[str, Any]:
    from hashlib import sha256
    from pathlib import Path
    import pickle

    path = Path(path)
    payload = path.read_bytes()
    digest_path = path.with_suffix(path.suffix + ".sha256")
    if not digest_path.is_file():
        raise FileNotFoundError(f"Missing shared experience sidecar digest: {digest_path}")
    expected = digest_path.read_text(encoding="utf-8").strip()
    if sha256(payload).hexdigest() != expected:
        raise ValueError("Corrupt shared experience sidecar (SHA-256 mismatch)")
    return pickle.loads(payload)


def adapter_manifest(buffer: SharedReplayBuffer) -> dict[str, Any]:
    """JSON-safe identity summary for handover (no RNG blobs)."""
    state = buffer.adapter_state()
    return {
        "version": state["version"],
        "shared_ratio": state["shared_ratio"],
        "env_contract": state["env_contract"],
        "consumer_replicate_id": state["consumer_replicate_id"],
        "allowed_replicate_ids": state["allowed_replicate_ids"],
        "bank_content_digest": None if state["bank"] is None else state["bank"]["identity"]["content_digest"],
        "bank_id": None if state["bank"] is None else state["bank"]["identity"]["bank_id"],
        "reward_id": None if state["reward"] is None else state["reward"]["reward_id"],
        "reward_sha256": None if state["reward"] is None else state["reward"]["reward_sha256"],
        "sampler_stats": state["sampler"]["stats"],
        "gradient_batches_with_shared": state["gradient_batches_with_shared"],
    }
