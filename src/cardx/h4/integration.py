"""Typed modular reward adapter for SAC."""

from __future__ import annotations

from cardx.event_reward import REWARD_ABI, CanonicalEvents
from cardx.h4.composer import (
    make_modular_callable,
    modular_reward_identity,
)
from cardx.h4.contracts import ModularRewardSpec, ModularSpecError


class ModularEventAwareReward:
    """event_aware_v1 ABI surface backed by sealed ModularRewardSpec."""

    def __init__(self, spec: ModularRewardSpec, *, reward_id: str | None = None):
        if not getattr(spec, "_validated", False):
            raise ModularSpecError("ModularRewardSpec must be validated")
        self.spec = spec
        self.abi = REWARD_ABI
        self.reward_id = reward_id or f"h4_modular_v1__{spec.content_digest()[:16]}"
        self.identity = modular_reward_identity(spec, reward_id=self.reward_id)
        self._call = make_modular_callable(spec)

    def __call__(self, pre_obs, action, next_obs, events: CanonicalEvents):
        return self._call(pre_obs, action, next_obs, events)

    def evaluate_scalar(self, pre_obs, action, next_obs, events: CanonicalEvents) -> float:
        from cardx.reward import _scalar_reward

        return _scalar_reward(self(pre_obs, action, next_obs, events))
