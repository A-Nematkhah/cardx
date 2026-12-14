"""Shared Experience Engine (Phase 3B) — configurable, reversible, no upstream runtime import."""

from cardx.experience.bank import ExperienceBank, BankIngestError
from cardx.experience.relabel import (
    RewardSpec,
    RelabelCache,
    RelabelError,
    event_aware_candidate_b_spec,
    event_aware_candidate_c_spec,
    event_aware_candidate_e_spec,
    event_aware_reference_spec,
    native_reference_spec,
)
from cardx.experience.sampler import MixedSampler, SamplerStats
from cardx.experience.sb3_adapter import SharedReplayBuffer, attach_shared_replay

__all__ = [
    "ExperienceBank",
    "BankIngestError",
    "RewardSpec",
    "RelabelCache",
    "RelabelError",
    "event_aware_reference_spec",
    "event_aware_candidate_b_spec",
    "event_aware_candidate_c_spec",
    "event_aware_candidate_e_spec",
    "native_reference_spec",
    "MixedSampler",
    "SamplerStats",
    "SharedReplayBuffer",
    "attach_shared_replay",
]
