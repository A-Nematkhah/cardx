import io
import json
from time import time
from urllib.error import URLError
from urllib.request import ProxyHandler

import pytest

from cardx.files import file_sha256
from cardx.integrated import provider_pilot as pilot
from cardx.h4.composer import archived_modular_specs
from cardx.llm import NoRedirect
from cardx.transitions import write_json


@pytest.fixture
def operator(tmp_path, monkeypatch):
    monkeypatch.setattr(pilot, "ROOT", tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-key-never-log")

    def prepare(name="pilot"):
        root = tmp_path / name
        grant_path = tmp_path / f"{name}-grant.json"
        grant = pilot.prepare(root, grant_path)
        now = int(time())
        grant.update(approved=True, issued_epoch_seconds=now-1, expires_epoch_seconds=now+120)
        write_json(grant_path, grant)
        return root, grant_path, grant

    return prepare


@pytest.mark.parametrize("disposition", ["admitted", "invalid", "unknown"])
def test_pilot_records_exact_transport_and_never_redispatches(monkeypatch, operator, disposition):
    root, grant_path, _ = operator()
    sent = []

    class Response(io.BytesIO):
        headers = {"x-request-id": "req-fixture"}

    def open_request(request, *, timeout):
        sent.append(request)
        assert timeout == 45
        assert request.full_url == "https://api.openai.com/v1/chat/completions"
        assert request.get_method() == "POST"
        assert request.get_header("Authorization") == "Bearer fixture-key-never-log"
        assert request.get_header("X-client-request-id")
        body = json.loads(request.data)
        assert body == pilot.build_request()
        assert body["service_tier"] == "default" and body["max_completion_tokens"] == 2048
        assert body["store"] is False and "tools" not in body
        if disposition == "unknown":
            raise URLError("unavailable")
        specs = archived_modular_specs()
        rewards = {f"slot_{i}": specs[key].to_dict() for i, key in enumerate(("A", "B", "C"))}
        completion = {
            "id": "chatcmpl-fixture", "created": 1797500000,
            "model": pilot.MODEL if disposition == "admitted" else "unexpected-model",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(rewards)}}],
            "usage": {"prompt_tokens": 23, "completion_tokens": 50, "total_tokens": 73},
        }
        return Response(json.dumps(completion).encode())

    def opener(proxy, redirect):
        assert isinstance(proxy, ProxyHandler) and proxy.proxies == {}
        assert isinstance(redirect, NoRedirect)
        return type("FakeTransport", (), {"open": staticmethod(open_request)})()

    monkeypatch.setattr(pilot, "build_opener", opener)
    receipt = pilot.execute(root, grant_path, file_sha256(grant_path))
    assert receipt["status"] == {
        "admitted": "ADMITTED", "invalid": "PROVIDER_RESPONSE_INVALID", "unknown": "TRANSPORT_OUTCOME_UNKNOWN",
    }[disposition]
    assert receipt["reserved_cost_usd_cents"] == 32
    if disposition != "unknown":
        assert receipt["provider_request_id"] == "req-fixture"
        assert receipt["response_sha256"] == file_sha256(root / "response.json")
    if disposition == "admitted":
        assert receipt["admission"]["status"] == "complete"
        assert receipt["resolved_model"] == pilot.MODEL
    changed_root, changed_grant, _ = operator("second")
    with pytest.raises(PermissionError, match="already sealed"):
        pilot.execute(changed_root, changed_grant, file_sha256(changed_grant))
    assert len(sent) == 1
    assert b"fixture-key-never-log" not in (root / "receipt.json").read_bytes()


@pytest.mark.parametrize("changes", [{"approved": False}, {"max_cost_usd_cents": 10}, {"expires_epoch_seconds": 0}])
def test_invalid_approval_never_reaches_transport(operator, monkeypatch, changes):
    root, grant_path, grant = operator()
    grant.update(changes)
    write_json(grant_path, grant)
    monkeypatch.setattr(pilot, "build_opener", lambda *_: pytest.fail("unexpected provider request"))
    with pytest.raises(PermissionError):
        pilot.execute(root, grant_path, file_sha256(grant_path))
