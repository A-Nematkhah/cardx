"""Exact CPU checkpoints for the single-environment Phase 0.6 SAC pilot."""

from contextlib import contextmanager
from copy import deepcopy
import gzip
import hashlib
from importlib.metadata import version
from io import BufferedReader, BufferedWriter
import json
import os
from pathlib import Path
import pickle
import random
import sys
from time import perf_counter
from uuid import uuid4

import numpy as np
import rvo2
from stable_baselines3 import SAC
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv
import torch

from cardx.files import file_sha256, publish_path
from cardx.environment import SACEnvironment
from cardx.environment_profile import H10
from cardx.scenarios import canonical_digest
from cardx.resources import current_attempt

SCHEMA_VERSION = 2
VEC_FIELDS = (
    "buf_obs", "buf_dones", "buf_rews", "buf_infos", "reset_infos", "_seeds", "_options", "actions",
)
MONITOR_FIELDS = (
    "rewards", "needs_reset", "episode_returns", "episode_lengths", "episode_times",
    "total_steps", "current_reset_info", "t_start",
)


def fingerprint(value):
    """Hash exact numeric bytes and structured state, independent of pickle memoization."""
    sha = hashlib.sha256()

    def add(part):
        if isinstance(part, torch.Tensor):
            add(part.detach().cpu().numpy())
        elif isinstance(part, np.ndarray):
            add((part.dtype.str, part.shape))
            sha.update(np.ascontiguousarray(part).tobytes())
        elif isinstance(part, dict):
            sha.update(b"{")
            for key, entry in part.items():
                add(key)
                add(entry)
            sha.update(b"}")
        elif isinstance(part, (tuple, list)):
            sha.update(b"[")
            for entry in part:
                add(entry)
            sha.update(b"]")
        elif isinstance(part, np.generic):
            add(np.asarray(part))
        else:
            sha.update(repr(part).encode("utf-8"))
            sha.update(b"\x00")

    add(value)
    return sha.hexdigest()


def rng_state():
    return {
        "python": random.getstate(), "numpy": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
    }


def restore_rng(state):
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch_cpu"])


def resolve_identity(reward_sha, configuration_sha, manifest_sha):
    package = Path(__file__).parent
    source = {p.relative_to(package).as_posix(): hashlib.sha256(
        p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in sorted(package.rglob("*")) if p.is_file()
        and (p.suffix == ".py" or (p.parent.name == "prompts" and p.suffix == ".txt"))}
    return {
        "reward_sha256": reward_sha,
        "configuration_sha256": configuration_sha,
        "scenario_manifest_sha256": manifest_sha,
        "runtime_source_sha256": canonical_digest(source),
        "checkpoint_implementation_sha256": source["checkpoint.py"],
        "rvo2_binary_sha256": file_sha256(rvo2.__file__),
        "runtime": {
            "python": sys.version,
            "torch_backend": torch.__version__,
            **{p: version(p) for p in ("numpy", "torch", "stable-baselines3", "gym", "gymnasium", "pyrvo2")},
            "threads": torch.get_num_threads(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        },
    }


def simulator_fingerprint(env):
    sim = env.env.sim
    agents = [
        tuple(getattr(agent, field) for field in ("px", "py", "vx", "vy", "gx", "gy", "theta", "v_pref", "radius"))
        for agent in (sim.robot, *sim.humans)
    ]
    payload = (
        sim.rand_seed, sim.case_counter, sim.global_time, sim.step_counter, agents,
        sim.last_human_states, sim.observed_human_ids, sim.potential, env.previous_obs,
    )
    if env.environment_profile != H10:
        payload += (env.environment_contract,)
    return fingerprint(payload)


class PilotEnvironment(SACEnvironment):
    """The deployed H10 environment with an action prefix for reconstructing hidden ORCA state."""

    def __init__(self, phase, seed, reward_fn=None, *, reset_observer=None, step_observer=None,
                 scenario_seed=None, environment_profile=H10):
        super().__init__(phase, seed if scenario_seed is None else scenario_seed, reward_fn,
                         environment_profile=environment_profile)
        self.scenario_seed = scenario_seed
        self._scenario_rng = None if scenario_seed is None else np.random.RandomState(scenario_seed).get_state()
        self.reset_observer = reset_observer
        self.step_observer = step_observer
        self.prefix = []
        self.prefix_numpy_rng = []
        self.start_case = None
        self.reconstructing = False

    @contextmanager
    def _simulator_randomness(self):
        if self._scenario_rng is None:
            yield
            return
        learner_rng = np.random.get_state()
        np.random.set_state(self._scenario_rng)
        try:
            yield
        finally:
            self._scenario_rng = np.random.get_state()
            np.random.set_state(learner_rng)

    def reset(self, *, seed=None, options=None):
        sim = self.env.sim
        self.start_case = int(sim.case_counter[sim.phase])
        with self._simulator_randomness():
            result = super().reset(seed=seed if self.scenario_seed is None else (
                None if seed is None else self.scenario_seed
            ), options=options)
        self.prefix.clear()
        self.prefix_numpy_rng.clear()
        if self.reset_observer is not None:
            self.reset_observer(self, result[0])
        return result

    def step(self, action):
        # Global NumPy draws by SAC replay sampling interleave simulator steps.
        with self._simulator_randomness():
            before = np.random.get_state()
            result = super().step(action)
        self.prefix_numpy_rng.append(before)
        self.prefix.append(np.asarray(action, dtype=np.float32).copy())
        if self.step_observer is not None:
            self.step_observer(self, action, result)
        return result


def components(model):
    vec = model.get_env()
    if type(vec) is not DummyVecEnv or vec.num_envs != 1 or type(vec.envs[0]) is not Monitor:
        raise ValueError("Pilot checkpoint requires one DummyVecEnv containing a Monitor")
    monitor = vec.envs[0]
    env = monitor.env
    if (type(env) is not PilotEnvironment or env.env.sim.phase != "train"
            or model.device.type != "cpu" or model.action_noise is not None or model.use_sde
            or model.n_steps != 1
            or model.train_freq.frequency != 1 or model.train_freq.unit.value != "step"
            or monitor.results_writer is not None or model._vec_normalize_env is not None):
        raise ValueError("Unsupported pilot continuation configuration")
    return vec, monitor, env


def advance(model, target, *, horizon, after_update=None):
    """Run SB3's one-step SAC training loop with one fixed cumulative schedule horizon."""
    from cardx.resources import require_physical_execution

    require_physical_execution("learner execution", bucket="train_probe")
    vec, _, _ = components(model)
    if not model.num_timesteps < target <= horizon:
        raise ValueError("Invalid cumulative pilot training boundary")
    _, callback = model._setup_learn(horizon - model.num_timesteps, None, False, "pilot", False)
    callback.on_training_start(locals(), globals())
    while model.num_timesteps < target:
        rollout = model.collect_rollouts(
            vec, train_freq=model.train_freq, action_noise=None, callback=callback,
            learning_starts=model.learning_starts, replay_buffer=model.replay_buffer, log_interval=None,
        )
        if not rollout.continue_training:
            raise RuntimeError("Unexpected pilot callback stop")
        if model.num_timesteps > model.learning_starts and model.gradient_steps > 0:
            attempt = current_attempt()
            if attempt is not None:
                attempt.begin_updates(model.gradient_steps)
            model.train(batch_size=model.batch_size, gradient_steps=model.gradient_steps)
            if attempt is not None:
                attempt.update_iterations_completed += model.gradient_steps
        if after_update is not None:
            after_update(model)
    callback.on_training_end()


def save_checkpoint(model, directory, identity):
    """Save at a completed rollout/update boundary and publish by same-volume rename."""
    vec, monitor, env = components(model)
    if env.environment_profile != H10 and (attempt := current_attempt()) is not None:
        attempt.replay_array_bytes = sum(array.nbytes for array in vars(model.replay_buffer).values()
                                         if isinstance(array, np.ndarray))
    directory = Path(directory)
    if directory.exists():
        raise FileExistsError(directory)
    if env.start_case is None or model._last_obs is None or monitor.needs_reset:
        raise ValueError("Checkpoint requires a live post-rollout environment")
    state = rng_state()
    sim = env.env.sim
    payload = {
        "global_rng": state,
        "start_case": env.start_case, "this_seed": sim.thisSeed,
        "case_counter": dict(sim.case_counter), "effective_seed": sim.rand_seed,
        "prefix": env.prefix, "prefix_numpy_rng": env.prefix_numpy_rng,
        "environment_digest": simulator_fingerprint(env),
        "monitor": {key: getattr(monitor, key) for key in MONITOR_FIELDS},
        "vector": {key: getattr(vec, key) for key in VEC_FIELDS},
        "gym_rng": {
            "env": env._np_random, "env_seed": env._np_random_seed,
            "action": env.action_space._np_random, "observation": env.observation_space._np_random,
            "model_action": model.action_space._np_random, "model_observation": model.observation_space._np_random,
            "inner_env_initialized": "_np_random" in vars(env.env),
            "inner_env": vars(env.env).get("_np_random"),
            "inner_action": vars(env.env.action_space).get("_np_random"),
            "inner_observation": vars(env.env.observation_space).get("_np_random"),
        },
    }
    staging = directory.with_name(f"{directory.name}.{uuid4().hex}.partial")
    staging.mkdir(parents=True)
    try:
        model.save(staging / "model.zip")
        with gzip.open(staging / "replay.pkl.gz", "wb", compresslevel=1) as stream:
            with BufferedWriter(stream) as buffered:
                model.save_replay_buffer(buffered)
        with (staging / "state.pkl").open("xb") as stream:
            pickle.dump(payload, stream, protocol=pickle.HIGHEST_PROTOCOL)
        manifest = {
            "version": SCHEMA_VERSION, "identity": identity,
            "training_steps": model.num_timesteps, "updates": model._n_updates,
            "schedule_horizon": model._total_timesteps,
            "files": {name: file_sha256(staging / name) for name in ("model.zip", "replay.pkl.gz", "state.pkl")},
        }
        (staging / "checkpoint.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for file in staging.iterdir():
            with file.open("r+b") as stream:
                os.fsync(stream.fileno())
        publish_path(staging, directory, replace=os.rename)
        return manifest
    finally:
        restore_rng(state)


def verified_checkpoint(directory, identity, *, model_only=False):
    directory = Path(directory)
    manifest = json.loads((directory / "checkpoint.json").read_text(encoding="utf-8"))
    names = {"model.zip", "replay.pkl.gz", "state.pkl"}
    if (manifest.get("version") != SCHEMA_VERSION or manifest.get("identity") != identity
            or set(manifest.get("files", {})) != names):
        raise ValueError("Incompatible pilot checkpoint version, identity or file inventory")
    for name, expected in manifest["files"].items():
        if model_only and name != "model.zip":
            continue
        if not (directory / name).is_file() or file_sha256(directory / name) != expected:
            raise ValueError(f"Missing or corrupt pilot checkpoint file: {name}")
    return manifest


def load_frozen_model(directory, identity):
    """Load only the trusted policy; no replay, environment prefix or RNG restore."""
    manifest = verified_checkpoint(directory, identity, model_only=True)
    model = SAC.load(Path(directory) / "model.zip", device="cpu")
    if model.num_timesteps != manifest["training_steps"]:
        raise ValueError("Frozen model counters do not match")
    return model


def restore_checkpoint(directory, env, identity):
    """Restore only a trusted pilot checkpoint, rejecting incomplete or incompatible state."""
    started = perf_counter()
    directory = Path(directory)
    if identity.get("environment_contract") != (
        None if env.environment_profile == H10 else env.environment_contract
    ):
        raise ValueError("Checkpoint environment does not match the restoration environment")
    manifest = verified_checkpoint(directory, identity)
    with (directory / "state.pkl").open("rb") as stream:
        payload = pickle.load(stream)
    if env.scenario_seed is not None and payload["this_seed"] != env.scenario_seed:
        raise ValueError("Checkpoint environment seed disagrees with scenario reservation")
    vec = DummyVecEnv([lambda: Monitor(env)])
    model = SAC.load(directory / "model.zip", env=vec, device="cpu", force_reset=False)
    _, monitor, _ = components(model)
    with gzip.open(directory / "replay.pkl.gz", "rb") as stream:
        with BufferedReader(stream) as buffered:
            model.load_replay_buffer(buffered)
    if (model.num_timesteps, model._n_updates, model._total_timesteps) != (
        manifest["training_steps"], manifest["updates"], manifest["schedule_horizon"],
    ):
        raise ValueError("Pilot checkpoint counters do not match")
    sim = env.env.sim
    sim.thisSeed = payload["this_seed"]
    sim.case_counter.update(payload["case_counter"])
    sim.case_counter["train"] = payload["start_case"]
    env.reconstructing = True
    try:
        env.reset()
        states = payload.get("prefix_numpy_rng")
        if states is not None and len(states) != len(payload["prefix"]):
            raise ValueError("Checkpoint action and NumPy prefixes disagree")
        for index, action in enumerate(payload["prefix"]):
            if states is not None:
                if env.scenario_seed is None:
                    np.random.set_state(states[index])
                else:
                    env._scenario_rng = states[index]
            _, _, terminated, truncated, _ = env.step(action)
            if terminated or truncated:
                raise ValueError("Unexpected termination during pilot checkpoint reconstruction")
    finally:
        env.reconstructing = False
    if (sim.rand_seed != payload["effective_seed"]
            or simulator_fingerprint(env) != payload["environment_digest"]
            or model._last_obs is None or not np.array_equal(env.previous_obs, model._last_obs[0])):
        raise ValueError("Pilot checkpoint simulator reconstruction differs")
    for key, value in payload["monitor"].items():
        setattr(monitor, key, value)
    for key, value in payload["vector"].items():
        setattr(vec, key, value)
    state = payload["gym_rng"]
    env._np_random = state["env"]
    env._np_random_seed = state["env_seed"]
    env.action_space._np_random = state["action"]
    env.observation_space._np_random = state["observation"]
    model.action_space._np_random = state["model_action"]
    model.observation_space._np_random = state["model_observation"]
    if state["inner_env_initialized"]:
        env.env._np_random = state["inner_env"]
    env.env.action_space._np_random = state["inner_action"]
    env.env.observation_space._np_random = state["inner_observation"]
    restore_rng(payload["global_rng"])
    if env.environment_profile != H10 and (attempt := current_attempt()) is not None:
        attempt.restore_seconds += perf_counter() - started
    return model


def isolated_evaluation(model, evaluator):
    """Run an evaluation on fresh environments without advancing training RNGs."""
    state = rng_state()
    before = simulator_fingerprint(components(model)[2])
    training_mode = model.policy.training
    started = perf_counter()
    try:
        value = evaluator()
    finally:
        model.policy.set_training_mode(training_mode)
        restore_rng(state)
    if simulator_fingerprint(components(model)[2]) != before:
        raise RuntimeError("Evaluation mutated the live pilot training environment")
    return value, perf_counter() - started


def replay_fingerprint(buffer):
    stop = buffer.buffer_size if buffer.full else buffer.pos
    return fingerprint((buffer.pos, buffer.full, [
        deepcopy(getattr(buffer, name)[:stop])
        for name in ("observations", "next_observations", "actions", "rewards", "dones", "timeouts")
    ]))
