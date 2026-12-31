"""Single-scene Jackal diagnostic. No G2 grant, historical replay or provider."""
import argparse
import json
import math
import os
from pathlib import Path
from time import time, monotonic

import numpy as np

from cardx import g2_grant as g
from cardx.event_reward import CanonicalEvents
from cardx.g2_campaign import require
from cardx.g2_channel import _ACTIVE
from cardx.g2_live import live_environment
from cardx.g2_steps import policy, act, save
from cardx.gazebo import Jackal
from cardx.run import deterministic_cpu

ROOT = Path(r"D:\CXG\test50-03")
APPROVAL = g.PIN.with_name("TEST50_03_APPROVED_SHA256.txt")
KIND = "CARDX_GAZEBO_TEST50_V1"
PHASE = "train50"
SEED = 10000
SCENE = "independent/15/10000"
STEPS, RESETS, WARMUP = 50000, 5000, 100
UPDATES = STEPS-WARMUP
STARTUP_UNITS = 500  # One lifecycle unit covers at most ten native ticks.
REWARD = "jackal_progress_clearance_v1"
RAM_FLOOR = 3 << 30


def navigation_reward(pre, action, post, events):
    """Metres of signed progress, clearance cost and mutually exclusive outcomes."""
    if not (np.isfinite(pre).all() and np.isfinite(post).all() and np.isfinite(action).all()
            and math.isfinite(events.minimum_clearance) and np.array_equal(pre[4:6], post[4:6])):
        raise ValueError("Invalid transition or moving goal")
    if events.unsafe_event or events.native_collision or events.geometric_overlap:
        return -20.
    if events.step_safe_success:
        return 10.
    if events.timeout:
        return -3.
    progress = math.dist(pre[:2], pre[4:6])-math.dist(post[:2], post[4:6])
    proximity = max(0., min(1., 1.-events.minimum_clearance/.5))
    return 4.*max(-.1, min(.1, progress))-.01-.005*float(action[1])**2-.1*proximity


def request(probe):
    doc = g.request(probe)
    base = doc["manifest"]
    limits = dict(train_probe=STEPS, reconstruction=RESETS, development=0)
    manifest = {k: base[k] for k in ("guards", "target", "physics", "mannequin", "instances", "backend",
                                    "requests", "cost", "seconds", "production", "held_out")}
    manifest["guards"] = dict(base["guards"], ram_floor=RAM_FLOOR)
    manifest["arena_optim"] = "no_camera,no_lidar"
    manifest["arena_markers"] = False
    manifest["startup_units"] = STARTUP_UNITS
    manifest.update(kind=KIND, root=str(ROOT), seed=SEED, reward=REWARD, replay_capacity=1500,
                    checkpoint_interval=5000, warmup=WARMUP, updates=UPDATES, ceiling=STEPS+RESETS,
                    scene_bindings={"train50/15/10000": base["scene_bindings"][SCENE]},
                    phases={PHASE: dict(interactions=STEPS+RESETS, updates=UPDATES, limits=limits)})
    doc["manifest"] = manifest
    doc["hashes"]["manifest"] = g.canonical_digest(manifest)
    return doc


def preflight():
    g.validate_run_paths(ROOT)
    with g.HostWindow() as setup:
        probe = g.environment()
        doc = request(probe)
    resources = g.settled_capacity(probe, setup.report(), ram_floor=RAM_FLOOR)
    # Reserve the larger disk envelope even though the replay ring stays at 1500.
    disk = (STEPS+RESETS)*(10*16384+1963)+(512 << 20)
    resources["projection"]["projected_disk_bytes"] = disk
    resources["margins"].update(disk_runtime=resources["disk_free"]-g.DISK_FLOOR-disk,
                                disk_quota=g.DISK_LIMIT-disk)
    problems = g.blockers(probe, resources, active=True)
    pin = g.canonical_digest(doc)
    if ROOT.resolve() != ROOT or ROOT.exists() or claim(pin).exists():
        problems.append("invalid_or_consumed_root")
    return probe, doc, dict(request_sha256=pin, technical_blockers=problems, resources=resources,
                            approved=APPROVAL.is_file() and APPROVAL.read_text().strip() == pin)


def claim(pin):
    return APPROVAL.with_name("TEST50-"+pin+".consumed")


def authorize(path, report, doc):
    pin = report["request_sha256"]
    if (os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved" or report["technical_blockers"]
            or not report["approved"] or APPROVAL.read_text().strip() != pin
            or g.canonical_digest(g.load_json_strict(path)) != pin or g.canonical_digest(doc) != pin
            or doc["manifest"]["kind"] != KIND or ROOT.exists() or ROOT.resolve() != ROOT):
        raise PermissionError("Separate Test50 approval and clean preflight required")
    start = int(time())
    grant = dict(kind=KIND, request_sha256=pin, issued=start, expires=start+g.DURATION)
    g.persist_once(claim(pin), grant)
    ROOT.mkdir(parents=True, exist_ok=False)
    g.persist_once(ROOT/"grant.json", grant)
    g.persist_once(ROOT/"request.json", doc)
    g.persist_once(ROOT/"admission.json", report)
    return grant


def learn(env, model, attempt, folder, pin, *, startup_units=0):
    obs = None
    rng = np.random.default_rng(SEED)
    total = 0.
    outcomes = dict(success=0, unsafe=0, timeout=0)
    last = 0
    require(model.learning_starts == WARMUP and model.num_timesteps == 0, "Unexpected SAC state")
    for i in range(1, STEPS+1):
        attempt.guard()
        if (folder.parent/"STOP").exists():
            break
        if obs is None:
            if attempt.used["reconstruction"] >= RESETS:
                break
            obs, _ = env.reset(seed=SEED)
        action = rng.uniform(-1, 1, 2).astype(np.float32) if i <= WARMUP else act(model, obs, False)
        post, value, term, trunc, info = env.step(action)
        events = CanonicalEvents(**info["cardx_canonical_events_v1"])
        require((term, trunc) == (events.terminated, events.truncated)
                and value == navigation_reward(obs, action, post, events), "Reward or boundary mismatch")
        model.replay_buffer.add(obs[None], post[None], action[None], np.array([value]),
                                np.array([term or trunc]), [{"TimeLimit.truncated": trunc}])
        total += value
        obs = post
        if term or trunc:
            outcomes["unsafe" if events.unsafe_event else "success" if events.step_safe_success else "timeout"] += 1
            obs = None
        model.num_timesteps += 1
        if i > WARMUP:
            attempt.begin_updates(1)
            model.train(batch_size=model.batch_size, gradient_steps=1)
            require(model._n_updates == i-WARMUP, "Incomplete SAC update")
            attempt.update_iterations_completed += 1
        if i % 100 == 0:
            print(f"step={i} reward_sum={total:.3f} episodes={outcomes}", flush=True)
        if i % 5000 == 0:
            checkpoint(folder, model, attempt, pin)
            last = i
    if model.num_timesteps > last:
        checkpoint(folder, model, attempt, pin)
    require(attempt.used["train_probe"] == model.num_timesteps
            and attempt.reset_calls + startup_units == attempt.used["reconstruction"]
            and attempt.update_iterations_completed == attempt.update_iterations_started == max(0, model.num_timesteps-WARMUP),
            "Ledger mismatch")
    return dict(status="COMPLETE" if model.num_timesteps == STEPS else "STOPPED",
                steps=model.num_timesteps, resets=attempt.reset_calls, startup_units=startup_units, reward_sum=total, outcomes=outcomes,
                updates=attempt.update_iterations_completed, request_sha256=pin, reward=REWARD)


def checkpoint(folder, model, attempt, pin):
    attempt.guard()
    path = folder/f"step-{model.num_timesteps:05d}.pt"
    save(path, model, pin)
    g.persist_once(path.with_suffix(".json"), dict(sha256=g.file_sha256(path), request_sha256=pin,
                                                 steps=model.num_timesteps, used=attempt.used))
    attempt.mark_committed(**{k: v-attempt.committed[k] for k, v in attempt.used.items()})


def execute(probe, doc, grant):
    pin = g.canonical_digest(doc)
    deadline = monotonic()+grant["expires"]-time()
    folder = ROOT/PHASE

    def guard():
        g.check_clock(grant, pin, time(), kind=KIND)
        available = g.memory_bytes()[0]
        rss = g.process_tree_rss_bytes()
        # Each exclusive ticket pair is under 8 KiB. Account for all pairs upfront
        # instead of traversing up to 110,000 immutable files on every poll.
        disk = (STEPS+RESETS)*8192 + sum(p.stat().st_size for d in (ROOT, folder)
                                        for p in d.iterdir() if p.is_file())
        if (monotonic() >= deadline or not available or available < RAM_FLOOR or not rss
                or rss+probe["archived_max_tree_rss"] >= g.RSS_LIMIT or disk >= g.DISK_LIMIT
                or g.shutil.disk_usage(ROOT).free < g.DISK_FLOOR or APPROVAL.read_text().strip() != pin
                or ROOT.resolve() != ROOT or g.load_json_strict(claim(pin)) != grant
                or g.load_json_strict(ROOT/"grant.json") != grant):
            raise g.BudgetExceeded("Test50 resource or authority guard")

    with g.writer_lock(ROOT), deterministic_cpu(1):
        folder.mkdir()
        (folder/"tickets").mkdir()
        journal = g.bounded_journal(folder, PHASE, pin, (STEPS, 0, RESETS, UPDATES))
        with journal.reserve(PHASE, maxima=journal.limits, metadata=dict(purpose=PHASE, pin=pin),
                             runtime_guard=guard, durable_progress=True, update_limit=UPDATES) as attempt:
            token = _ACTIVE.set((attempt, PHASE, doc, probe))
            try:
                with live_environment(Jackal(), navigation_reward, "train_probe", SEED) as env:
                    result = learn(env, policy(env, SEED, False), attempt, folder, pin,
                                   startup_units=STARTUP_UNITS)
            finally:
                _ACTIVE.reset(token)
            guard()
            g.persist_once(folder/"receipt.json", result)
            attempt.receipt_sha256 = g.file_sha256(folder/"receipt.json")
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["check", "run"])
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.mode == "run" and os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved":
        raise PermissionError("Reserved scope required")
    probe, doc, report = preflight()
    print(json.dumps(report, indent=2), flush=True)
    if args.mode == "check":
        if not args.path.exists():
            g.persist_once(args.path, doc)
        require(g.canonical_digest(g.load_json_strict(args.path)) == report["request_sha256"], "Request drift")
        return int(bool(report["technical_blockers"]))
    execute(probe, doc, authorize(args.path, report, doc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
