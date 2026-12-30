"""Connect native transition recording to exact checkpoints."""
from cardx.safety import clearance
from cardx.files import file_sha256, publish_path
from cardx.transitions import load_manifest, read_json, verified_bytes, write_json
from cardx.checkpoint import save_checkpoint, verified_checkpoint
from uuid import uuid4


class TrainingObserver:
    """Capture the reward view before DummyVecEnv replaces a terminal observation."""

    def __init__(self, recorder):
        self.recorder = recorder
        self.previous = None

    def reset(self, env, observation):
        self.previous = observation.copy()

    def step(self, env, action, result):
        observation, reward, terminated, truncated, info = result
        if not env.reconstructing:
            sim = env.env.sim
            robot = sim.robot
            minimum = clearance(sim)
            step = self.recorder.step + 1
            self.recorder.append(
                training_step=step, episode_id=step - len(env.prefix) + 1,
                episode_step=len(env.prefix) - 1, scenario_case=env.start_case,
                effective_seed=sim.rand_seed, pre_obs=self.previous, action=action,
                executed_velocity=(robot.vx, robot.vy),
                next_obs=observation, simulator_reward=info["ground_truth_reward"],
                sac_reward=reward, terminated=terminated, truncated=truncated,
                success=bool(info["success"]), timeout=bool(info["timeout"]),
                sim_collision=bool(info["collided"]), geometric_overlap=minimum < 0,
                minimum_clearance=minimum,
            )
        self.previous = observation.copy()


def _shared_buffer(model):
    from cardx.experience.sb3_adapter import SharedReplayBuffer
    buffer = getattr(model, "replay_buffer", None)
    if isinstance(buffer, SharedReplayBuffer) and float(buffer.shared_ratio) > 0.0:
        return buffer
    return None


def publish_checkpoint(model, root, identity, recorder):
    """Unified production checkpoint publication (ordinary or shared).

    Shared path: save_checkpoint → sidecar+digest+complete marker → verify → link.
    Incomplete shared publications never become the active checkpoint_link.
    """
    cursor = recorder.flush()
    if cursor["step"] != model.num_timesteps:
        raise ValueError("Recorded transition steps disagree with SAC checkpoint")
    path = root / "checkpoints" / f"step_{cursor['step']:012d}_{cursor['head'][:12]}_{uuid4().hex[:8]}"
    pending = root / "checkpoint_pending.json"
    if pending.exists():
        raise ValueError("Pending checkpoint transaction must be recovered before publication")
    shared = _shared_buffer(model)
    transaction = {
        "path": path.relative_to(root).as_posix(),
        "cursor": cursor,
        "mode": "shared" if shared is not None else "ordinary",
        "shared_ratio": None if shared is None else float(shared.shared_ratio),
        "bank_content_digest": None if shared is None else shared._bank_content_digest,
        "reward_sha256": (
            None if shared is None or shared.relabel_cache is None
            else shared.relabel_cache.reward_sha256
        ),
        "reward_abi": (
            None if shared is None or shared.relabel_cache is None
            else shared.relabel_cache.spec.reward_abi
        ),
    }
    if shared is not None:
        transaction.update(
            reward_id=shared.relabel_cache.spec.reward_id,
            env_contract=shared.env_contract,
            consumer_replicate_id=shared.consumer_replicate_id,
            allowed_replicate_ids=list(shared.allowed_replicate_ids or []),
        )
    write_json(pending, transaction)
    manifest = save_checkpoint(model, path, identity)
    if manifest["training_steps"] != cursor["step"]:
        raise ValueError("Checkpoint did not preserve the recorder boundary")
    if shared is not None:
        from cardx.experience.checkpoint_ext import publish_shared_sidecar, verify_shared_checkpoint
        publish_shared_sidecar(path, shared, cursor=cursor)
        verify_shared_checkpoint(path, identity=identity, transaction=transaction)
    _link(root, path, cursor)
    pending.unlink()
    return path


def _link(root, path, cursor):
    link = {
        "version": 1, "path": path.relative_to(root).as_posix(), "cursor": cursor,
        "checkpoint_sha256": file_sha256(path / "checkpoint.json"),
    }
    marker = path / "shared_checkpoint_complete.json"
    if marker.is_file():
        link["shared_manifest_sha256"] = file_sha256(marker)
    write_json(root / "checkpoint_link.json", link)


def recover_checkpoint_publication(root, identity):
    """Recover a completed unlinked transaction under the run's writer lock."""
    pending = root / "checkpoint_pending.json"
    if not pending.is_file():
        return None
    entry = read_json(pending)
    path, cursor = (root / entry["path"]).resolve(), entry["cursor"]
    if not path.is_relative_to((root / "checkpoints").resolve()) or not cursor["head"]:
        raise ValueError("Invalid pending checkpoint transaction")
    previous = checkpoint_link(root) if (root / "checkpoint_link.json").is_file() else None
    if entry.get("mode", "ordinary") not in ("shared", "ordinary"):
        raise ValueError("Unknown checkpoint transaction mode")
    if previous is not None and previous == (path, cursor):
        if entry.get("mode") != "shared":
            verified_checkpoint(path, identity)
        if entry.get("mode") == "shared":
            from cardx.experience.checkpoint_ext import verify_shared_checkpoint
            verify_shared_checkpoint(path, identity=identity, transaction=entry)
        pending.unlink()
        return "already_linked"
    if not path.exists():
        pending.unlink()
        return "unpublished_bundle_retained_for_diagnostics"
    bundle = verified_checkpoint(path, identity)
    archive = root / "transitions"
    manifest, head = load_manifest(archive)
    if (bundle["training_steps"] != cursor["step"] or cursor != head or manifest["identity"] != identity
            or (previous is not None and previous[1]["step"] >= cursor["step"])):
        raise ValueError("Pending checkpoint does not match the recorder head")
    for shard in manifest["shards"]:
        if shard["active"]:
            verified_bytes(archive, shard)
    if entry.get("mode") == "shared":
        from cardx.experience.checkpoint_ext import COMPLETE_NAME, verify_shared_checkpoint
        if not (path / COMPLETE_NAME).exists():
            if previous is not None:
                # The prior bundle remains the recovery cursor. Keep the failed transaction.
                prior = previous[0]
                if (prior / COMPLETE_NAME).exists():
                    verify_shared_checkpoint(prior, identity=identity)
                else:
                    verified_checkpoint(prior, identity)
            diagnostic = root / f"checkpoint_rollback_{path.name}.json"
            if diagnostic.exists():
                raise ValueError("Rollback diagnostic already exists")
            publish_path(pending, diagnostic)
            return "incomplete_shared_bundle_retained_for_diagnostics"
        verify_shared_checkpoint(path, identity=identity, transaction=entry)
    _link(root, path, cursor)
    pending.unlink()
    return "promoted_verified_bundle"


def checkpoint_link(root):
    link = read_json(root / "checkpoint_link.json")
    path = (root / link["path"]).resolve()
    if (link["version"] != 1 or not path.is_relative_to((root / "checkpoints").resolve())
            or file_sha256(path / "checkpoint.json") != link["checkpoint_sha256"]
            or read_json(path / "checkpoint.json")["training_steps"] != link["cursor"]["step"]):
        raise ValueError("Invalid recorder/checkpoint link")
    if (path / "shared_checkpoint_complete.json").exists() and "shared_manifest_sha256" not in link:
        raise ValueError("Missing shared checkpoint link digest")
    if "shared_manifest_sha256" in link:
        marker = path / "shared_checkpoint_complete.json"
        if (file_sha256(marker) != link["shared_manifest_sha256"]
                or read_json(marker)["cursor"] != link["cursor"]):
            raise ValueError("Invalid recorder/shared checkpoint link")
    return path, link["cursor"]
