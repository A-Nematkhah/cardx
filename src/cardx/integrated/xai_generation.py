"""Scoped xAI Chat Completions transport for integrated H4 generations."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from time import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from cardx.auth_seal import verify_authorization_digest
from cardx.files import atomic_write_bytes
from cardx.h5.contracts import H5Error
from cardx.integrated.external_llm_interface import (
    active_component_registry, generation_prompt_packet, h4_json_schema, load_json_strict,
    parse_json_strict, protected_event_contract,
)
from cardx.h4.generation import REQUIRED_SLOTS
from cardx.llm import ENDPOINTS, NoRedirect, api_key_for
from cardx.resources import AuthorizationLedger
from cardx.transitions import write_json

SCOPE = "CARDX_XAI_H4_THREE_GENERATION_V1"
MODEL = "grok-4.3"
MAX_GENERATIONS = 3
MAX_INPUT = 10_000
MAX_OUTPUT = 2_048
MAX_TICKS = 1_000_000_000  # USD 0.10
RESERVE_TICKS = 176_200_000
MAX_RESPONSE_BYTES = 1_048_576


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def immutable_json(path, value):
    if path.exists():
        if load_json_strict(path) != value:
            raise H5Error(f"Existing {path.name} differs from the computed document")
    else:
        write_json(path, value)


def verify_grant(grant, root):
    digest = verify_authorization_digest(grant)
    if (grant.get("scope") != SCOPE or grant.get("researcher_approved") is not True
            or grant.get("run_root") != str(root.resolve())
            or grant.get("provider") != "xai" or grant.get("model") != MODEL
            or grant.get("reasoning_effort") != "none" or grant.get("automatic_retries") != 0
            or grant.get("max_input_tokens") != MAX_INPUT or grant.get("max_output_tokens") != MAX_OUTPUT
            or type(grant.get("generations")) is not int or not 1 <= grant["generations"] <= MAX_GENERATIONS
            or type(grant.get("max_requests")) is not int or not 1 <= grant["max_requests"] <= grant["generations"]
            or type(grant.get("cost_ceiling_ticks")) is not int or not 0 < grant["cost_ceiling_ticks"] <= MAX_TICKS):
        raise H5Error("Invalid xAI campaign grant")
    issued, expires = grant["issued_epoch_seconds"], grant["expires_epoch_seconds"]
    if not issued <= time() < expires <= issued + 21 * 3600:
        raise H5Error("xAI campaign grant is outside its original 21-hour window")
    return digest


def request_body(generation, feedback):
    if (generation == 1 and feedback is not None
            or generation > 1 and (not feedback or feedback.get("generation") != generation - 1)):
        raise H5Error("xAI prompt requires the immediately preceding development packet")
    prompt = generation_prompt_packet()["exact_prompt"] + "\n" + encoded({
        "slot_schema": h4_json_schema(), "component_registry": active_component_registry(),
        "protected_events": protected_event_contract(),
        "generation": generation, "prior_development_feedback": feedback,
    }).decode("utf-8")
    return {
        "model": MODEL, "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}, "max_completion_tokens": MAX_OUTPUT,
        "reasoning_effort": "none", "n": 1, "stream": False,
    }


def completion(raw):
    try:
        body = parse_json_strict(raw.decode("utf-8"))
        choice, = body["choices"]
        message = choice["message"]
        usage = body["usage"]
        input_tokens = usage["prompt_tokens"]
        output_tokens = usage["completion_tokens"]
        ticks = usage["cost_in_usd_ticks"]
        reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
        if (body["model"] != MODEL or not isinstance(body["id"], str) or not body["id"].strip()
                or type(body["created"]) is not int or body["created"] <= 0
                or choice["finish_reason"] != "stop" or message["role"] != "assistant"
                or message.get("refusal") or message.get("tool_calls")
                or type(input_tokens) is not int or not 1 <= input_tokens <= MAX_INPUT
                or type(output_tokens) is not int or not 1 <= output_tokens <= MAX_OUTPUT
                or usage["total_tokens"] != input_tokens + output_tokens or reasoning != 0
                or type(ticks) is not int or not 0 <= ticks <= RESERVE_TICKS):
            raise ValueError
        envelope = parse_json_strict(message["content"])
        if not isinstance(envelope, dict) or set(envelope) != set(REQUIRED_SLOTS):
            raise ValueError
    except (UnicodeError, ValueError, KeyError, TypeError, RecursionError, AttributeError):
        raise H5Error("xAI completion violates slot, model, token, or spending contract") from None
    return envelope, {
        "model": body["model"], "response_id": body["id"], "provider_created_epoch_seconds": body["created"],
        "input_tokens": input_tokens, "output_tokens": output_tokens, "cost_in_usd_ticks": ticks,
    }


@dataclass(frozen=True)
class XaiTransport:
    credential_root: Path

    def input_upper_bound(self, body):
        # The public API counts additional undocumented chat framing and exposes no
        # input-cap field. Do not equate UTF-8 bytes or tokenize-text with billed tokens.
        raise H5Error("No qualified xAI pre-dispatch bound for full billed chat input")

    def send(self, body, timeout):
        key = api_key_for("xai", root=self.credential_root)
        if not key:
            raise H5Error("xAI credential unavailable")
        key_bytes = key.encode("ascii")
        if key_bytes in body:
            raise H5Error("Credential unexpectedly present in xAI prompt")
        request = Request(ENDPOINTS["xai"][0], data=body, method="POST", headers={
            "Authorization": "Bearer " + key, "Content-Type": "application/json",
            "Accept": "application/json",
        })
        try:
            with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                request_id = response.headers.get("x-request-id")
        except HTTPError as exc:
            raise H5Error(f"xAI returned HTTP {exc.code}; reservation retained") from None
        except (URLError, OSError, TimeoutError):
            raise H5Error("xAI transport outcome ambiguous; reservation retained") from None
        if key_bytes in raw or (request_id and key in request_id):
            raise H5Error("xAI returned credential material; response withheld")
        return raw, request_id


class GenerationProvider:
    """One durable reservation per generation, before transport, with no paid retries."""

    def __init__(self, root, grant, transport):
        self.root = Path(root).resolve()
        self.grant = grant
        self.digest = verify_grant(grant, self.root)
        if not self.fixture and type(transport) is not XaiTransport:
            raise H5Error("Real xAI execution requires the fixed authenticated transport")
        self.transport = transport
        self.journal = AuthorizationLedger(self.root.parent / ".xai-campaign-requests" / "journal.jsonl")

    @property
    def fixture(self):
        return self.grant.get("fixture_only") is True

    def reservations(self):
        return [r for r in self.journal.entries() if r["metadata"].get("campaign_sha256") == self.digest]

    def get(self, root, generation, feedback):
        verify_grant(self.grant, self.root)
        if type(generation) is not int or not 1 <= generation <= self.grant["generations"]:
            raise H5Error("xAI request falls outside the fixed generation schedule")
        request = request_body(generation, feedback)
        body = encoded(request)
        request_id = f"{self.root}#generation-{generation}"
        request_sha = sha256(body).hexdigest()
        request_file = root / "request.json"
        response_file = root / "response.json"
        capture_file = root / "response_capture.json"
        entry = self.journal.find(attempt_key=request_id)
        if entry:
            if len(entry) != 1 or entry[0]["metadata"] != self._metadata(generation, request_sha):
                raise H5Error("xAI reservation disagrees with computed request")
            if not capture_file.is_file() or not response_file.is_file():
                raise H5Error("Previously dispatched xAI request is unresolved; no retry")
            capture = load_json_strict(capture_file)
            raw = response_file.read_bytes()
            if capture["response_sha256"] != sha256(raw).hexdigest():
                raise H5Error("Recovered xAI response digest mismatch")
        else:
            if capture_file.exists() or response_file.exists():
                raise H5Error("Unexpected xAI response without a reservation")
            reservations = self.reservations()
            if len(reservations) >= self.grant["max_requests"]:
                raise H5Error("xAI request count exhausted")
            if sum(r["metadata"]["reserved_ticks"] for r in reservations) + RESERVE_TICKS > self.grant["cost_ceiling_ticks"]:
                raise H5Error("xAI cost reservation exceeds the remaining authorization")
            bound = self.transport.input_upper_bound(request)
            if type(bound) is not int or not 1 <= bound <= MAX_INPUT:
                raise H5Error("xAI complete input exceeds the qualified pre-dispatch token limit")
            immutable_json(request_file, request)
            self.journal.seal_open(authorization_sha256=f"{self.digest}:{generation}", attempt_key=request_id,
                                   interactions={}, metadata=self._metadata(generation, request_sha))
            remaining = self.grant["expires_epoch_seconds"] - time()
            if remaining <= 0:
                raise H5Error("xAI grant expired after reservation")
            raw, provider_request_id = self.transport.send(body, min(45, remaining))
            if len(raw) > MAX_RESPONSE_BYTES:
                raise H5Error("xAI response too large; reservation retained")
            atomic_write_bytes(response_file, raw)
            capture = {"response_sha256": sha256(raw).hexdigest(), "request_sha256": request_sha,
                       "provider_request_id": provider_request_id, "fixture_only": self.fixture}
            immutable_json(capture_file, capture)
        if (load_json_strict(request_file) != request or capture["request_sha256"] != request_sha
                or capture["fixture_only"] != self.fixture):
            raise H5Error("xAI response provenance identity mismatch")
        proposals, provenance = completion(raw)
        provenance.update(capture, provider="xai", generation=generation, authorization_sha256=self.digest,
                          authenticated_transport=not self.fixture, endpoint=ENDPOINTS["xai"][0])
        immutable_json(root / "provider_receipt.json", provenance)
        return proposals, provenance

    def _metadata(self, generation, request_sha):
        return {"campaign_sha256": self.digest, "generation": generation,
                "request_sha256": request_sha, "reserved_ticks": RESERVE_TICKS}
