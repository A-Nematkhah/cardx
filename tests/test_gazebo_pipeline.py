"""Only scripted telemetry. No provider, physical worker or research panel."""
import json
import sys

import numpy as np
import pytest

from cardx.cli import main
from cardx.gazebo_fixture import IDENTITY
from cardx.integrated import baseline_pipeline
from cardx.integrated.population_physical import physical_config
from cardx.integrated.search_pipeline import inputs
from cardx.resources import BudgetExceeded


def invoke(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["cardx", *map(str, args)])
    main()
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("method,count", [("Im", 2), ("Pm", 1)])
def test_driven_pipeline(tmp_path, monkeypatch, capsys, method, count):
    cfg = invoke(monkeypatch, capsys, "gazebo", "manifest", "--method", method,
                 "--generations", count)
    with pytest.raises(ValueError):
        physical_config(cfg)
    for fields in (dict(source="http"), dict(fixture_backend="crowdnav"), dict(mode="physical")):
        with pytest.raises(ValueError):
            inputs(dict(cfg, **fields))

    root = tmp_path / "run"
    path = tmp_path / "config.json"
    path.write_text(json.dumps(cfg))
    args = ("pipeline", "--config", path, "--out", root)
    perform = baseline_pipeline._perform

    def pause(directory, key, *rest, **kwargs):
        receipt = perform(directory, key, *rest, **kwargs)
        if key == f"g1-{method}-1-train":
            (directory / "STOP").touch()
        return receipt

    monkeypatch.setattr(baseline_pipeline, "_perform", pause)
    paused = invoke(monkeypatch, capsys, *args)
    assert paused["status"] == "PAUSED"
    assert paused["fixture_attempted"]["train_probe"] == 259
    (root / "STOP").unlink()
    report = invoke(monkeypatch, capsys, *args, "--resume")
    assert report == invoke(monkeypatch, capsys, *args, "--resume")
    assert report["status"] == "COMPLETE" and report["fixture_only"]
    assert report["real_interactions"] == report["real_optimizer_steps"] == report["api_calls"] == 0
    assert report["fixture_updates"] == 14 * count
    assert report["fixture_attempted"] == report["fixture_committed"] == dict(
        train_probe=256 + 6 * count, development=240 * count + 200, reconstruction=0)
    operations = report["operations"]
    prefix = np.load(root / "operations/b5-search-prefix.prefix.npy", allow_pickle=False)
    assert prefix["obs"].shape == (256, 118)
    assert operations["b5-search-prefix"]["fixture_backend"] == IDENTITY
    assert report["verification"]["scripted_scores"]["clean"] == 80
    for generation in range(1, count + 1):
        key = f"g{generation}"
        prompt = operations[key + "-proposal"]["prompt"]
        assert "CrowdNav" not in prompt and "holonomic" not in prompt
        assert json.loads(prompt)["task"]["environment_contract"] == IDENTITY
        if generation == 2:
            assert json.loads(prompt)["previous"] == operations["g1-selection"]["feedback"]
        for age, active in ((50000, 3), (100000, 2), (300000, 1)):
            look = operations[f"{key}-{age}-development"]
            assert len(look["panel"]) == active and look["fixture_steps"] == 40 * active
        assert operations[f"{key}-{method}-2-train"]["restored_from"] == f"{key}-{method}-1-train"
    assert report["search"]["selection"]["generation"] == 1

    path.write_text(json.dumps(dict(cfg, limits=dict(cfg["limits"], train_probe=255))))
    with pytest.raises(BudgetExceeded):
        invoke(monkeypatch, capsys, "pipeline", "--config", path, "--out", tmp_path / "limited")
    assert json.loads((tmp_path / "limited/report.json").read_text())["status"] == "BUDGET_STOP"
