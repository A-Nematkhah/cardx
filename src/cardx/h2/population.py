"""Serial population SAC at the existing Thin-3 frontiers."""
from contextlib import contextmanager
import os
from pathlib import Path
import pickle
from time import perf_counter

import numpy as np

from cardx.checkpoint import (PilotEnvironment, restore_checkpoint, restore_rng,
                              rng_state, save_checkpoint, verified_checkpoint)
from cardx.config import Config
from cardx.environment_profile import environment_contract
from cardx.event_reward import EpisodeCleanSuccessTracker
from cardx.experience.population import PopulationReplay, PopulationView
from cardx.files import file_sha256
from cardx.h2.live_train import build_modular_identity
from cardx.h4.integration import admit_authorized_modular_live, make_modular_event_aware_from_artifact
from cardx.learner import make_sac
from cardx.recording import _link
from cardx.resources import current_attempt, require_physical_execution
from cardx.transitions import read_json, write_json


@contextmanager
def learner_rng(states, cid):
    outer = rng_state()
    try:
        restore_rng(states[cid])
        yield
        states[cid] = rng_state()
    finally:
        restore_rng(outer)


def run_cycles(models, states, pool, target, collect, update, attempt, *, matched=True):
    """One collection step per active arm, then m iterations each on that snapshot."""
    if type(matched) is not bool or (hasattr(pool, "method") and pool.method.endswith("m") != matched):
        raise ValueError("Update clock differs from replay method")
    ages = {model.num_timesteps for model in models.values()}
    if len(ages) != 1 or target <= min(ages) or len({id(m) for m in models.values()}) != len(models):
        raise ValueError("Invalid active population frontier")
    started = {k: m._n_updates for k, m in models.items()}
    for age in range(ages.pop(), target):
        before = pool.total
        for cid, model in models.items():
            with learner_rng(states, cid):
                collect(cid, model)
            if model.num_timesteps != age + 1:
                raise ValueError("Own interaction clock diverged")
        count = pool.total - before
        if count != len(models):
            raise ValueError("Population publication mismatch")
        count = count if matched else 1
        for cid, model in models.items():
            with learner_rng(states, cid):
                previous = model._n_updates
                attempt.begin_updates(count)
                update(model, count)
                if model._n_updates != previous + count or model.num_timesteps != age + 1:
                    raise ValueError("SAC update clock diverged")
                attempt.update_iterations_completed += count
    return {k: m._n_updates - started[k] for k, m in models.items()}


def save_pool(pool, path):
    with path.open("xb") as stream:
        pickle.dump(pool, stream, protocol=5)
        stream.flush()
        os.fsync(stream.fileno())
    return file_sha256(path)


def load_pool(path, digest, *, campaign, contract):
    # Trusted local snapshots only. Digest must come from the settled stage receipt.
    if file_sha256(path) != digest:
        raise ValueError("Population snapshot digest mismatch")
    with path.open("rb") as stream:
        pool = pickle.load(stream)
    if pool.campaign != campaign or pool.contract != contract:
        raise ValueError("Cross-campaign or cross-environment replay")
    pool.validate_columns()
    return pool


def _environment(cfg, scenario, reward, seed):
    env = PilotEnvironment("train", cfg.seed, reward, scenario_seed=seed,
                           environment_profile=cfg.environment_profile)
    env.env.sim.case_counter["train"] = scenario.get("train_start_case", 0)
    env._clean_tracker = EpisodeCleanSuccessTracker()
    return env


def _warmup(pool, cfg, reward, seed, steps):
    env = _environment(cfg, {}, reward, seed)
    try:
        env.action_space.seed(seed)
        obs, _ = env.reset(seed=seed)
        for _ in range(steps):
            action = env.action_space.sample()
            low, high = env.action_space.low, env.action_space.high
            normalized = 2 * (action - low) / (high - low) - 1
            nxt, _, term, trunc, info = env.step(action)
            pool.append("warmup", obs, action, normalized, nxt, info["cardx_canonical_events_v1"])
            obs = env.reset()[0] if term or trunc else nxt
    finally:
        env.close()


def _capture(env, action, result):
    if not env.reconstructing:
        result[-1]["population_action"] = np.asarray(action).copy()


def _restore_pool(auth, specs, previous, contract):
    campaign = auth.get("parent_campaign_sha256") or auth["authorization_sha256"]
    generation = auth.get("xai_generation_child", 1)
    if previous is None:
        if generation != 1:
            raise ValueError("Missing prior generation replay")
        return PopulationReplay(specs, capacity=1_000_000, contract=contract, campaign=campaign)
    pool = load_pool(Path(previous["path"]), previous["sha256"], campaign=campaign, contract=contract)
    if previous["generation"] != pool.generation:
        raise ValueError("Snapshot generation changed")
    if generation == pool.generation:
        pool.bind(specs, contract=contract, campaign=campaign)
    elif generation == pool.generation + 1:
        reference = previous.get("development_selected")
        if set(previous["members"]) != {reference} or previous["step"] != auth.get("literature", {}).get("full", 300_000):
            raise ValueError("Missing full-horizon development reference")
        attempt = current_attempt()
        pool.replace(specs, reference=reference, guard=attempt.guard if attempt else None)
    else:
        raise ValueError("Nonconsecutive population generation")
    return pool


def train_stage(root, auth, active, prior, target, previous, warmup):
    require_physical_execution("population SAC", bucket="train_probe")
    attempt = current_attempt()
    if attempt is None:
        raise PermissionError("Population SAC requires a budget reservation")
    entries = auth["modular_by_candidate"]
    specs = {k: admit_authorized_modular_live(authorization=auth, modular_artifact=v["artifact"],
                                               candidate_id=k) for k, v in entries.items()}
    configs = {k: Config(**v["config"]) for k, v in auth["candidate_configs"].items()}
    profiles = {c.environment_profile for c in configs.values()}
    if len(profiles) != 1 or set(specs) != set(configs) or not set(active) <= set(specs):
        raise ValueError("Incompatible population")
    if prior and (not previous or previous["step"] != prior):
        raise ValueError("Population frontier age mismatch")
    pool = _restore_pool(auth, specs, previous, environment_contract(profiles.pop()))
    if prior and (pool.generation != previous["generation"] or not set(active) <= set(previous["members"])):
        raise ValueError("Unexpected promoted member")
    if bool(warmup) != (pool.total == 0):
        raise ValueError("Common warm-up may run once only")
    def reward_for(cid):
        entry = entries[cid]
        return make_modular_event_aware_from_artifact(entry["artifact"], reward_id=specs[cid].reward_id,
                                                      expected_identity=entry["identity"])

    return _train_bound_stage(root, auth, active, prior, target, previous, warmup,
                              configs, pool, reward_for, attempt)


def _train_bound_stage(root, auth, active, prior, target, previous, warmup,
                       configs, pool, reward_for, attempt, *, paired=False):
    """Run one authorized stage with either ring layout and the same SAC checkpoint codec."""
    generation = 1 if paired else pool.generation
    environments, checkpoint_restores = [], {}
    models, states, callbacks, identities = {}, {}, {}, {}
    outer = rng_state()
    try:
        for cid in active:
            cfg, entry = configs[cid], auth["modular_by_candidate"][cid]
            details = auth["candidate_configs"][cid]
            scenario = details["scenario"]
            identity = build_modular_identity(cfg, entry["identity"], scenario)
            identity.update(population_campaign=pool.campaign, population_candidate=cid,
                            generation=generation, population_authorization=auth["authorization_sha256"])
            identities[cid] = identity
            reward = reward_for(cid)
            ring = pool.ring(cid) if paired else pool
            if warmup and not pool.total:
                _warmup(pool, cfg, reward, auth["warmup_seed"], warmup)
            env = _environment(cfg, scenario, reward, scenario["train_env_seed"])
            environments.append(env)
            env.step_observer = _capture
            if prior:
                member = previous["members"][cid]
                directory = Path(member["checkpoint_directory"])
                if file_sha256(directory / "checkpoint.json") != member["checkpoint_digest"]:
                    raise ValueError("Mismatched population checkpoint")
                restore_started = perf_counter() if paired else None
                model = restore_checkpoint(directory, env, identity)
                model.replay_buffer.bind(ring, cid)
                if model._n_updates != member["updates"]:
                    raise ValueError("Restored update count mismatch")
                if paired:
                    checkpoint_restores[cid] = dict(seconds=perf_counter()-restore_started,
                                                    restored_steps=model.num_timesteps,
                                                    restored_updates=model._n_updates)
            else:
                model = make_sac(env, cfg, replay_buffer_class=PopulationView)
                seed = int(scenario["learner_seed"])
                model.set_random_seed(seed)
                model.learning_starts = 0  # common exploration already paid
                model.replay_buffer.bind(ring, cid, seed)
            if model.num_timesteps != prior:
                raise ValueError("Restored age mismatch")
            models[cid] = model
            _, callback = model._setup_learn(details["horizon"] - prior, None, False, "population", False)
            callback.on_training_start({"self": model}, globals())
            callbacks[cid], states[cid] = callback, rng_state()

        auditing = bool(auth.get("qualification_approval"))
        if auditing:
            import hashlib

            def evidence(model):
                result = {}
                for name in ("actor", "critic"):
                    network = getattr(model, name)
                    digest = hashlib.sha256()
                    for parameter in network.parameters():
                        digest.update(parameter.detach().cpu().numpy().tobytes())
                    result[name] = digest.hexdigest()
                    result[name + "_steps"] = sorted({int(s["step"]) for s in network.optimizer.state.values()})
                return result

            before = {cid: evidence(m) for cid, m in models.items()}
            for m in models.values():
                m.replay_buffer.sample_counts = np.zeros(4, dtype=np.int64)

        def collect(cid, model):
            rollout = model.collect_rollouts(model.get_env(), train_freq=model.train_freq,
                                             action_noise=None, callback=callbacks[cid], learning_starts=0,
                                             replay_buffer=model.replay_buffer, log_interval=None)
            if not rollout.continue_training:
                raise RuntimeError("Population rollout interrupted")

        def update(model, count):
            model.train(batch_size=model.batch_size, gradient_steps=count)
            if paired and any(not np.isfinite(model.logger.name_to_value.get(key, 0.))
                              for key in ("train/actor_loss", "train/critic_loss", "train/ent_coef_loss")):
                raise ValueError("Nonfinite SAC loss")

        cycles_started = perf_counter() if paired else None
        updates = run_cycles(models, states, pool, target, collect, update, attempt,
                             matched=not paired or pool.method.endswith("m"))
        cycles_seconds = perf_counter()-cycles_started if paired else None
        snapshot = root / "population" / str(target)
        snapshot.mkdir(parents=True, exist_ok=False)
        path = snapshot / "pool.pkl"
        digest = save_pool(pool, path)
        members = {}
        for cid, model in models.items():
            candidate = root / "candidates" / cid
            directory = candidate / "checkpoints" / f"population_{target}"
            with learner_rng(states, cid):
                callbacks[cid].on_training_end()
                save_checkpoint(model, directory, identities[cid])
            verified_checkpoint(directory, identities[cid])
            members[cid] = dict(checkpoint_directory=str(directory), updates=model._n_updates,
                                checkpoint_digest=file_sha256(directory / "checkpoint.json"))
        record = dict(path=str(path), sha256=digest, members=members, generation=generation,
                      total=pool.total, step=target, update_deltas=updates, warmup=warmup)
        if paired:
            record.update(checkpoint_restores=checkpoint_restores, cycle_wall_seconds=cycles_seconds)
        from cardx.learner import population_sac
        gradient_steps = 1 if paired and not pool.method.endswith("m") else len(active)
        record["sac_resolved"] = {cid: population_sac(configs[cid], gradient_steps) for cid in active}
        if "seed_block" in auth:
            from cardx.h4.reward_similarity import similarity_report
            record["reward_similarity"] = similarity_report(pool)
        if auditing:
            record["audit"] = {cid: dict(before=before[cid], after=evidence(m),
                                         restored=bool(prior), reward_digest=pool.hashes[cid],
                                         samples_by_source=m.replay_buffer.sample_counts.tolist(),
                                         raw_std=float(pool.raw[cid][:len(pool)].std()),
                                         labels_sha256=hashlib.sha256(pool.training[cid][:len(pool)].tobytes()).hexdigest())
                               for cid, m in models.items()}
        # No stage is consumable until the whole receipt has settled in BudgetJournal.
        for cid, member in members.items():
            candidate = root / "candidates" / cid
            write_json(candidate / "run.json", {"identity": identities[cid]})
            _link(candidate, Path(member["checkpoint_directory"]), {"step": target, "head": digest})
        return record
    finally:
        for model in models.values():
            model.replay_buffer.pool = None
        try:
            for env in environments:
                env.close()
        finally:
            restore_rng(outer)
