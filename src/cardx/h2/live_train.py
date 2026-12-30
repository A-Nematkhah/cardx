from __future__ import annotations

from cardx.checkpoint import (
    resolve_identity,
)

from cardx.config import Config


from cardx.environment_profile import H10, environment_contract


def reward_spec_for(reward_id: str):
    from cardx.experience.relabel import event_aware_spec_for

    try:
        return event_aware_spec_for(reward_id)
    except ValueError as exc:
        raise ValueError(f"Unsupported shared reward_id: {reward_id}") from exc


def build_modular_identity(config: Config, modular_identity: dict, scenario: dict) -> dict:
    """Checkpoint identity for sealed modular rewards (device=cpu, same resolve_identity path)."""
    from cardx.scenarios import canonical_digest

    digest = str(modular_identity["composer_sha256"])
    identity = resolve_identity(
        digest,
        canonical_digest(config.fields()),
        canonical_digest(scenario),
    )
    identity["runtime"]["device"] = "cpu"
    if config.environment_profile != H10:
        identity["environment_contract"] = environment_contract(config.environment_profile)
    return identity
