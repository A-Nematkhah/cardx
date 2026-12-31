"""External proposal transports. Credentials are never part of the run state."""

import json
import os
from hashlib import sha256
from http.client import HTTPSConnection
from urllib.parse import urlsplit

from cardx.files import atomic_write_bytes
from cardx.integrated.external_llm_interface import parse_json_strict

MAX_BYTES = 1 << 20


def digest(text):
    return sha256(text.encode("utf8")).hexdigest()


def manual_ready(root, key, prompt):
    directory = root / "proposals"
    directory.mkdir(exist_ok=True)
    path = directory / f"{key}.prompt.json"
    data = prompt.encode("utf8")
    if not path.exists():
        atomic_write_bytes(path, data)
        return False
    if path.read_bytes() != data:
        raise ValueError("Manual proposal prompt changed")
    return (directory / f"{key}.response.json").is_file()


def provider_identity():
    endpoint = os.environ.get("CARDX_PROVIDER_URL", "")
    model = os.environ.get("CARDX_PROVIDER_MODEL", "")
    url = urlsplit(endpoint)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
        or not url.path
        or not model
    ):
        raise ValueError("Expected an HTTPS chat completions URL and model")
    return digest(json.dumps([endpoint, model]))


def http_response(prompt, approved_identity):
    if os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved" or provider_identity() != approved_identity:
        raise PermissionError("Provider scope or identity mismatch")
    token = os.environ.get("CARDX_PROVIDER_KEY")
    if not token:
        raise PermissionError("Missing provider credential")
    url = urlsplit(os.environ["CARDX_PROVIDER_URL"])
    body = json.dumps(
        dict(model=os.environ["CARDX_PROVIDER_MODEL"], messages=[dict(role="user", content=prompt)])
    )
    conn = HTTPSConnection(url.hostname, url.port, timeout=60)
    try:
        conn.request(
            "POST", url.path, body, {"Content-Type": "application/json", "Authorization": "Bearer " + token}
        )
        reply = conn.getresponse()
        if reply.status != 200:
            raise ValueError()
        raw = reply.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError()
        content = parse_json_strict(raw.decode("utf8"))["choices"][0]["message"]["content"]
        if not isinstance(content, str) or token in content:
            raise ValueError()
        return content
    except Exception:
        raise RuntimeError("Provider dispatch failed; reconcile the reservation before retrying") from None
    finally:
        conn.close()


def response(root, key, request, backend):
    if request["source"] == "manual":
        path = root / "proposals" / f"{key}.response.json"
        if path.stat().st_size > MAX_BYTES:
            raise ValueError("Manual response is too large")
        return path.read_bytes().decode("utf8")
    if backend is None:
        raise PermissionError("Offline execution cannot dispatch HTTP")
    backend.guard()
    return http_response(request["prompt"], backend.grant["provider_sha256"])
