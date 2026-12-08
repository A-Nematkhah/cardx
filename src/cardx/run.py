"""Run and account for a recorded native or numeric-reward SAC experiment."""
from contextlib import contextmanager
from dataclasses import asdict
from hashlib import sha256
from time import perf_counter, process_time
from uuid import uuid4

from stable_baselines3 import SAC
import torch

from cardx.checkpoint import PilotEnvironment, advance, resolve_identity, restore_checkpoint, restore_rng, rng_state
from cardx.config import Config
from cardx.evaluation import evaluate
from cardx.files import atomic_write_text
from cardx.recording import TrainingObserver, checkpoint_link, publish_checkpoint
from cardx.reward import compile_numeric_reward
from cardx.scenarios import canonical_digest
from cardx.transitions import EMPTY, open_recorder, read_json, write_json, writer_lock


@contextmanager
def deterministic_cpu(threads):
    previous_threads = torch.get_num_threads()
    previous_mode = torch.are_deterministic_algorithms_enabled()
    previous_warn = torch.is_deterministic_algorithms_warn_only_enabled()
    torch.set_num_threads(threads)
    torch.use_deterministic_algorithms(True)
    try:
        yield
    finally:
        torch.use_deterministic_algorithms(previous_mode, warn_only=previous_warn)
        torch.set_num_threads(previous_threads)


def _reward_and_identity(config, source):
    reward = compile_numeric_reward(source) if source is not None else None
    digest = sha256((source if source is not None else "native simulator reward").encode()).hexdigest()
    fields = asdict(config)
    return reward, resolve_identity(digest, canonical_digest(fields), canonical_digest({
        "train_seed": config.seed, "train_max_resets": config.steps + 1,
        "validation_seed": config.validation_seed, "validation_start_case": config.validation_start_case,
        "validation_episodes": config.validation_episodes,
    }))


def _settings(root):
    run = read_json(root / "run.json")
    config = Config(**run["configuration"])
    source = (root / "reward.txt").read_text(encoding="utf-8") if run["reward"] == "numeric" else None
    return config, source, run["identity"]


def _receipt(root, phase, data, clock):
    summary = {
        "phase": phase, "wall_seconds": perf_counter() - clock[0],
        "process_cpu_seconds": process_time() - clock[1], **data,
    }
    folder = root / "resources"
    folder.mkdir(exist_ok=True)
    write_json(folder / f"{phase}-{uuid4().hex}.json", summary)
    return summary


def train(root, *, config_file=None, reward_file=None, resume=False, until=None):
    clock = perf_counter(), process_time()
    if resume:
        config, source, expected = _settings(root)
        if config_file is not None or reward_file is not None:
            raise ValueError("Resume uses the configuration and reward stored in the run")
    else:
        if config_file is None:
            raise ValueError("A new run requires --config")
        config = Config.load(config_file)
        source = reward_file.read_text(encoding="utf-8") if reward_file is not None else None
    target = config.steps if until is None else until
    if not 0 < target <= config.steps:
        raise ValueError("Training boundary must be positive and within the fixed horizon")

    with deterministic_cpu(config.threads):
        reward, identity = _reward_and_identity(config, source)
        if resume and identity != expected:
            raise ValueError("Incompatible run identity")
        if not resume:
            root.mkdir(parents=True, exist_ok=False)
        with writer_lock(root):
            if not resume:
                if source is not None:
                    atomic_write_text(root / "reward.txt", source)
                write_json(root / "run.json", {
                    "configuration": asdict(config), "identity": identity,
                    "reward": "numeric" if source is not None else "native",
                })
            return _advance_run(root, config, reward, identity, target, clock)


def _advance_run(root, config, reward, identity, target, clock):
    env = PilotEnvironment("train", config.seed, reward)
    try:
        checkpoint = root / "checkpoint_link.json"
        if checkpoint.is_file():
            parent, cursor = checkpoint_link(root)
            model = restore_checkpoint(parent, env, identity)
        else:
            cursor = EMPTY if (root / "transitions" / "manifest.json").is_file() else None
            model = SAC("MlpPolicy", env, seed=config.seed, device="cpu")
        start, updates = model.num_timesteps, model._n_updates
        checkpoint_seconds = 0.0
        if target <= start:
            raise ValueError("Training boundary must follow the committed checkpoint")
        with open_recorder(root / "transitions", identity, shard_size=config.shard_size, resume_cursor=cursor) as recorder:
            observer = TrainingObserver(recorder)
            if start:
                observer.reset(env, env.previous_obs)
            env.reset_observer = observer.reset
            env.step_observer = observer.step
            while model.num_timesteps < target:
                boundary = min(target, (model.num_timesteps // config.checkpoint_every + 1) * config.checkpoint_every)
                advance(model, boundary, horizon=config.steps)
                checkpoint_started = perf_counter()
                publish_checkpoint(model, root, identity, recorder)
                checkpoint_seconds += perf_counter() - checkpoint_started
        return _receipt(root, "training", {
            "start_step": start, "end_step": target, "environment_steps": target - start,
            "optimizer_updates": model._n_updates - updates,
            "checkpoint_seconds": checkpoint_seconds,
        }, clock)
    finally:
        env.close()


def validate(root):
    state = rng_state()
    try:
        return _validate(root)
    finally:
        restore_rng(state)


def _validate(root):
    clock = perf_counter(), process_time()
    config, source, expected = _settings(root)
    with deterministic_cpu(config.threads):
        reward, identity = _reward_and_identity(config, source)
        if identity != expected:
            raise ValueError("Incompatible run identity")
        path, cursor = checkpoint_link(root)
        env = PilotEnvironment("train", config.seed, reward)
        try:
            model = restore_checkpoint(path, env, identity)
            rows, rollout_seconds = evaluate(model, config.validation_seed, config.validation_episodes,
                                              start_case=config.validation_start_case)
        finally:
            env.close()
    return _receipt(root, "validation", {
        "checkpoint_step": cursor["step"], "rollout_seconds": rollout_seconds,
        "environment_steps": sum(row["steps"] for row in rows),
        "success_rate": sum(row["success"] for row in rows) / len(rows),
        "collision_rate": sum(row["collision"] for row in rows) / len(rows),
        "episodes": rows,
    }, clock)
