"""Connect native transition recording to exact checkpoints."""

from uuid import uuid4

from cardx.checkpoint import save_checkpoint, verified_checkpoint
from cardx.files import file_sha256
from cardx.safety import clearance
from cardx.transitions import load_manifest, read_json, verified_bytes, write_json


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
                training_step=step,
                episode_id=step - len(env.prefix) + 1,
                episode_step=len(env.prefix) - 1,
                scenario_case=env.start_case,
                effective_seed=sim.rand_seed,
                pre_obs=self.previous,
                action=action,
                executed_velocity=(robot.vx, robot.vy),
                next_obs=observation,
                simulator_reward=info["ground_truth_reward"],
                sac_reward=reward,
                terminated=terminated,
                truncated=truncated,
                success=bool(info["success"]),
                timeout=bool(info["timeout"]),
                sim_collision=bool(info["collided"]),
                geometric_overlap=minimum < 0,
                minimum_clearance=minimum,
            )
        self.previous = observation.copy()


def publish_checkpoint(model, root, identity, recorder):
    """Publish one standalone SAC checkpoint at a committed recorder boundary."""
    cursor = recorder.flush()
    if cursor["step"] != model.num_timesteps:
        raise ValueError("Recorded transition steps disagree with SAC checkpoint")
    path = root / "checkpoints" / f"step_{cursor['step']:012d}_{cursor['head'][:12]}_{uuid4().hex[:8]}"
    pending = root / "checkpoint_pending.json"
    if pending.exists():
        raise ValueError("Pending checkpoint transaction must be recovered before publication")
    transaction = dict(path=path.relative_to(root).as_posix(), cursor=cursor, mode="ordinary")
    write_json(pending, transaction)
    manifest = save_checkpoint(model, path, identity)
    if manifest["training_steps"] != cursor["step"]:
        raise ValueError("Checkpoint did not preserve the recorder boundary")
    _link(root, path, cursor)
    pending.unlink()
    return path


def _link(root, path, cursor):
    link = {
        "version": 1,
        "path": path.relative_to(root).as_posix(),
        "cursor": cursor,
        "checkpoint_sha256": file_sha256(path / "checkpoint.json"),
    }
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
    if entry.get("mode") != "ordinary":
        raise ValueError("Unsupported checkpoint transaction mode")
    if previous is not None and previous == (path, cursor):
        verified_checkpoint(path, identity)
        pending.unlink()
        return "already_linked"
    if not path.exists():
        pending.unlink()
        return "unpublished_bundle_retained_for_diagnostics"
    bundle = verified_checkpoint(path, identity)
    archive = root / "transitions"
    manifest, head = load_manifest(archive)
    if (
        bundle["training_steps"] != cursor["step"]
        or cursor != head
        or manifest["identity"] != identity
        or (previous is not None and previous[1]["step"] >= cursor["step"])
    ):
        raise ValueError("Pending checkpoint does not match the recorder head")
    for shard in manifest["shards"]:
        if shard["active"]:
            verified_bytes(archive, shard)
    _link(root, path, cursor)
    pending.unlink()
    return "promoted_verified_bundle"


def checkpoint_link(root):
    link = read_json(root / "checkpoint_link.json")
    path = (root / link["path"]).resolve()
    if (
        link["version"] != 1
        or not path.is_relative_to((root / "checkpoints").resolve())
        or file_sha256(path / "checkpoint.json") != link["checkpoint_sha256"]
        or read_json(path / "checkpoint.json")["training_steps"] != link["cursor"]["step"]
    ):
        raise ValueError("Invalid recorder/checkpoint link")
    if (path / "shared_checkpoint_complete.json").exists() or "shared_manifest_sha256" in link:
        raise ValueError("Legacy donor checkpoints require the original runtime")
    return path, link["cursor"]
