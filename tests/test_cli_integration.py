"""Only fake observations, counter-only SAC updates and local JSON proposals."""

import json
import sys
from types import SimpleNamespace as Obj

import numpy as np
import pytest
from stable_baselines3 import SAC
from test_architecture_a_physical import TestEnvironment
from test_population_physical import generations, shrink

from cardx import checkpoint, evaluation
from cardx.cli import main
from cardx.h2 import population
from cardx.integrated import baseline_physical as physical
from cardx.integrated import baseline_pipeline as controller
from cardx.integrated import population_pipeline as paired
from cardx.integrated import search_pipeline as search
from cardx.integrated.literature_fixture import proposals
from cardx.resources import account_step
from cardx.scenarios import canonical_digest
from cardx.transitions import write_json


class FakePanel:
    """One deterministic success per case through the actual evaluator."""

    def __init__(self, phase, seed, **kwargs):
        assert phase == "val"
        self.seed = seed
        agent = dict(py=0.0, vx=0.0, vy=0.0, gx=2.0, gy=0.0, theta=0.0, radius=0.3, v_pref=1.0)
        sim = Obj(robot=Obj(px=0.0, **agent), humans=[Obj(px=4.0, **agent)], case_counter={})
        self.env = Obj(sim=sim, config=Obj(env=Obj(time_step=0.25), reward=Obj(discomfort_dist=0.2)))

    def reset(self):
        self.start_case = self.env.sim.case_counter["val"]
        self.env.sim.rand_seed = self.seed + self.start_case
        self.env.sim.case_counter["val"] += 1
        self.obs = np.zeros(116, dtype=np.float32)
        self.obs[4:8] = [2, 0, 0.3, 0.1]
        return self.obs.copy(), {}

    def step(self, action):
        account_step("development")
        self.obs[0] = 2.0
        info = dict(success=True, collided=False, timeout=False, cardx_event_v1=dict(unsafe_event=False))
        return self.obs.copy(), 0.0, True, False, info

    def close(self):
        pass


def test_cli_thin3_provider_resume_and_frozen_evaluator(tmp_path, monkeypatch, capsys):
    root = tmp_path / "r"
    path = tmp_path / "m.json"
    monkeypatch.setattr(search, "verification_seed", lambda cfg, g: 777)
    manifest = generations("Im")
    write_json(path, manifest)
    args = ["cardx", "pipeline", "--config", str(path), "--out", str(root)]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(PermissionError):
        main()
    assert not root.exists()

    monkeypatch.setattr(population, "_environment", TestEnvironment)
    monkeypatch.setattr(checkpoint, "PilotEnvironment", TestEnvironment)
    monkeypatch.setattr(evaluation, "PilotEnvironment", FakePanel)
    monkeypatch.setattr(
        checkpoint, "simulator_fingerprint", lambda env: checkpoint.fingerprint(env.previous_obs)
    )
    monkeypatch.setattr(
        SAC,
        "train",
        lambda model, *, batch_size, gradient_steps: setattr(
            model, "_n_updates", model._n_updates + gradient_steps
        ),
    )
    monkeypatch.setattr(physical, "authorize", lambda *args: dict(synthetic=True))
    monkeypatch.setattr(physical.PhysicalWorker, "guard", lambda *args, **kwargs: None)
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "reserved")
    schedule = search.schedule

    def short(*args):
        for key, spec in schedule(*args):
            yield key, shrink(spec)

    monkeypatch.setattr(search, "schedule", short)
    prompts = []

    def mock_response(text):
        prompt = json.loads(text)
        prompts.append(prompt)
        generation = prompt["generation"]
        if generation > 1:
            assert prompt["previous"]["generation"] == generation - 1
            assert prompt["previous"]["slots"]["slot_0"]["looks"][0]["steps"] == 20
        return proposals(generation, floor_m=0.0)

    monkeypatch.setattr(search, "fixed_response", mock_response)
    perform = controller._perform

    def pause(*args, **kwargs):
        row = perform(*args, **kwargs)
        if args[1] == "g1-selection":
            (root / "STOP").touch()
        return row

    with monkeypatch.context() as stopped:
        stopped.setattr(controller, "_perform", pause)
        main()
        assert json.loads(capsys.readouterr().out)["status"] == "PAUSED"
    (root / "STOP").unlink()
    monkeypatch.setattr(sys, "argv", args + ["--resume"])
    main()
    report = json.loads(capsys.readouterr().out)
    ops = report["operations"]
    assert report["api_calls"] == 0 and report["real_optimizer_steps"] == 42
    assert report["physical_attempted"] == dict(train_probe=274, development=460, reconstruction=12)
    assert report["search"]["selection"]["generation"] == 1
    assert list(ops)[-2:] == ["search-lock", "verification"]
    assert report["verification"]["seed"] == 777 and report["verification"]["clean"] == 100
    assert report["verification"]["checkpoint_sha256"] == report["search"]["selection"]["checkpoint_sha256"]
    assert all("verification" not in p["previous"] for p in prompts[1:])
    prefix = ops["b5-search-prefix"]["sha256"]
    for g in range(1, 4):
        proposal = ops[f"g{g}-proposal"]
        assert proposal["batch_sha256"] == canonical_digest(proposal["batch"])
        if g > 1:
            parent = ops[f"g{g - 1}-selection"]
            assert proposal["parent_selection_sha256"] == canonical_digest(parent)
            assert prompts[g - 1]["previous"] == parent["feedback"]
        for age, count in [(50000, 3), (100000, 2), (300000, 1)]:
            train = ops[f"g{g}-Im-{age}-train"]
            assert len(train["members"]) == count and train["prefix_sha256"] == prefix
            assert (
                train["restored_from"] is None
                if age == 50000
                else train["restored_from"].startswith(f"g{g}-")
            )
    log = root / "ledger/attempts.jsonl"
    before = log.read_bytes()
    main()
    assert json.loads(capsys.readouterr().out) == report
    assert log.read_bytes() == before and len(prompts) == 3


@pytest.mark.parametrize("unsafe,expected", [(2, "ABSTAIN"), (16, "ABSTAIN")])
def test_thin3_stop_before_finalist(tmp_path, monkeypatch, unsafe, expected):
    def panel(age, slots):
        return {s: dict(age=age, clean=8 if unsafe == 2 else 0, unsafe=unsafe, episodes=20) for s in slots}

    monkeypatch.setattr(paired, "synthetic_panel", panel)
    report = controller.run_pipeline(tmp_path / "r", search.search_config(schedule="thin3", generations=1))
    assert report["search"]["outcome"] == expected and report["search"]["selection"] is None
    assert report["fixture_updates"] == (13 if unsafe == 2 else 9)
    assert "g1-300000-development" not in report["operations"]
    assert "verification" not in report


def test_invalid_triplet_never_collects_prefix(tmp_path):
    batch = proposals(1, floor_m=0.0)
    batch["slot_1"] = batch["slot_0"]
    config = search.search_config(schedule="thin3", source="recorded", batches=[batch], generations=1)
    report = controller.run_pipeline(tmp_path / "r", config)
    assert report["status"] == "REJECTED"
    assert not sum(report["fixture_attempted"].values())
    assert set(report["operations"]) == {"g1-proposal", "g1-selection", "search-lock"}


def test_native_cli_dispatch_and_rehashed_seed_drift(tmp_path, monkeypatch, capsys):
    from cardx.integrated.baseline_design import design
    from cardx.config import Config
    from cardx.learner import resolved_sac

    manifest = dict(controller.pipeline_config(design([5])), mode="physical")
    path = tmp_path / "native.json"
    root = tmp_path / "run"
    write_json(path, manifest)
    monkeypatch.setattr(sys, "argv", ["cardx", "pipeline", "--config", str(path), "--out", str(root)])
    monkeypatch.setattr(physical, "authorize", lambda *args: dict(synthetic=True))
    monkeypatch.setattr(physical.PhysicalWorker, "guard", lambda *args, **kwargs: None)

    def inspect_schedule(root, config, ops, *, backend, resume):
        assert type(backend) is physical.BaselineWorker
        assert ops["b5-native-50000-train"]["mode"] == "native"
        assert ops["b5-handwritten-50000-train"]["mode"] == controller.HANDWRITTEN_MODE
        return {"routed": True}

    monkeypatch.setattr(physical, "_run_schedule", inspect_schedule)
    main()
    assert json.loads(capsys.readouterr().out) == {"routed": True}
    body = manifest["design"]["body"]
    block = body["blocks"]["5"]
    block["configuration"]["seed"] += 1
    block["learner"] = resolved_sac(Config(**block["configuration"]))
    manifest["design"]["sha256"] = canonical_digest(body)
    write_json(path, manifest)
    with pytest.raises(ValueError, match="Baseline seeds"):
        main()
    assert not root.exists()


@pytest.mark.parametrize("bad", ['{"mode":"offline","mode":"physical"}', '{"weight":NaN}'])
def test_cli_rejects_invalid_json_before_creating_run(tmp_path, monkeypatch, bad):
    path = tmp_path / "invalid.json"
    root = tmp_path / "r"
    path.write_text(bad, encoding="utf8")
    monkeypatch.setattr(sys, "argv", ["cardx", "pipeline", "--config", str(path), "--out", str(root)])
    with pytest.raises(ValueError, match="duplicate|Nonfinite"):
        main()
    assert not root.exists()
