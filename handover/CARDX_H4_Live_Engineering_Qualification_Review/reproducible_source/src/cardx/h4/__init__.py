"""H4-v0.1 typed modular reward (offline). Fail-closed for live launch."""

from cardx.h4.composer import compose_modular_reward, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, parse_modular_spec, reject_live_launch
from cardx.h4.integration import (
    ModularEventAwareReward,
    h2_reward_spec_for_live,
    load_modular_reward_spec_from_artifact,
    seal_modular_artifact,
)

__all__ = [
    "ModularEventAwareReward",
    "ModularRewardSpec",
    "compose_modular_reward",
    "h2_reward_spec_for_live",
    "load_modular_reward_spec_from_artifact",
    "modular_reward_identity",
    "parse_modular_spec",
    "reject_live_launch",
    "seal_modular_artifact",
]
