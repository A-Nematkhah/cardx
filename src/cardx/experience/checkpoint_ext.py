"""Optional Shared Experience sidecar next to pilot checkpoints (non-breaking)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from uuid import uuid4

from cardx.checkpoint import restore_checkpoint, verified_checkpoint
from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import RelabelCache, RewardSpec
from cardx.experience.sb3_adapter import (
    SharedReplayBuffer,
    load_adapter_sidecar,
    save_adapter_sidecar,
)
from cardx.files import file_sha256, publish_path
from cardx.transitions import read_json, write_json


SIDECAR_NAME = "shared_experience.pkl"
COMPLETE_NAME = "shared_checkpoint_complete.json"


def publish_shared_sidecar(checkpoint_dir: Path | str, buffer: SharedReplayBuffer, *, cursor=None) -> Path:
    """Atomically publish sidecar(+digest)+completeness marker. Partial pubs are invalid."""
    checkpoint_dir = Path(checkpoint_dir)
    base = read_json(checkpoint_dir / "checkpoint.json")
    cache = buffer.relabel_cache
    if cache is None or cache.reward_sha256 != base["identity"]["reward_sha256"]:
        raise ValueError("Shared sidecar reward does not match the base checkpoint")
    if cursor is not None and cursor["step"] != base["training_steps"]:
        raise ValueError("Shared sidecar cursor does not match the base checkpoint")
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
        for artifact in (staged, staged_digest):
            with artifact.open("r+b") as stream:
                os.fsync(stream.fileno())
        publish_path(staged, path)
        publish_path(staged_digest, digest)
        complete = {
            "version": 2,
            "files": {
                **base["files"], "checkpoint.json": file_sha256(checkpoint_dir / "checkpoint.json"),
                SIDECAR_NAME: file_sha256(path), digest.name: file_sha256(digest),
            },
            "cursor": cursor,
            "bank_content_digest": buffer._bank_content_digest,
            "shared_ratio": float(buffer.shared_ratio),
            "reward_sha256": cache.reward_sha256,
            "reward_abi": cache.spec.reward_abi,
            "reward_id": cache.spec.reward_id,
            "env_contract": buffer.env_contract,
            "consumer_replicate_id": buffer.consumer_replicate_id,
            "allowed_replicate_ids": list(buffer.allowed_replicate_ids or []),
        }
        write_json(marker, complete)
    finally:
        for leftover in staging.glob("*"):
            leftover.unlink(missing_ok=True)
        staging.rmdir()
    return path


def verify_shared_checkpoint(checkpoint_dir: Path | str, *, identity=None, transaction=None):
    """Validate the entire bundle before linking it or reconstructing a simulator."""
    checkpoint_dir = Path(checkpoint_dir)
    meta = read_json(checkpoint_dir / COMPLETE_NAME)
    if meta["version"] != 2:
        raise ValueError("Unsupported shared checkpoint marker")
    base_path = checkpoint_dir / "checkpoint.json"
    if identity is None:
        identity = read_json(base_path)["identity"]
    base = verified_checkpoint(checkpoint_dir, identity)
    side = checkpoint_dir / SIDECAR_NAME
    digest = side.with_suffix(side.suffix + ".sha256")
    side_hash = file_sha256(side)
    files = {
        **base["files"], base_path.name: file_sha256(base_path),
        side.name: side_hash, digest.name: file_sha256(digest),
    }
    if meta["files"] != files or digest.read_text(encoding="utf-8").strip() != side_hash:
        raise ValueError("Shared checkpoint artifact digest mismatch")
    if meta["reward_sha256"] != identity["reward_sha256"]:
        raise ValueError("Shared checkpoint reward differs from the base reward")
    if meta["cursor"] is not None and meta["cursor"]["step"] != base["training_steps"]:
        raise ValueError("Shared checkpoint cursor differs from the base step")
    # v2 markers published after H1-prep bind additional scientific identities.
    for key in ("reward_id", "env_contract", "consumer_replicate_id", "allowed_replicate_ids"):
        if key in (transaction or {}):
            if key not in meta or meta[key] != transaction[key]:
                raise ValueError("Shared checkpoint does not match the pending transaction")
    if transaction is not None and any(meta[k] != transaction[k] for k in (
        "cursor", "reward_sha256", "reward_abi", "shared_ratio", "bank_content_digest",
    )):
        raise ValueError("Shared checkpoint does not match the pending transaction")
    return meta


def shared_checkpoint_is_complete(checkpoint_dir: Path | str) -> bool:
    try:
        verify_shared_checkpoint(checkpoint_dir)
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return True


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
    metadata = verify_shared_checkpoint(directory, identity=identity)
    if (metadata["bank_content_digest"] != bank.identity.content_digest
            or metadata["reward_sha256"] != reward_spec.source_sha256
            or metadata["reward_abi"] != reward_spec.reward_abi):
        raise ValueError("Shared checkpoint donor or reward is incompatible")
    state = load_adapter_sidecar(directory / SIDECAR_NAME)
    if (state["bank_content_digest"] != metadata["bank_content_digest"]
            or state["shared_ratio"] != metadata["shared_ratio"]
            or state["reward"]["reward_sha256"] != metadata["reward_sha256"]):
        raise ValueError("Shared adapter payload does not match completeness marker")
    cache = RelabelCache(reward_spec)
    for key in ("env_contract", "consumer_replicate_id", "allowed_replicate_ids"):
        value = state[key] if key != "allowed_replicate_ids" else list(state[key] or [])
        if key in metadata and metadata[key] != value:
            raise ValueError(f"Shared checkpoint {key} mismatch")
    if "reward_id" in metadata and metadata["reward_id"] != state["reward"]["reward_id"]:
        raise ValueError("Shared checkpoint reward ID mismatch")
    cache.load_state(state["reward"]["cache"])
    model = restore_checkpoint(directory, env, identity)
    buffer = model.replay_buffer
    if not isinstance(buffer, SharedReplayBuffer):
        raise TypeError(
            f"Expected SharedReplayBuffer after shared checkpoint restore, got {type(buffer).__name__}"
        )
    if (buffer.shared_ratio != state["shared_ratio"]
            or buffer.env_contract != state["env_contract"]
            or buffer.consumer_replicate_id != state["consumer_replicate_id"]
            or list(buffer.allowed_replicate_ids or []) != list(state["allowed_replicate_ids"] or [])):
        raise ValueError("Shared replay and sidecar contracts differ")
    if float(buffer.shared_ratio) > 0.0:
        buffer.rebind_donor(bank, relabel_cache=cache)
        buffer.load_adapter_state(state, relabel_cache=cache)
        if buffer.shared_bank is None:
            raise RuntimeError("Donor bank unbound after shared checkpoint restore")
    return model
