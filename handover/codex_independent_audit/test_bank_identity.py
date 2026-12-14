import numpy as np
import pytest

from cardx.experience.bank import ExperienceBank


def _bank(pre, unsafe=False):
    return ExperienceBank.from_arrays(
        bank_id="test", replicate_id="test", env_contract="crowdnav-h10-obs116-act2", partition="training",
        pre_obs=pre, actions=np.zeros((1, 2), np.float32), next_obs=pre,
        terminated=np.array([False]), truncated=np.array([False]), timeout=np.array([False]),
        success=np.array([False]), sim_collision=np.array([unsafe]), geometric_overlap=np.array([False]),
        minimum_clearance=np.array([1.0]),
    )


def test_bank_from_arrays_identity_covers_reward_event_inputs():
    pre = np.zeros((1, 116), np.float32)
    assert _bank(pre, False).identity.content_digest != _bank(pre, True).identity.content_digest


def test_bank_storage_cannot_be_mutated_via_external_numpy_owner():
    owner = np.zeros((2, 116), np.float32)
    bank = _bank(owner[:1])
    owner[0, 0] = 50
    assert bank.pre_obs[0, 0] == 0
    with pytest.raises(ValueError):
        bank.pre_obs.setflags(write=True)
