"""Exercise integrated development, selection and search without real work."""

import json
import sys

import pytest

from cardx.cli import main
from cardx.integrated import baseline_pipeline as pipeline, population_pipeline as population, search_pipeline as search
from cardx.integrated.literature_fixture import proposals
from cardx.transitions import write_json


def test_three_generation_cli_resumes_development_and_locks_one_winner(tmp_path, monkeypatch, capsys):
    config = search.search_config(method="Im", schedule="full")
    root, path = tmp_path / "run", tmp_path / "search.json"
    write_json(path, config)
    args = ["cardx", "pipeline", "--config", str(path), "--out", str(root)]
    monkeypatch.setattr(sys, "argv", args)
    perform = pipeline._perform

    def interrupt(*args):
        receipt = perform(*args)
        if args[1] == "g1-100000-development":
            raise KeyboardInterrupt
        return receipt

    with monkeypatch.context() as stopped:
        stopped.setattr(pipeline, "_perform", interrupt)
        with pytest.raises(KeyboardInterrupt):
            main()
    journal = root / "ledger" / "attempts.jsonl"
    previous = journal.read_bytes()
    monkeypatch.setattr(sys, "argv", args + ["--resume"])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "COMPLETE" and report["search"]["outcome"] == "LOCK"
    assert report["search"]["generations"] == 3
    assert report["search"]["selection"]["generation"] == 1  # Later ties preserve the incumbent.
    assert report["fixture_attempted"] == dict(train_probe=277, development=1040, reconstruction=0)
    assert report["fixture_updates"] == 57 and report["api_calls"] == 0
    rows = report["operations"]
    selected = report["search"]["selection"]
    assert selected["checkpoint_sha256"] == rows[selected["checkpoint"]]["sha256"]
    panels = [rows[f"g{n}-300000-development"]["panel_identity"] for n in (1, 2, 3)]
    assert panels[0] == panels[1] == panels[2]
    prompt = json.loads(rows["g3-proposal"]["prompt"])
    assert prompt["previous"]["generation"] == 2 and len(prompt["earlier"]) == 3
    assert sum(key.endswith("prefix") for key in rows) == 1
    assert all(len(rows[f"g{n}-300000-development"]["panel"]) == 1 for n in (1, 2, 3))
    finished = journal.read_bytes()
    assert finished.startswith(previous)
    main()
    assert json.loads(capsys.readouterr().out) == report
    assert journal.read_bytes() == finished


@pytest.mark.parametrize("unsafe, status, outcome, rounds", [
    (0, "COMPLETE", "ABSTAIN", 3), (16, "HARM_STOP", "INCOMPLETE", 1),
])
def test_no_eligible_candidate_and_harm_stop(tmp_path, monkeypatch, unsafe, status, outcome, rounds):
    monkeypatch.setattr(population, "synthetic_panel", lambda age, slots: {
        slot: dict(age=age, clean=0, unsafe=unsafe, episodes=20) for slot in slots
    })
    batches = [proposals(n, floor_m=0.) for n in (1, 2, 3)]
    report = pipeline.run_pipeline(tmp_path / "run", search.search_config(method="Im", schedule="full", source="recorded", batches=batches))
    assert (report["status"], report["search"]["outcome"], report["search"]["generations"]) == (
        status, outcome, rounds,
    )
    assert report["search"]["selection"] is None
    assert not any("300000-development" in key for key in report["operations"])


def test_recorded_rejection_keeps_cost_and_separate_population_evaluation(tmp_path):
    batches = [proposals(1, floor_m=0.), {}, {}]
    result = pipeline.run_pipeline(tmp_path / "search", search.search_config(method="Im", schedule="full", source="recorded", batches=batches))
    assert result["status"] == "REJECTED" and result["search"]["incumbent"]
    assert result["search"]["selection"] is None and "g2-Im-1-train" not in result["operations"]
    assert result["fixture_attempted"]["train_probe"] == 263
    config = population.population_config(proposals(1, floor_m=0.), with_development=True)
    pair = pipeline.run_pipeline(tmp_path / "pair", config)
    ops = pair["operations"]
    assert ops["b5-Im-4-train-development"]["panel_identity"] == ops["b5-Pm-4-train-development"]["panel_identity"]
    assert pair["fixture_attempted"]["development"] == 480


def test_defaults_match_declared_and_implicit_thin3():
    manifest = search.search_config()
    assert (manifest["method"], manifest.pop("schedule"), manifest["source"]) == ("Pm", "thin3", "fixed")
    assert search.inputs(manifest)[0]["stages"] == [[50000, 3], [100000, 2], [300000, 1]]
    assert search.search_config(schedule="full")["schedule"] == "full"


def test_random_streams_pass_screen_and_do_not_shift():
    from cardx.integrated.architecture_a import admission, profile
    from cardx.integrated.architecture_a_protocol import random_batch

    cfg = profile("Pm", "thin3", 5)
    for seed in (0, 1, 4, 5, 999):
        batch = random_batch(seed)
        assert batch == random_batch(seed)
        assert admission(cfg, batch)["accepted"]
    assert random_batch(4, 2) != random_batch(5, 1)
    assert search.inputs(search.search_config(source="random", seed=4))[1][1] == random_batch(4, 2)


def test_mixed_harm_is_ranked_last_only_for_thin3():
    from cardx.integrated.architecture_a import profile, decide, SLOTS

    panel = {s: dict(age=50000, episodes=20, clean=10, unsafe=1) for s in SLOTS}
    panel["slot_0"].update(clean=4, unsafe=16)
    result = decide(profile("Pm","thin3"),0,list(SLOTS),panel)
    assert result["ranked"][-1]=="slot_0" and set(result["active_next"])==set(SLOTS[1:])
    assert decide(profile("Pm","pilot"),0,list(SLOTS),panel)["action"]=="HARM_STOP"


def test_later_harm_and_rejection_preserve_lock(tmp_path, monkeypatch):
    original=population.synthetic_panel
    def panel(age,slots):
        if age==50000:
            panel.round+=1
        if panel.round==2:
            return {s:dict(age=age,episodes=20,unsafe=16,clean=0) for s in slots}
        return original(age,slots)
    panel.round=0
    monkeypatch.setattr(population,"synthetic_panel",panel)
    cfg=search.search_config(source="recorded", batches=[proposals(1,floor_m=0.),proposals(2,floor_m=0.),{}])
    result=pipeline.run_pipeline(tmp_path/"r",cfg)
    assert result["status"]=="COMPLETE" and result["search"]["outcome"]=="LOCK"
    assert result["search"]["selection"]["generation"]==1
    assert result["operations"]["g2-selection"]["decision"]["reason"]=="ALL_HARMFUL"
    assert result["search"]["rejected_generations"]==[3]
