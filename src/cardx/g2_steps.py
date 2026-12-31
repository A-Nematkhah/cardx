"""Bounded G2 phase implementations. The fixture uses scripted transitions and no gradients."""
from contextlib import contextmanager
import json
from time import perf_counter

import numpy as np

from cardx.event_reward import CanonicalEvents, fixed_task_reward
from cardx.g2_campaign import require
from cardx.g2_grant import protocol
from cardx.gazebo import Jackal
from cardx.resources import account_reset, account_step
from cardx.scenarios import canonical_digest


def fixed(pre, action, post, events):
    return fixed_task_reward(events)[0]


class Stream:
    def __init__(self, env, bucket, seed, fixture):
        self.env, self.bucket, self.seed, self.fixture = env, bucket, seed, fixture
        self.obs = None

    def reset(self):
        if self.fixture:
            account_step(self.bucket)
            account_reset("val" if self.bucket == "development" else "train")
        self.obs, _ = self.env.reset(seed=self.seed)
        require(self.obs.shape == (118,) and np.isfinite(self.obs).all(), "Invalid reset")
        return self.obs

    def step(self, action):
        if self.fixture:
            account_step(self.bucket)
        pre = self.obs
        post, value, term, trunc, info = self.env.step(action)
        require(np.isfinite(post).all() and np.isfinite(value), "Nonfinite transition")
        event = CanonicalEvents(**info["cardx_canonical_events_v1"])
        require((term, trunc) == (event.terminated, event.truncated), "Inconsistent event")
        self.obs = None if term or trunc else post
        return pre, action, post, event


@contextmanager
def stream(profile, bucket, seed, fixture):
    if fixture:
        from cardx.gazebo_fixture import environment
        env = environment(Jackal(count=profile.count, horizon=2))
        try:
            yield Stream(env, bucket, seed, True)
        finally:
            env.close()
    else:
        from cardx.g2_live import live_environment
        with live_environment(profile, fixed, bucket, seed) as env:
            yield Stream(env, bucket, seed, False)


def policy(env, seed, fixture):
    if fixture:
        return None
    from stable_baselines3 import SAC
    from stable_baselines3.common.logger import configure
    from cardx.learner import explicit_sac_kwargs
    options = explicit_sac_kwargs()
    options.update(buffer_size=1500)
    model = SAC("MlpPolicy", env, device="cpu", seed=seed, **options)
    model.set_logger(configure(folder=None, format_strings=[]))
    return model


def act(model, obs, deterministic=True):
    if model is None:
        return np.array([1., 0.], dtype=np.float32)
    action, _ = model.predict(obs, deterministic=deterministic)
    require(np.isfinite(action).all(), "Nonfinite action")
    return action


def reward(row, spec):
    if spec is None:
        return fixed(*row), {}
    from cardx.h4.composer import compose_modular_reward
    return compose_modular_reward(*row, spec=spec)


def insert(model, row, spec):
    value, _ = reward(row, spec)
    require(np.isfinite(value), "Nonfinite candidate reward")
    if model is not None:
        pre, action, post, event = row
        model.replay_buffer.add(pre[None], post[None], action[None], np.array([value]),
                                np.array([event.terminated or event.truncated]),
                                [{"TimeLimit.truncated": event.truncated}])


def train(stream_, model, spec, count, utd, attempt):
    for _ in range(count):
        attempt.guard()
        obs = stream_.reset() if stream_.obs is None else stream_.obs
        row = stream_.step(act(model, obs, False))
        insert(model, row, spec)
        if model is not None:
            model.num_timesteps += 1
            if model.replay_buffer.size() > model.learning_starts:
                attempt.begin_updates(utd)
                before = model._n_updates
                model.train(batch_size=model.batch_size, gradient_steps=utd)
                require(model._n_updates == before+utd, "Incomplete gradient update")
                attempt.update_iterations_completed += utd


def evaluate(s, model, spec, episodes):
    clean = unsafe = timeout = steps = 0
    sums = {v.component: 0. for v in spec.components} if spec else {}
    for _ in range(episodes):
        s.reset()
        while s.obs is not None:
            row = s.step(act(model, s.obs))
            _, terms = reward(row, spec)
            for k in sums:
                sums[k] += terms["w::"+k]
            steps += 1
        event = row[-1]
        clean += int(event.step_safe_success)
        unsafe += int(event.unsafe_event)
        timeout += int(event.truncated)
    return (dict(clean=clean, unsafe=unsafe, episodes=episodes),
            dict(timeout=timeout, steps=steps, mean_weighted={k: v/steps for k, v in sums.items()}))


def save(path, model, binding):
    import torch
    state = dict(binding=binding, fixture=model is None)
    if model is not None:
        buffer = model.replay_buffer
        state.update(parameters=model.get_parameters(), entropy=model.log_ent_coef.detach(),
                     steps=model.num_timesteps, updates=model._n_updates, pos=buffer.pos, full=buffer.full,
                     rng=torch.get_rng_state(), replay={k: torch.from_numpy(getattr(buffer, k))
                     for k in ("observations", "next_observations", "actions", "rewards", "dones", "timeouts")})
    with path.open("xb") as f:
        torch.save(state, f)
        f.flush()
        import os
        os.fsync(f.fileno())


def load(path, model, binding):
    import torch
    state = torch.load(path, weights_only=True, map_location="cpu")
    require(state["binding"] == binding and state["fixture"] == (model is None), "Checkpoint identity")
    if model is not None:
        model.set_parameters(state["parameters"])
        with torch.no_grad():
            model.log_ent_coef.copy_(state["entropy"])
        model.num_timesteps, model._n_updates = state["steps"], state["updates"]
        buffer = model.replay_buffer
        buffer.pos, buffer.full = state["pos"], state["full"]
        for k, value in state["replay"].items():
            np.copyto(getattr(buffer, k), value.numpy())
        torch.set_rng_state(state["rng"])


def probe(phase, fixture, cfg):
    measurements = {}
    for n in cfg["populations"]:
        with stream(Jackal(count=n), "development", cfg["seeds"][phase], fixture) as s:
            begin = perf_counter()
            s.reset()
            reset = perf_counter()-begin
            motion, collisions = 0., 0
            latencies = []
            for t in range(2 if fixture else (100 if phase == "benchmark" else 10)):
                if s.obs is None:
                    s.reset()
                action = np.array([.25, .1 if t % 2 else -.1], dtype=np.float32)
                begin = perf_counter()
                pre, _, post, event = s.step(action)
                motion += float(np.linalg.norm(post[:2]-pre[:2]))
                collisions += int(event.native_collision)
                latencies.append(perf_counter()-begin)
            require(motion > 0., "No observed robot displacement")
            measurements[str(n)] = dict(reset=reset, steps=len(latencies), motion=motion, native_contacts=collisions,
                p95=float(np.percentile(latencies, 95)), throughput=len(latencies)/sum(latencies))
    return measurements


def independent(folder, fixture, cfg, attempt):
    seed = cfg["seeds"]["independent"]
    with stream(Jackal(), "train_probe", seed, fixture) as s:
        model = policy(s.env, seed, fixture)
        train(s, model, None, 2 if fixture else 256, 1, attempt)
        require(fixture or attempt.update_iterations_completed > 0, "No SAC updates")
        name = "independent.ckpt"
        save(folder/name, model, Jackal().identity)
    with stream(Jackal(), "development", cfg["seeds"]["independent_eval"], fixture) as s:
        s.reset()
        obs = s.obs.copy()
        # Reserve one interaction for reset even if the policy never terminates.
        for _ in range(499):
            s.step(act(model, s.obs))
            if s.obs is None:
                break
        return dict(probe=obs.tolist(), prediction=act(model, obs).tolist(), checkpoint=name,
                    evaluation_steps=s.env.steps, ended=s.obs is None)


def recovery(folder, fixture, cfg):
    from cardx.g2_grant import load_json_strict
    prior = folder.parent/"independent"
    ref = load_json_strict(prior/"receipt.json")["result"]
    with stream(Jackal(), "reconstruction", cfg["seeds"]["recovery"], fixture) as s:
        model = policy(s.env, s.seed, fixture)
        load(prior/"independent.ckpt", model, Jackal().identity)
        obs = np.asarray(ref["probe"], dtype=np.float32)
        require(np.array_equal(act(model, obs), np.asarray(ref["prediction"], dtype=np.float32)),
                "Restored policy differs")
        s.step(act(model, s.reset()))
        return dict(restored=True, boundary="new_episode", exact_mid_episode=False)



def generation_search(folder, fixture, cfg, attempt, rounds):
    from cardx.h4.contracts import parse_modular_spec
    from cardx.integrated.architecture_a import profile, decide, SLOTS
    from cardx.integrated.architecture_a_feedback import message, reflection
    from cardx.checkpoint import rng_state
    from cardx.h2.population import learner_rng
    from cardx.integrated.search_pipeline import proposal_receipt
    from cardx.integrated.architecture_a_feedback import byte_token_upper_bound, MAX_INPUT

    settings = profile("Im", "thin3", 5)
    seeds = cfg["seeds"]
    history, proposals, best, prefix = [], [], None, []
    stages = [[1, 3], [2, 2], [3, 1]] if fixture else cfg["stages"]
    env_profile = Jackal(horizon=10)
    for g in range(rounds):
        seed = seeds[folder.name][g]
        doc = json.loads(message(settings, history, jackal_fixture=True))
        if not fixture:
            doc["task"].update(task="Engineering only. Jackal in native Gazebo with HumanSim SFM.",
                               environment=env_profile.contract(), environment_contract=env_profile.identity,
                               stages=stages)
        prompt = json.dumps(doc, allow_nan=False, separators=(",", ":"), sort_keys=True)
        require(byte_token_upper_bound(prompt) <= MAX_INPUT, "G2 feedback too large")
        request = dict(generation=g+1, source="fixed", attempt=1, prompt=prompt,
                       parent_selection_sha256=canonical_digest(history[-1]) if history else None)
        receipt = proposal_receipt(dict(profile=settings, request=request))
        require(receipt["api_calls"] == 0, "Unexpected network proposal")
        proposals.append(receipt)
        if not receipt["accepted"]:
            history.append(dict(generation=g+1, slots={}, reference=None, reference_status="rejected"))
            continue
        batch = receipt["batch"]
        specs = {k: parse_modular_spec(v, allow_parent_metadata=False) for k, v in batch.items()}
        active, models, looks, age0 = list(SLOTS), {}, [], 0
        states = {}
        for i, (age, slots) in enumerate(stages):
            require(len(active) == slots, "Thin3 population mismatch")
            with stream(env_profile, "train_probe", seed, fixture) as s:
                if not prefix:
                    rng = np.random.default_rng(seed)
                    for _ in range(2 if fixture else cfg["prefix"]):
                        if s.obs is None:
                            s.reset()
                        prefix.append(s.step(rng.uniform(-1, 1, 2).astype(np.float32)))
                for cid in active:
                    if cid not in models:
                        models[cid] = policy(s.env, seed, fixture)
                        states[cid] = rng_state()
                        for row in prefix:
                            insert(models[cid], row, specs[cid])
                    s.reset()
                    with learner_rng(states, cid):
                        train(s, models[cid], specs[cid], age-age0, slots, attempt)
                    save(folder/f"g{g+1}-{cid}-{age}.ckpt", models[cid],
                         [env_profile.identity, seed, cid, age, specs[cid].content_digest()])
            panel, telemetry = {}, {}
            with stream(env_profile, "development", seeds["dev"][g], fixture) as s:
                for cid in active:
                    panel[cid], telemetry[cid] = evaluate(s, models[cid], specs[cid], cfg["dev_cases"])
                    panel[cid]["age"] = age
            # Use the production selector's stage labels solely at its validated boundary.
            mapped = {k: dict(v, age=settings["stages"][i][0]) for k, v in panel.items()}
            decision = dict(decide(settings, i, active, mapped), age=age)
            looks.append(dict(panel=panel, telemetry=telemetry, decision=decision))
            if decision["action"] != "PROMOTE":
                break
            active, age0 = decision["active_next"], age
        feedback = reflection(g+1, batch, looks, [a for a, _ in stages])
        history.append(feedback)
        if decision["action"] == "LOCK":
            cid = decision["selected"]
            score = [panel[cid]["clean"], -panel[cid]["unsafe"]]
            if best is None or score > best["score"]:
                best = dict(generation=g+1, slot=cid, score=score, age=age,
                            checkpoint=f"g{g+1}-{cid}-{age}.ckpt")
    checks = None
    if best:
        idx, cid = best["generation"]-1, best["slot"]
        spec = parse_modular_spec(proposals[idx]["batch"][cid], allow_parent_metadata=False)
        with stream(env_profile, "development", seeds["checks"][idx], fixture) as s:
            selected = policy(s.env, seeds[folder.name][idx], fixture)
            load(folder/best["checkpoint"], selected, [env_profile.identity, seeds[folder.name][idx],
                                                      cid, best["age"], spec.content_digest()])
            checks = evaluate(s, selected, spec, cfg["check_cases"])[0]
    return dict(history=history, proposals=proposals, selection=best, checks=checks, prefix=len(prefix))


def execute(phase, folder, attempt, fixture):
    from cardx.integrated.baseline_physical import run
    cfg = protocol()
    with run.deterministic_cpu(1):
        if phase in ("contract", "benchmark"):
            return probe(phase, fixture, cfg)
        if phase == "independent":
            return independent(folder, fixture, cfg, attempt)
        if phase in ("one_generation", "two_generations"):
            return generation_search(folder, fixture, cfg, attempt, 1 if phase == "one_generation" else 2)
        require(phase == "recovery", "Unknown G2 phase")
        return recovery(folder, fixture, cfg)
