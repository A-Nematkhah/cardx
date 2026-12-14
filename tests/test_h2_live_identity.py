"""H2 live identity must match cardx.run._reward_and_identity under scenario_contract."""
from __future__ import annotations

from cardx.config import Config
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID
from cardx.h2.live_train import build_identity
from cardx.run import _reward_and_identity, deterministic_cpu


def test_build_identity_matches_reward_and_identity_with_device_cpu():
    config = Config(
        seed=7_200_001,
        steps=300_000,
        checkpoint_every=50_000,
        shard_size=10_000,
        threads=1,
        validation_seed=7_200_100,
        validation_episodes=20,
        validation_start_case=0,
        sac_profile="legacy",
    )
    scenario = {
        "outer_replicate_id": "h2-shared-cal-outer-v1",
        "member_id": "h2-shared-cal-outer-v1",
        "development_panel_id": "h2-cal-dev",
        "network_seed": 7_200_001,
        "learner_seed": 7_200_002,
        "train_env_seed": 7_200_003,
        "train_start_case": 0,
        "evaluation_authorized": True,
    }
    with deterministic_cpu(1):
        built = build_identity(config, REFERENCE_REWARD_ID, scenario)
        _, expected, _, _ = _reward_and_identity(
            config,
            None,
            reward_mode=REWARD_ABI,
            reward_id=REFERENCE_REWARD_ID,
            scenario_contract=scenario,
        )
    assert built == expected
    assert built["runtime"]["device"] == "cpu"
