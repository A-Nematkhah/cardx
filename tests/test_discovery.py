import json
from pathlib import Path
from time import perf_counter

import pytest

from cardx import discovery, llm
from cardx.discovery_artifacts import Budget, BudgetError, IntegrityError, load, sealed
from cardx.discovery_config import Experiment, selection
from cardx.final_eval import confirm
from cardx.generation import extract, validate_source
from cardx.llm import Client, Provider


def fixture(tmp_path, **overrides):
    base = json.loads((Path(__file__).parents[1] / "configs/vanilla-smoke.json").read_text(encoding="utf-8"))
    cfg = {**base, "iterations": 1, "steps": 112, "checkpoint_every": 56,
           "validation_episodes": 1, **overrides}
    path = tmp_path / "test.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return cfg, path


@pytest.mark.parametrize("answer", ["plain prose", "```python\npass\n```\n```python\npass\n```"])
def test_invalid_response(answer):
    with pytest.raises(ValueError, match="one nonempty"):
        extract(answer)


@pytest.mark.parametrize("code", [
    "def foo(a): return 1",
    "import os\ndef compute_dense_reward(self, action, obs): return 1",
    "def compute_dense_reward(self, action, obs): return obs[116]",
    "def compute_dense_reward(self, action, obs): return 0 if action[0] < 2 else obs[116]",
    "def compute_dense_reward(self, action, obs): return np.exp(900)",
    "def compute_dense_reward(self, action, obs): return np.sqrt(-1)",
    "def compute_dense_reward(self, action, obs): return [1]",
])
def test_invalid_source(code):
    with pytest.raises((ValueError, IndexError)):
        validate_source(code)


def test_mock_feedback_and_probes():
    client = Client(Provider("mock", "mock-feedback", 0, 512, 1, 0))
    with pytest.raises(llm.ProviderError, match="missing_feedback"):
        client.complete("missing prior evaluation", "refine")
    assert len(validate_source(extract(client.complete("fixture", "initial")[0]))) == 5


def test_timeout_and_unknown_request_are_not_retried(monkeypatch, tmp_path):
    config, _ = fixture(tmp_path)
    monkeypatch.setenv("XAI_API_KEY", "synthetic-test-secret")
    provider = Provider("xai", "grok-test", 0, 100, 1, 2)
    with pytest.raises(ValueError, match="authorize"):
        Client(provider)
    sent = []

    class Transport:
        def open(self, request, timeout):
            assert request.get_header("Authorization") == "Bearer synthetic-test-secret"
            sent.append(timeout)
            raise TimeoutError("synthetic-test-secret")

    monkeypatch.setattr(llm, "build_opener", lambda handler: Transport())
    client = Client(provider, authorized=True)
    root = tmp_path / "run"
    directory = root / "iterations/iteration_000/requests/request_00"
    budget = Budget(root, Experiment.from_dict(config), perf_counter())
    for _ in range(2):
        with pytest.raises(IntegrityError, match="unknown"):
            budget.ask(directory, client, "initial", "never archive synthetic-test-secret")
    assert sent == [1]
    assert all("synthetic-test-secret" not in file.read_text(encoding="utf-8")
               for file in directory.rglob("*.json"))
    pending = directory.with_name("request_01") / "attempt_00"
    pending.mkdir(parents=True)
    from cardx.discovery_artifacts import digest
    sealed(pending / "reservation.json", {"kind": "initial", "prompt": "prompt",
           "prompt_sha256": digest("prompt"), "reserved_tokens": 362})
    with pytest.raises(IntegrityError, match="unknown"):
        budget.ask(pending.parent, client, "initial", "prompt")
    assert sent == [1]


@pytest.mark.parametrize(("max_requests", "max_tokens", "message"), [
    (0, 20000, "request budget"), (1, 1, "token reservation"),
])
def test_resource_exhaustion(max_requests, max_tokens, message, tmp_path):
    cfg, _ = fixture(tmp_path, max_requests=max_requests, max_tokens=max_tokens)
    config = Experiment.from_dict(cfg)
    root = tmp_path / "run"
    directory = root / "iterations/iteration_000/requests/request_00"
    with pytest.raises(BudgetError, match=message):
        Budget(root, config, perf_counter()).ask(directory, Client(config.llm), "initial", "prompt")


def test_repair_success_and_exhaustion(tmp_path):
    cfg, _ = fixture(tmp_path)
    for model, expected in (("mock-invalid", True), ("mock-always-invalid", False)):
        config = Experiment.from_dict({**cfg, "llm": {**cfg["llm"], "model": model}})
        root = tmp_path / model
        folder = root / "iterations/iteration_000"
        folder.mkdir(parents=True)
        source = discovery.generate(folder, config, Budget(root, config, perf_counter()), Client(config.llm), None, None)
        assert (source is not None) == expected
        assert len(load(folder / "validation.json")["attempts"]) == 2


def test_selection_and_configuration(tmp_path):
    result = {"candidate": "iteration_001", "status": "complete",
              "metrics": {"success_rate": 1, "collision_rate": .2, "timeout_rate": 0}}
    assert selection([result], .1)["status"] == "NO_SELECTION"
    assert selection([result, {**result, "candidate": "iteration_000"}], .3)["candidate"] == "iteration_000"
    cfg, _ = fixture(tmp_path)
    with pytest.raises(ValueError, match="transition budget"):
        Experiment.from_dict({**cfg, "max_train_steps": 1})
    with pytest.raises(ValueError, match="only accepts development"):
        Experiment.from_dict({**cfg, "scenario_partition": "final"})


def test_interrupted_training_resumes_without_request_replay(monkeypatch, tmp_path):
    _, cfg = fixture(tmp_path, steps=224, checkpoint_every=112, collision_threshold=1)
    root = tmp_path / "run"
    train = discovery.train

    def interrupted(path, **kwargs):
        train(path, **kwargs, until=112)
        raise KeyboardInterrupt

    monkeypatch.setattr(discovery, "train", interrupted)
    with pytest.raises(KeyboardInterrupt):
        discovery.discover(root, cfg)
    assert load(root / "experiment_state.json")["status"] == "interrupted"
    monkeypatch.setattr(discovery, "train", train)

    def no_requests(*_):
        pytest.fail("Replay attempted to generate a stored response")

    monkeypatch.setattr(Client, "complete", no_requests)
    assert discovery.discover(root, resume=True)["status"] == "SELECTED"
    logs = [json.loads(line) for line in (root / "resource_ledger.jsonl").read_text().splitlines()]
    assert sum(row["phase"] == "llm" for row in logs) == 1
    seed = root / "iterations/iteration_000/training/seed_1"
    assert len(list((seed / "resources").glob("validation-*.json"))) == 1
    receipts = list((seed / "resources").glob("training-*.json"))
    assert len(receipts) == 2
    from cardx.checkpoint import (
        PilotEnvironment, fingerprint, replay_fingerprint, restore_checkpoint, rng_state, simulator_fingerprint,
    )
    from cardx.recording import checkpoint_link
    from cardx.run import _reward_and_identity, _settings, deterministic_cpu

    control = tmp_path / "control"
    train(control, config_file=seed.with_suffix(".json"),
          reward_file=root / "iterations/iteration_000/reward.py")

    def learner_state(directory):
        with deterministic_cpu(1):
            config, source, identity, mode, reward_id = _settings(directory)
            reward, _, _, _ = _reward_and_identity(config, source, reward_mode=mode, reward_id=reward_id)
            environment = PilotEnvironment("train", config.seed, reward)
            try:
                checkpoint, _ = checkpoint_link(directory)
                model = restore_checkpoint(checkpoint, environment, identity)
                return (fingerprint(model.get_parameters()), replay_fingerprint(model.replay_buffer),
                        fingerprint(rng_state()), simulator_fingerprint(environment), model._n_updates)
            finally:
                environment.close()

    assert learner_state(seed) == learner_state(control)
    assert discovery.discover(root, resume=True)["status"] == "SELECTED"
    assert len(list((seed / "resources").glob("training-*.json"))) == 2
    with pytest.raises(ValueError, match="overlap"):
        confirm(root, {"seed": 980017, "start_case": 0, "episodes": 1}, tmp_path / "never.json")
    (root / "iterations/iteration_000/response.txt").write_text("tampered")
    with pytest.raises(IntegrityError, match="evidence differs"):
        discovery.discover(root, resume=True)
