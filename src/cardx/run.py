"""Run and account for a recorded native, numeric, or event-aware SAC experiment."""
from contextlib import contextmanager
from hashlib import sha256
from time import perf_counter, process_time
from uuid import uuid4

import torch

from cardx.environment_profile import H10, environment_contract
from cardx.checkpoint import (
    PilotEnvironment, advance, load_frozen_model, resolve_identity, restore_checkpoint, restore_rng, rng_state,
)
from cardx.config import Config
from cardx.evaluation import evaluate
from cardx.event_reward import (
    EVENT_AWARE_REWARD_IDS,
    REWARD_ABI,
    REFERENCE_REWARD_ID,
    EpisodeCleanSuccessTracker,
    event_aware_reward_identity,
    make_event_aware_reward,
)
from cardx.files import atomic_write_text
from cardx.h4.handwritten import HANDWRITTEN_MODE, handwritten_reward
from cardx.learner import make_sac, resolved_sac
from cardx.recording import TrainingObserver, checkpoint_link, publish_checkpoint, recover_checkpoint_publication
from cardx.resources import current_attempt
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


def _resolve_reward(source, reward_mode, reward_id):
    """Return (reward_fn, digest, reward_kind, reward_meta)."""
    if reward_mode == HANDWRITTEN_MODE:
        if source is not None or reward_id is not None:
            raise ValueError("The fixed A7 handwritten reward does not accept a source or reward ID")
        reward = handwritten_reward()
        meta = reward.identity
        return reward, meta["composer_sha256"], HANDWRITTEN_MODE, meta
    if reward_mode not in (None, "native", "numeric", REWARD_ABI):
        raise ValueError("Unknown reward mode")
    if reward_mode == "numeric" and source is None:
        raise ValueError("Numeric reward requires a reward file")
    if source is not None and (reward_mode in ("native", REWARD_ABI) or reward_id is not None):
        raise ValueError("Conflicting reward source and mode")
    from cardx.independent_panel_rewards import INDEPENDENT_PANEL_REWARD_IDS

    supported_event_ids = EVENT_AWARE_REWARD_IDS | INDEPENDENT_PANEL_REWARD_IDS
    if reward_id is not None and (reward_mode in ("native", "numeric") or reward_id not in supported_event_ids):
        raise ValueError("Incompatible event reward ID")
    if reward_mode == REWARD_ABI or (reward_mode is None and reward_id in supported_event_ids):
        rid = reward_id or REFERENCE_REWARD_ID
        reward = make_event_aware_reward(rid)
        identity = event_aware_reward_identity(rid)
        return reward, identity["composer_sha256"], REWARD_ABI, {
            "reward_abi": REWARD_ABI,
            "reward_id": rid,
            **identity,
        }
    if source is not None:
        reward = compile_numeric_reward(source)
        digest = sha256(source.encode()).hexdigest()
        return reward, digest, "numeric", {"reward_abi": "numeric_flat_v1"}
    digest = sha256(b"native simulator reward").hexdigest()
    return None, digest, "native", {"reward_abi": "native"}


def _reward_and_identity(config, source, *, reward_mode=None, reward_id=None, scenario_contract=None):
    reward, digest, kind, meta = _resolve_reward(source, reward_mode, reward_id)
    fields = config.fields()
    default_scenario = {
        "train_seed": config.seed, "train_max_resets": config.steps + 1,
        "validation_seed": config.validation_seed, "validation_start_case": config.validation_start_case,
        "validation_episodes": config.validation_episodes,
    }
    identity = resolve_identity(digest, canonical_digest(fields), canonical_digest(
        default_scenario if scenario_contract is None else scenario_contract
    ))
    if scenario_contract is not None:
        identity["runtime"]["device"] = "cpu"
    if config.environment_profile != H10:
        identity["environment_contract"] = environment_contract(config.environment_profile)
    return reward, identity, kind, meta


def _settings(root):
    run = read_json(root / "run.json")
    config = Config(**run["configuration"])
    kind = run.get("reward", "native")
    source = None
    reward_mode = None
    reward_id = None
    if kind not in ("numeric", "native", REWARD_ABI, HANDWRITTEN_MODE):
        raise ValueError("Unknown stored reward mode")
    if kind == "numeric":
        source = (root / "reward.txt").read_text(encoding="utf-8")
    elif kind == REWARD_ABI:
        reward_mode = REWARD_ABI
        reward_id = run.get("reward_id", REFERENCE_REWARD_ID)
    elif kind == HANDWRITTEN_MODE:
        reward_mode = HANDWRITTEN_MODE
        if run.get("reward_meta") != _resolve_reward(None, kind, None)[3]:
            raise ValueError("Stored A7 handwritten reward identity differs")
    return config, source, run["identity"], reward_mode, reward_id


def _receipt(root, phase, data, clock, *, path=None):
    summary = {
        "phase": phase, "wall_seconds": perf_counter() - clock[0],
        "process_cpu_seconds": process_time() - clock[1], **data,
    }
    if path is None:
        folder = root / "resources"
        folder.mkdir(exist_ok=True)
        path = folder / f"{phase}-{uuid4().hex}.json"
    write_json(path, summary)
    return summary


def train(
    root,
    *,
    config_file=None,
    reward_file=None,
    resume=False,
    until=None,
    panels=None,
    reward_mode=None,
    reward_id=None,
):
    """Train one recorded SAC run. The fixed A7 mode requires an active budget reservation."""
    from cardx.resources import require_physical_execution

    require_physical_execution("learner execution", bucket="train_probe")
    clock = perf_counter(), process_time()
    if resume:
        if reward_mode is not None or reward_id is not None:
            raise ValueError("Resume uses the stored reward mode and ID")
        config, source, expected, reward_mode, reward_id = _settings(root)
        if config_file is not None or reward_file is not None:
            raise ValueError("Resume uses the configuration and reward stored in the run")
    else:
        if config_file is None:
            raise ValueError("A new run requires --config")
        config = Config.load(config_file)
        source = reward_file.read_text(encoding="utf-8") if reward_file is not None else None
        if reward_mode == REWARD_ABI and source is not None:
            raise ValueError("event_aware_v1 does not use a numeric reward source file")
        if reward_file is not None and reward_mode is None:
            reward_mode = "numeric"
        if reward_mode is None and source is None:
            reward_mode = "native"
    if reward_mode == HANDWRITTEN_MODE and current_attempt() is None:
        raise PermissionError("A7 handwritten training requires a resource reservation")
    target = config.steps if until is None else until
    if not 0 < target <= config.steps:
        raise ValueError("Training boundary must be positive and within the fixed horizon")
    if panels is not None:
        panels.authorize("train", config.seed, 0, config.steps + 1)

    with deterministic_cpu(config.threads):
        reward, identity, kind, meta = _reward_and_identity(
            config, source, reward_mode=reward_mode, reward_id=reward_id,
        )
        if resume and identity != expected:
            raise ValueError("Incompatible run identity")
        if not resume:
            root.mkdir(parents=True, exist_ok=False)
        with writer_lock(root):
            if not resume:
                if source is not None:
                    atomic_write_text(root / "reward.txt", source)
                payload = {
                    "configuration": config.fields(),
                    "identity": identity,
                    "reward": kind,
                    "reward_meta": meta,
                }
                if kind in (REWARD_ABI, HANDWRITTEN_MODE):
                    payload["reward_id"] = meta["reward_id"]
                    payload["reward_abi"] = REWARD_ABI
                    write_json(root / "reward_event_aware.json", meta)
                write_json(root / "run.json", payload)
                write_json(root / "sac_resolved.json", resolved_sac(config))
            return _advance_run(root, config, reward, identity, target, clock, panels,
                                track_restore=kind == HANDWRITTEN_MODE)


def _advance_run(root, config, reward, identity, target, clock, panels=None, *, track_restore=False):
    env = PilotEnvironment("train", config.seed, reward, environment_profile=config.environment_profile)
    if reward is not None and getattr(reward, "abi", None) == REWARD_ABI:
        env._clean_tracker = EpisodeCleanSuccessTracker()
    def record_reset(environment, observation):
        if panels is not None:
            panels.observe("train", environment, observation)
    env.reset_observer = record_reset
    try:
        recovery = recover_checkpoint_publication(root, identity)
        checkpoint = root / "checkpoint_link.json"
        if checkpoint.is_file():
            parent, cursor = checkpoint_link(root)
            restore_started = perf_counter()
            try:
                model = restore_checkpoint(parent, env, identity)
            finally:
                if track_restore and config.environment_profile == H10:
                    current_attempt().restore_seconds += perf_counter() - restore_started
        else:
            cursor = EMPTY if (root / "transitions" / "manifest.json").is_file() else None
            model = make_sac(env, config)
        start, updates = model.num_timesteps, model._n_updates
        checkpoint_seconds = 0.0
        committed = 0
        if recovery is not None and target == start:
            return _receipt(root, "training", {
                "start_step": start, "end_step": start, "environment_steps": 0, "optimizer_updates": 0,
                "checkpoint_seconds": 0.0, "recovery": recovery,
            }, clock)
        if target <= start:
            raise ValueError("Training boundary must follow the committed checkpoint")
        with open_recorder(root / "transitions", identity, shard_size=config.shard_size, resume_cursor=cursor) as recorder:
            observer = TrainingObserver(recorder)
            if start:
                observer.reset(env, env.previous_obs)
            def on_reset(environment, observation):
                record_reset(environment, observation)
                observer.reset(environment, observation)
            env.reset_observer = on_reset
            env.step_observer = observer.step
            while model.num_timesteps < target:
                boundary = min(target, (model.num_timesteps // config.checkpoint_every + 1) * config.checkpoint_every)
                advance(model, boundary, horizon=config.steps)
                checkpoint_started = perf_counter()
                try:
                    publish_checkpoint(model, root, identity, recorder)
                finally:
                    elapsed = perf_counter() - checkpoint_started
                    checkpoint_seconds += elapsed
                    attempt = current_attempt()
                    if attempt is not None:
                        attempt.checkpoint_seconds += elapsed
                attempt = current_attempt()
                if attempt is not None:
                    attempt.mark_committed(train_probe=boundary - start - committed)
                    committed = boundary - start
        return _receipt(root, "training", {
            "start_step": start, "end_step": target, "environment_steps": target - start,
            "optimizer_updates": model._n_updates - updates,
            "checkpoint_seconds": checkpoint_seconds,
        }, clock)
    finally:
        env.close()


def validate(root, *, frozen=False, panels=None, event_sink=None):
    state = rng_state()
    try:
        return _validate(root, frozen=frozen, panels=panels, event_sink=event_sink)
    finally:
        restore_rng(state)


def validate_checkpoint(
    root,
    checkpoint_dir,
    *,
    episodes=None,
    start_case=None,
    panels=None,
    event_sink=None,
    receipt_path=None,
    evaluation_binding=None,
    max_episode_steps=None,
):
    """Policy-only evaluation of an explicit verified checkpoint directory.

    Does not mutate ``checkpoint_link.json``. Intended for multi-boundary RQ-2
    evaluation so older policies are not silently replaced by the latest link.
    """
    state = rng_state()
    try:
        return _validate_checkpoint(
            root, checkpoint_dir, episodes=episodes, start_case=start_case,
            panels=panels, event_sink=event_sink, receipt_path=receipt_path,
            evaluation_binding=evaluation_binding,
            max_episode_steps=max_episode_steps,
        )
    finally:
        restore_rng(state)


def _validate(root, *, frozen=False, panels=None, event_sink=None):
    clock = perf_counter(), process_time()
    config, source, expected, reward_mode, reward_id = _settings(root)
    if panels is not None:
        panels.authorize("development", config.validation_seed, config.validation_start_case, config.validation_episodes)
    with deterministic_cpu(config.threads):
        reward, identity, _, _ = _reward_and_identity(
            config, source, reward_mode=reward_mode, reward_id=reward_id,
        )
        if identity != expected:
            raise ValueError("Incompatible run identity")
        path, cursor = checkpoint_link(root)
        env = None if frozen else PilotEnvironment("train", config.seed, reward,
                                                    environment_profile=config.environment_profile)
        started = perf_counter()
        try:
            model = load_frozen_model(path, identity) if frozen else restore_checkpoint(path, env, identity)
            restore_seconds = perf_counter() - started
            rows, rollout_seconds = evaluate(model, config.validation_seed, config.validation_episodes,
                                              start_case=config.validation_start_case, frozen=frozen,
                                              panels=panels, event_sink=event_sink,
                                              **({"environment_profile": config.environment_profile}
                                                 if config.environment_profile != H10 else {}))
        finally:
            if env is not None:
                env.close()
    steps = sum(row["steps"] for row in rows)
    result = _receipt(root, "validation", {
        "checkpoint_step": cursor["step"], "rollout_seconds": rollout_seconds,
        "environment_steps": steps,
        **({"restore_seconds": restore_seconds, "evaluation_mode": "policy_only" if frozen else "full"}
           if frozen or panels is not None or event_sink is not None else {}),
        "success_rate": sum(row["success"] for row in rows) / len(rows),
        "collision_rate": sum(row["collision"] for row in rows) / len(rows),
        "episodes": rows,
    }, clock)
    attempt = current_attempt()
    if attempt is not None:
        attempt.mark_committed(development=steps)
    return result


def _validate_checkpoint(root, checkpoint_dir, *, episodes=None, start_case=None, panels=None, event_sink=None,
                         receipt_path=None, evaluation_binding=None, max_episode_steps=None):
    from pathlib import Path
    from cardx.checkpoint import verified_checkpoint

    clock = perf_counter(), process_time()
    if receipt_path is not None and receipt_path.exists():
        raise FileExistsError(receipt_path)
    config, source, expected, reward_mode, reward_id = _settings(root)
    scenario_contract = read_json(root / "run.json").get("scenario_contract")
    episodes = config.validation_episodes if episodes is None else int(episodes)
    start_case = config.validation_start_case if start_case is None else int(start_case)
    if panels is not None:
        panels.authorize("development", config.validation_seed, start_case, episodes)
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, source, reward_mode=reward_mode, reward_id=reward_id,
            scenario_contract=scenario_contract,
        )
        if identity != expected:
            raise ValueError("Incompatible run identity")
        checkpoint_dir = Path(checkpoint_dir)
        manifest = verified_checkpoint(checkpoint_dir, identity, model_only=True)
        if evaluation_binding is not None and evaluation_binding != {
            "policy_sha256": manifest["files"]["model.zip"],
            "checkpoint_step": manifest["training_steps"],
            "scenario_manifest_sha256": identity["scenario_manifest_sha256"],
        }:
            raise ValueError("Evaluation journal binding differs from the verified checkpoint")
        # Do not touch checkpoint_link.json.
        link_before = None
        link_path = root / "checkpoint_link.json"
        if link_path.is_file():
            link_before = link_path.read_bytes()
        started = perf_counter()
        model = load_frozen_model(checkpoint_dir, identity)
        restore_seconds = perf_counter() - started
        # Force factual safety-event observation for EpisodeCleanSuccess.
        rows, rollout_seconds = evaluate(
            model, config.validation_seed, episodes,
            start_case=start_case, frozen=True, panels=panels,
            event_sink=event_sink if event_sink is not None else (lambda _e: None),
            **({"max_episode_steps": max_episode_steps} if max_episode_steps is not None else {}),
            **({"environment_profile": config.environment_profile}
               if config.environment_profile != H10 else {}),
        )
        if link_path.is_file():
            if link_before != link_path.read_bytes():
                raise RuntimeError("Checkpoint-specific evaluation mutated checkpoint_link.json")
    steps = sum(row["steps"] for row in rows)
    result = _receipt(root, "validation_checkpoint", {
        "checkpoint_dir": checkpoint_dir.as_posix(),
        "checkpoint_step": manifest["training_steps"],
        "checkpoint_updates": manifest["updates"],
        "rollout_seconds": rollout_seconds,
        "restore_seconds": restore_seconds,
        "evaluation_mode": "policy_only_explicit_checkpoint",
        "environment_steps": steps,
        "success_rate": sum(row["success"] for row in rows) / len(rows),
        "collision_rate": sum(row["collision"] for row in rows) / len(rows),
        "episode_clean_success_rate": sum(row.get("episode_clean_success", row.get("clean_success", False)) for row in rows) / len(rows),
        "episodes": rows,
        "checkpoint_link_mutated": False,
        **({"evaluation_binding": evaluation_binding} if evaluation_binding is not None else {}),
    }, clock, path=receipt_path)
    attempt = current_attempt()
    if attempt is not None:
        attempt.mark_committed(development=steps)
    return result
