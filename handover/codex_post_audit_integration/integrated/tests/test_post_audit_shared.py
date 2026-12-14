"""Verify Shared v2 production serialization without a learner or simulator."""
from types import SimpleNamespace

from gymnasium import spaces
import numpy as np
import pytest

from cardx.experience.bank import ExperienceBank
from cardx.experience import checkpoint_ext as shared
from cardx.experience.relabel import RelabelCache, event_aware_reference_spec
from cardx.experience.sb3_adapter import SharedReplayBuffer
from cardx.recording import checkpoint_link, publish_checkpoint
from cardx.transitions import SCHEMA, open_recorder
from test_post_audit_scout import _bundle


ENV = "crowdnav-h10-obs116-act2"


def _bank(pre, unsafe):
    return ExperienceBank.from_arrays(
        bank_id="bank", replicate_id="rep", partition="training", env_contract=ENV,
        pre_obs=pre, next_obs=pre, actions=np.zeros((1, 2), np.float32),
        terminated=np.array([False]), truncated=np.array([False]), timeout=np.array([False]),
        success=np.array([False]), sim_collision=np.array([unsafe]), geometric_overlap=np.array([False]),
        minimum_clearance=np.array([1.0]),
    )


def _buffer(bank, cache):
    return SharedReplayBuffer(
        4, spaces.Box(-10, 10, (116,), np.float32), spaces.Box(-1, 1, (2,), np.float32), device="cpu",
        shared_bank=bank, shared_ratio=.5, relabel_cache=cache, allowed_replicate_ids=["rep"],
    )


def test_bank_is_immutable_and_event_fact_identity_drives_cutoff():
    pre = np.zeros((2, 116), np.float32)
    safe, unsafe = _bank(pre[:1], False), _bank(pre[:1], True)
    pre[0, 0] = 50
    assert safe.pre_obs[0, 0] == 0
    with pytest.raises(ValueError):
        unsafe.pre_obs.setflags(write=True)
    assert safe.identity.content_digest != unsafe.identity.content_digest
    for bank, expected in ((safe, 0), (unsafe, -20)):
        cache = RelabelCache(event_aware_reference_spec())
        assert cache.label_batch(bank, np.array([0])).item() == expected


def test_shared_production_link_binds_payload_cache_reward_and_donor(tmp_path, monkeypatch):
    from cardx import recording

    spec = event_aware_reference_spec()
    bank = _bank(np.zeros((1, 116), np.float32), True)
    cache = RelabelCache(spec)
    cache.label_batch(bank, np.array([0]))
    buffer = _buffer(bank, cache)
    identity = {"reward_sha256": spec.source_sha256}
    cursor_row = {k: np.zeros(shape, dtype=dtype) for k, (dtype, shape) in SCHEMA.items()}
    monkeypatch.setattr(recording, "save_checkpoint", lambda model, directory, identity: _bundle(
        directory, model.num_timesteps, identity,
    ))
    model = SimpleNamespace(num_timesteps=1, replay_buffer=buffer)
    with open_recorder(tmp_path / "transitions", identity, shard_size=1) as recorder:
        recorder.append(**{**cursor_row, "training_step": 1})
        first = publish_checkpoint(model, tmp_path, identity, recorder)
    _, cursor = checkpoint_link(tmp_path)
    meta = shared.verify_shared_checkpoint(first, identity=identity)
    assert meta["cursor"] == cursor and meta["reward_abi"] == spec.reward_abi
    second = _buffer(bank, RelabelCache(spec))
    monkeypatch.setattr(shared, "restore_checkpoint", lambda *_: SimpleNamespace(replay_buffer=second))
    assert shared.restore_shared_checkpoint(first, None, identity, bank=bank, reward_spec=spec).replay_buffer is second
    assert second.relabel_cache.export_state() == cache.export_state()

    def forbid_restore(*args):
        pytest.fail("Changed donor or bundle must be rejected before simulator restoration")
    monkeypatch.setattr(shared, "restore_checkpoint", forbid_restore)
    with pytest.raises(ValueError, match="donor or reward"):
        shared.restore_shared_checkpoint(first, None, identity, bank=_bank(
            np.zeros((1, 116), np.float32), False,
        ), reward_spec=spec)
    wrong = tmp_path / "checkpoints" / "other"
    _bundle(wrong, 2, identity)
    for name in (shared.COMPLETE_NAME, shared.SIDECAR_NAME, f"{shared.SIDECAR_NAME}.sha256"):
        (wrong / name).write_bytes((first / name).read_bytes())
    with pytest.raises(ValueError, match="digest"):
        shared.restore_shared_checkpoint(wrong, None, identity, bank=bank, reward_spec=spec)
