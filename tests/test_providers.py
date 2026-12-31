import json

import pytest

from cardx.integrated import providers
from cardx.integrated import search_pipeline as search
from cardx.integrated.architecture_a_feedback import MAX_INPUT, byte_token_upper_bound
from cardx.integrated.baseline_pipeline import run_pipeline
from cardx.integrated.literature_fixture import proposals


def test_manual_repair_receipts_feedback_and_resume(tmp_path):
    root = tmp_path / "manual"
    cfg = search.search_config(source="manual", generations=2)
    assert run_pipeline(root, cfg)["status"] == "AWAITING_RESPONSE"

    def respond(key, text):
        directory = root / "proposals"
        prompt = (directory / f"{key}.prompt.json").read_text()
        assert byte_token_upper_bound(prompt) <= MAX_INPUT
        task = json.loads(prompt)["task"]
        assert task["schema"]["required"] == ["slot_0", "slot_1", "slot_2"]
        assert "collision" in task["screen"]
        (directory / f"{key}.response.json").write_text(text)
        result = run_pipeline(root, cfg, resume=True)
        receipt = result["operations"][key]
        assert receipt["response_sha256"] == providers.digest(text)
        assert receipt["prompt_sha256"] == providers.digest(prompt)
        return result, json.loads(prompt)

    respond("g1-proposal", "not json")
    _, prompt = respond("g1-proposal-2", "{}")
    assert "previous_rejection" in prompt["task"]
    first, _ = respond("g1-proposal-3", json.dumps(proposals(1, floor_m=0.0)))
    result, prompt = respond("g2-proposal", json.dumps(proposals(2, floor_m=0.0)))
    assert prompt["previous"] == first["operations"]["g1-selection"]["feedback"]
    assert result["status"] == "COMPLETE" and result["api_calls"] == 0
    for p in (root / "proposals").glob("*.response.json"):
        p.unlink()
    assert run_pipeline(root, cfg, resume=True) == result


def test_http_offline_denial_and_mock_transport(tmp_path, monkeypatch):
    with pytest.raises(PermissionError):
        run_pipeline(tmp_path / "r", search.search_config(source="http"))

    class Fake:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, method, path, body, headers):
            assert method == "POST" and path == "/v1/chat/completions"
            assert json.loads(body)["messages"][0]["content"] == "prompt"
            assert headers["Authorization"] == "Bearer synthetic"

        def getresponse(self):
            return self

        status = 200

        def read(self, n):
            return b'{"choices":[{"message":{"content":"{}"}}]}'

        def close(self):
            pass

    monkeypatch.setattr(providers, "HTTPSConnection", Fake)
    monkeypatch.setenv("CARDX_PROVIDER_URL", "https://example.invalid/v1/chat/completions")
    monkeypatch.setenv("CARDX_PROVIDER_MODEL", "mock")
    monkeypatch.setenv("CARDX_PROVIDER_KEY", "synthetic")
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "reserved")
    assert providers.http_response("prompt", providers.provider_identity()) == "{}"


def test_three_failed_manual_attempts_exhaust_one_generation(tmp_path):
    cfg = search.search_config(source="manual", generations=1)
    root = tmp_path / "run"
    run_pipeline(root, cfg)
    for suffix in ["", "-2", "-3"]:
        (root / "proposals" / f"g1-proposal{suffix}.response.json").write_text("{}")
        result = run_pipeline(root, cfg, resume=True)
    assert result["status"] == "REJECTED" and result["fixture_updates"] == 0
    assert len(list((root / "proposals").glob("*.prompt.json"))) == 3
