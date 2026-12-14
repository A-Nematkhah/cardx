"""Optional Shared Experience sidecar next to pilot checkpoints (non-breaking)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from cardx.checkpoint import restore_checkpoint
from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import RelabelCache, RewardSpec
from cardx.experience.sb3_adapter import (
    SharedReplayBuffer,
    load_adapter_sidecar,
    save_adapter_sidecar,
)


SIDECAR_NAME = "shared_experience.pkl"
COMPLETE_NAME = "shared_checkpoint_complete.json"


def publish_shared_sidecar(checkpoint_dir: Path | str, buffer: SharedReplayBuffer) -> Path:
    """Atomically publish sidecar(+digest)+completeness marker. Partial pubs are invalid."""
    checkpoint_dir = Path(checkpoint_dir)
    if not (checkpoint_dir / "checkpoint.json").is_file():
        raise FileNotFoundError("Cannot publish shared sidecar without checkpoint.json")
    path = checkpoint_dir / SIDECAR_NAME
    digest = path.with_suffix(path.suffix + ".sha256")
    marker = checkpoint_dir / COMPLETE_NAME
    if path.exists() or digest.exists() or marker.exists():
        raise FileExistsError(path)
    staging = checkpoint_dir / f".shared_pub_{uuid4().hex}"
    staging.mkdir(parents=True, exist_ok=False)
    try:
        staged = staging / SIDECAR_NAME
        save_adapter_sidecar(staged, buffer)
        staged_digest = staged.with_suffix(staged.suffix + ".sha256")
        staged.replace(path)
        staged_digest.replace(digest)
        complete = {
            "version": 1,
            "sidecar": SIDECAR_NAME,
            "sidecar_sha256_file": digest.name,
            "bank_content_digest": buffer._bank_content_digest,
            "shared_ratio": float(buffer.shared_ratio),
            "reward_sha256": None if buffer.relabel_cache is None else buffer.relabel_cache.reward_sha256,
        }
        tmp_marker = staging / COMPLETE_NAME
        tmp_marker.write_text(json.dumps(complete, indent=2) + "\n", encoding="utf-8")
        tmp_marker.replace(marker)
    finally:
        for leftover in staging.glob("*"):
            leftover.unlink(missing_ok=True)
        staging.rmdir()
    return path


def shared_checkpoint_is_complete(checkpoint_dir: Path | str) -> bool:
    checkpoint_dir = Path(checkpoint_dir)
    marker = checkpoint_dir / COMPLETE_NAME
    side = checkpoint_dir / SIDECAR_NAME
    digest = side.with_suffix(side.suffix + ".sha256")
    if not (marker.is_file() and side.is_file() and digest.is_file()):
        return False
    try:
        meta = json.loads(marker.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    return meta.get("version") == 1 and meta.get("sidecar") == SIDECAR_NAME


def restore_shared_sidecar(
    checkpoint_dir: Path | str,
    buffer: SharedReplayBuffer,
    *,
    reward_spec: RewardSpec | None = None,
) -> dict[str, Any]:
    checkpoint_dir = Path(checkpoint_dir)
    if not shared_checkpoint_is_complete(checkpoint_dir):
        raise ValueError("Shared checkpoint publication is incomplete or corrupt")
    path = checkpoint_dir / SIDECAR_NAME
    state = load_adapter_sidecar(path)
    cache = None
    if reward_spec is not None and state.get("reward") is not None:
        cache = RelabelCache(reward_spec)
    buffer.load_adapter_state(state, relabel_cache=cache)
    return state


def reject_corrupt_sidecar(checkpoint_dir: Path | str, buffer: SharedReplayBuffer, reward_spec: RewardSpec) -> None:
    restore_shared_sidecar(checkpoint_dir, buffer, reward_spec=reward_spec)


def restore_shared_checkpoint(
    directory: Path | str,
    env,
    identity: dict[str, Any],
    *,
    bank: ExperienceBank,
    reward_spec: RewardSpec,
) -> Any:
    """
    Exact shared-experience resume:
    1) require complete shared publication marker,
    2) restore pilot checkpoint (model/replay/env/RNG),
    3) rebind donor bank,
    4) restore sampler/cache sidecar.
    """
    directory = Path(directory)
    if not shared_checkpoint_is_complete(directory):
        raise ValueError("Refusing resume from incomplete shared checkpoint publication")
    model = restore_checkpoint(directory, env, identity)
    buffer = model.replay_buffer
    if not isinstance(buffer, SharedReplayBuffer):
        raise TypeError(
            f"Expected SharedReplayBuffer after shared checkpoint restore, got {type(buffer).__name__}"
        )
    if float(buffer.shared_ratio) > 0.0:
        buffer.rebind_donor(bank, relabel_cache=RelabelCache(reward_spec))
        restore_shared_sidecar(directory, buffer, reward_spec=reward_spec)
        if buffer.shared_bank is None:
            raise RuntimeError("Donor bank unbound after shared checkpoint restore")
    return model
