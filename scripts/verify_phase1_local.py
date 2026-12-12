"""Run the bounded Phase 1 verification on the pinned CPU dependencies."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import runpy
import socket
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pytest
import torch
from stable_baselines3 import SAC
from cardx.checkpoint import (
    PilotEnvironment, advance, fingerprint, replay_fingerprint, restore_checkpoint, rng_state, simulator_fingerprint,
)
from cardx.config import Config
from cardx.learner import make_sac, resolved_sac
from cardx.recording import checkpoint_link
from cardx.resources import BudgetJournal, memory_bytes
from cardx.run import _reward_and_identity, _settings, deterministic_cpu
from cardx.scenarios import CASE_SIZES, PanelRegistry, Reservation, canonical_digest
from cardx.session import LearnerSession
from cardx.transitions import write_json


LIMITS = {"train_probe": 2048, "development": 2000, "reconstruction": 1600}
EVIDENCE = ROOT / "handover/phase_01/evidence"
SCRATCH = ROOT / ".t/p1"
SCRATCH.mkdir(parents=True, exist_ok=True)
JOURNAL = BudgetJournal(EVIDENCE / "budget", LIMITS)


def block_socket(*args, **kwargs):
    raise AssertionError("Network is unavailable during local verification")


socket.socket.connect = block_socket
socket.socket.connect_ex = block_socket


def reserve(name, *, maxima, metadata):
    return JOURNAL.reserve(name, maxima=maxima, metadata=metadata, scratch=SCRATCH)


def regression(attempt_id="regression"):
    with reserve(attempt_id, maxima={"train_probe": 700, "development": 450, "reconstruction": 600},
                 metadata={"device": "cpu", "suite": "all current pytest tests", "seed": "fixture-defined"}):
        assert pytest.main(["-q", "-p", "no:cacheprovider", "--basetemp", str(SCRATCH / "pt"),
                            "--junitxml", str(EVIDENCE / "regression.junit.xml"), str(ROOT / "tests")]) == 0


def offline_negative_cases():
    with reserve("offline-negative-cases", maxima={}, metadata={"device": "cpu", "synthetic": True}):
        assert pytest.main(["-q", "-p", "no:cacheprovider", "--basetemp", str(SCRATCH / "negative"),
                            "--junitxml", str(EVIDENCE / "offline_negative.junit.xml"),
                            str(ROOT / "tests/test_phase1.py"), "-k", "receipt_survives or cross_role_state"]) == 0


def reference():
    harness = runpy.run_path(str(ROOT / "tests/reference_parity.py"))
    historical = json.loads((ROOT / "docs/vanilla_baseline/FOUNDATION_PARITY.json").read_text())
    with reserve("reference-parity", maxima={"train_probe": 260, "development": 620},
                 metadata={"device": "cpu", "seed": [1, 7, 33, 980017, 980018],
                           "configuration": "existing reference_parity CARD-X probe"}):
        observed = harness["probe"](False)
        learner_hash = sha256(json.dumps(observed["learner_states"], sort_keys=True).encode()).hexdigest()
        observed["learner_states_sha256"] = learner_hash
        observed["trajectories_match"] = observed["trajectories"] == historical["trajectory_probes"]
        observed["learner_matches"] = learner_hash == historical["learner_states_sha256"]
        write_json(EVIDENCE / "historical_parity.json", observed)
        assert observed["trajectories_match"] and observed["learner_matches"]


def model_snapshot(model, env):
    return {
        "parameters": fingerprint(model.get_parameters()), "entropy": fingerprint(model.log_ent_coef),
        "replay": replay_fingerprint(model.replay_buffer), "rng": fingerprint(rng_state()),
        "environment": simulator_fingerprint(env), "last_observation": fingerprint(model._last_obs),
        "updates": model._n_updates, "optimizer_steps": model._n_updates * 3,
    }


def restored_snapshot(root):
    config, source, identity, mode, reward_id = _settings(root)
    with deterministic_cpu(config.threads):
        reward, _, _, _ = _reward_and_identity(config, source, reward_mode=mode, reward_id=reward_id)
        env = PilotEnvironment("train", config.seed, reward)
        try:
            checkpoint, _ = checkpoint_link(root)
            model = restore_checkpoint(checkpoint, env, identity)
            return model_snapshot(model, env)
        finally:
            env.close()


def benchmark():
    torch.set_num_threads(1)
    base = Config(1, 224, 112, 56, 1, 983117, 2)
    explicit = Config(**{**asdict(base), "sac_profile": "explicit-sb3-2.9"})
    panels = PanelRegistry({
        "train": [Reservation("train", base.seed, 0, base.steps + 1, CASE_SIZES["train"])],
        "development": [Reservation("val", base.validation_seed, 0, base.validation_episodes, CASE_SIZES["val"])],
    })
    sessions = {}
    update_times = []
    train = SAC.train

    def timed_update(model, *args, **kwargs):
        start = perf_counter()
        result = train(model, *args, **kwargs)
        update_times.append((perf_counter() - start, kwargs["gradient_steps"]))
        return result

    SAC.train = timed_update
    measurements, snapshots = [], {}
    try:
        for profile_name, config in (("legacy_recorded", base), ("explicit_recorded", explicit)):
            filename = SCRATCH / (profile_name + ".json")
            write_json(filename, asdict(config))
            session = LearnerSession(SCRATCH / profile_name, filename, panels)
            sessions[profile_name] = session
            update_times.clear()
            steps = {"train_probe": 224}
            if config is base:
                steps["reconstruction"] = 112
            with reserve(profile_name, maxima=steps, metadata={"config": asdict(config), "device": "cpu",
                         "configuration_sha256": canonical_digest(asdict(config)), "checkpoint": "fresh"}):
                if config is base:
                    receipts = [session.train_until(112), session.resume(224)]
                else:
                    receipts = [session.train_until(224)]
                measurements.append({"name": profile_name, "train_receipts": receipts, "update_timings": list(update_times)})

        update_times.clear()
        with reserve("explicit_no_recorder", maxima={"train_probe": 224},
                     metadata={"config": asdict(explicit), "device": "cpu", "recorder": False}):
            env = PilotEnvironment("train", 1)
            try:
                with deterministic_cpu(1):
                    start = perf_counter()
                    model = make_sac(env, explicit)
                    advance(model, 224, horizon=224)
                    duration = perf_counter() - start
                    snapshots["explicit_no_recorder"] = model_snapshot(model, env)
                measurements.append({"name": "explicit_no_recorder", "steps": 224, "wall_seconds": duration,
                                     "update_timings": list(update_times)})
            finally:
                env.close()
    finally:
        SAC.train = train
    for name, session in sessions.items():
        path, cursor = session.save()
        with reserve("snapshot_" + name, maxima={"reconstruction": 196},
                     metadata={"checkpoint": path.name, "linked_step": cursor["step"], "device": "cpu"}):
            start = perf_counter()
            snapshots[name] = restored_snapshot(session.root)
            measurements.append({"name": "snapshot_" + name, "wall_seconds": perf_counter() - start})
    checks = {"explicit_defaults_match": snapshots["legacy_recorded"] == snapshots["explicit_recorded"],
              "recorder_rng_noninterference": snapshots["explicit_recorded"] == snapshots["explicit_no_recorder"]}
    write_json(EVIDENCE / "model_parity.json", {"checks": checks, "snapshots": snapshots})
    assert all(checks.values())

    session = sessions["explicit_recorded"]
    rows, events = [], []
    for frozen in (False, True):
        name = "evaluate_frozen" if frozen else "evaluate_full"
        with reserve(name, maxima={"development": 400, "reconstruction": 0 if frozen else 196},
                     metadata={"config": asdict(explicit), "checkpoint": session.save()[0].name, "device": "cpu"}):
            before = fingerprint(rng_state())
            result = session.evaluate_fixed(frozen=frozen, event_sink=lambda event: events.append({"mode": name, **event}))
            assert fingerprint(rng_state()) == before
            measurements.append({"name": name, **result})
            rows.append(result["episodes"])
    assert rows[0] == rows[1]
    keys = lambda name: [{k: v for k, v in row.items() if k != "mode"} for row in events if row["mode"] == name]
    assert keys("evaluate_frozen") == keys("evaluate_full")
    (EVIDENCE / "events.jsonl").write_text("".join(json.dumps(row, allow_nan=False) + "\n" for row in events),
                                          encoding="utf-8")

    with reserve("environment_probe", maxima={"train_probe": 128},
                 metadata={"seed": 1, "device": "cpu", "command": "fixed zero velocity"}) as attempt:
        env = PilotEnvironment("train", 1)
        try:
            start = perf_counter()
            env.reset()
            for _ in range(128):
                _, _, done, timeout, _ = env.step([0.0, 0.0])
                if done or timeout:
                    env.reset()
            measurements.append({"name": "environment_only", "steps": 128, "wall_seconds": perf_counter() - start})
            attempt.mark_committed(train_probe=128)
        finally:
            env.close()
    for name, session in sessions.items():
        for directory in sorted((session.root / "checkpoints").iterdir()):
            measurements.append({"name": "checkpoint_files", "arm": name, "checkpoint": directory.name,
                                 "bytes": sum(x.stat().st_size for x in directory.iterdir())})
    write_json(EVIDENCE / "benchmark.json", {"measurements": measurements, "frozen_evaluation_parity": True})
    write_json(EVIDENCE.parent / "PANEL_REGISTER.json", panels.document())
    write_json(EVIDENCE.parent / "SAC_RESOLVED_CONFIG.json", resolved_sac(explicit))


if __name__ == "__main__":
    assert torch.version.cuda is None
    print("Host memory (available, working, peak):", memory_bytes(), flush=True)
    command = {"regression": regression, "reference": reference, "benchmark": benchmark,
               "offline-negative": offline_negative_cases}[sys.argv[1]]
    try:
        command(*sys.argv[2:])
    finally:
        write_json(EVIDENCE / "budget_totals.json", JOURNAL.snapshot())
