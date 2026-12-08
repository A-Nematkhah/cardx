"""Connect native transition recording to exact checkpoints."""
from cardx.safety import clearance
from cardx.files import file_sha256
from cardx.transitions import read_json, write_json
from cardx.checkpoint import save_checkpoint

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


def publish_checkpoint(model, root, identity, recorder):
    cursor = recorder.flush()
    if cursor["step"] != model.num_timesteps:
        raise ValueError("Recorded transition steps disagree with SAC checkpoint")
    path = root / "checkpoints" / f"step_{cursor['step']:012d}_{cursor['head'][:12]}"
    manifest = save_checkpoint(model, path, identity)
    if manifest["training_steps"] != cursor["step"]:
        raise ValueError("Checkpoint did not preserve the recorder boundary")
    write_json(root / "checkpoint_link.json", {
        "version": 1, "path": path.relative_to(root).as_posix(), "cursor": cursor,
        "checkpoint_sha256": file_sha256(path / "checkpoint.json"),
    })
    return path


def checkpoint_link(root):
    link = read_json(root / "checkpoint_link.json")
    path = (root / link["path"]).resolve()
    if (link["version"] != 1 or not path.is_relative_to((root / "checkpoints").resolve())
            or file_sha256(path / "checkpoint.json") != link["checkpoint_sha256"]
            or read_json(path / "checkpoint.json")["training_steps"] != link["cursor"]["step"]):
        raise ValueError("Invalid recorder/checkpoint link")
    return path, link["cursor"]
