"""Scoped xAI Chat Completions transport for integrated H4 generations."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from time import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from cardx.auth_seal import seal_authorization, verify_authorization_digest
from cardx.files import atomic_write_bytes
from cardx.h4.generation import REQUIRED_SLOTS
from cardx.h5.contracts import H5Error
from cardx.integrated.external_llm_interface import (
    active_component_registry, generation_prompt_packet, h4_json_schema, load_json_strict,
    parse_json_strict, protected_event_contract,
)
from cardx.llm import ENDPOINTS, NoRedirect, api_key_for
from cardx.resources import AuthorizationLedger
from cardx.transitions import write_json

SCOPE = "CARDX_XAI_H4_THREE_GENERATION_V1"
MODEL = "grok-4.3"
MAX_GENERATIONS = 3
MAX_INPUT = 10_000
MAX_OUTPUT = 2_048
MAX_TICKS = 1_000_000_000  # USD 0.10; 1 USD = 10^10 ticks
# Standard grok-4.3 rates: $1.25 / 1M input, $2.50 / 1M output.
# 10000 * 1.25e-6 + 2048 * 2.50e-6 = USD 0.01762.
RESERVE_TICKS = 176_200_000
MAX_RESPONSE_BYTES = 1_048_576
CHAT_FRAMING_TOKENS = 256
DISPATCH_TIMEOUT_SECONDS = 180
TOKENIZE_URL = "https://api.x.ai/v1/tokenize-text"
INPUT_USD_PER_MILLION = 1.25
OUTPUT_USD_PER_MILLION = 2.50


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def immutable_json(path, value):
    if path.exists():
        if load_json_strict(path) != value:
            raise H5Error(f"Existing {path.name} differs from the computed document")
    else:
        write_json(path, value)


def worst_case_request_usd():
    return (MAX_INPUT * INPUT_USD_PER_MILLION + MAX_OUTPUT * OUTPUT_USD_PER_MILLION) / 1_000_000


def verify_grant(grant, root):
    from cardx.environment_profile import H10, environment_contract

    digest = verify_authorization_digest(grant)
    if (grant.get("scope") != SCOPE or grant.get("researcher_approved") is not True
            or grant.get("run_root") != str(root.resolve())
            or grant.get("provider") != "xai" or grant.get("model") != MODEL
            or grant.get("reasoning_effort") != "none" or grant.get("automatic_retries") != 0
            or grant.get("max_input_tokens") != MAX_INPUT or grant.get("max_output_tokens") != MAX_OUTPUT
            or type(grant.get("generations")) is not int or not 1 <= grant["generations"] <= MAX_GENERATIONS
            or type(grant.get("max_requests")) is not int or not 1 <= grant["max_requests"] <= grant["generations"]
            or type(grant.get("cost_ceiling_ticks")) is not int or not 0 < grant["cost_ceiling_ticks"] <= MAX_TICKS
            or grant.get("h5_selective_refinement") is not False
            or grant.get("vanilla_fallback") is not False
            or grant.get("held_out_access") is not False):
        raise H5Error("Invalid xAI campaign grant")
    profile = grant.get("environment_profile", H10)
    if "evolution_contract" in grant:
        from cardx.evolution_v2 import VERSION
        from cardx.environment_profile import H15
        if (grant["evolution_contract"] != VERSION or profile != H15
                or grant.get("donor_bootstrap") != "CAMPAIGN_OWNED_NATIVE_V1"
                or grant["generations"] != 3 or grant["max_requests"] != 3):
            raise H5Error("Evolution V2 is bound to the fixed H15 campaign")
    for field, contract in (("adaptive_stopping", "AGS_V1"), ("dynamic_bank", "DEB_V1")):
        if field not in grant:
            continue
        config = grant[field]
        if (not grant.get("evolution_contract") or not isinstance(config, dict)
                or set(config) != {"version", "parameters"} or config["version"] != contract):
            raise H5Error(f"Invalid sealed H15 {field} configuration")
        if field == "adaptive_stopping":
            from cardx.integrated.adaptive_stopping import StoppingThresholds

            StoppingThresholds.from_config(config["parameters"])
        else:
            from cardx.integrated.dynamic_bank import Composition

            Composition.from_config(config["parameters"])
    if profile != H10:
        bootstrap = grant.get("donor_bootstrap")
        donor = grant.get("h15_donor")
        if bootstrap == "CAMPAIGN_OWNED_NATIVE_V1":
            if donor or grant.get("new_donor_training") != 300_000:
                raise H5Error("Campaign-owned H15 grant cannot carry a pre-existing donor pin")
            if (grant.get("donor_training_ceiling") != 300_000 or grant.get("donor_evaluation_ceiling") != 0
                    or grant.get("donor_reconstruction_ceiling") != 1_800
                    or grant.get("donor_inclusive_committed_training_ceiling") != 1_650_000
                    or grant.get("donor_inclusive_charged_training_ceiling") != 1_830_000
                    or grant.get("donor_inclusive_reconstruction_ceiling") != 7_200):
                raise H5Error("Campaign-owned H15 grant is missing donor resource ceilings")
        elif bootstrap == "EXTERNAL_FROZEN_MODE_A":
            if not isinstance(donor, dict) or donor.get("environment_contract") != environment_contract(profile):
                raise H5Error("H15 grant environment and donor differ")
            if "experience_bank_version" in donor:
                raise H5Error("A DEB publication cannot serve as an external campaign donor")
            if grant.get("new_donor_training") != 0:
                raise H5Error("External frozen H15 donor cannot authorize new donor training")
        else:
            raise H5Error("H15 grant must declare campaign-owned acquisition or an external frozen donor")
    elif "h15_donor" in grant or "donor_bootstrap" in grant:
        raise H5Error("H10 grant includes an incompatible donor")
    issued, expires = grant["issued_epoch_seconds"], grant["expires_epoch_seconds"]
    if not issued <= time() < expires <= issued + 21 * 3600:
        raise H5Error("xAI campaign grant is outside its original 21-hour window")
    return digest


def request_body(generation, feedback, *, environment_profile="H10"):
    if (generation == 1 and feedback is not None
            or generation > 1 and (not feedback or feedback.get("generation") != generation - 1)):
        raise H5Error("xAI prompt requires the immediately preceding development packet")
    from cardx.environment_profile import H10, environment_contract, h15_configuration

    packet = {
        "slot_schema": h4_json_schema(), "component_registry": active_component_registry(),
        "protected_events": protected_event_contract(),
        "generation": generation, "prior_development_feedback": feedback,
    }
    if environment_profile != H10:
        packet["environment"] = h15_configuration() | {"contract": environment_contract(environment_profile)}
    prompt = generation_prompt_packet()["exact_prompt"] + "\n" + encoded(packet).decode("utf-8")
    return {
        "model": MODEL, "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}, "max_completion_tokens": MAX_OUTPUT,
        "reasoning_effort": "none", "n": 1, "stream": False,
    }


def prompt_text(body):
    messages = body.get("messages") if isinstance(body, dict) else None
    if (not isinstance(messages, list) or len(messages) != 1
            or not isinstance(messages[0], dict) or messages[0].get("role") != "user"
            or not isinstance(messages[0].get("content"), str)):
        raise H5Error("xAI request must contain exactly one user prompt")
    return messages[0]["content"]


def byte_token_upper_bound(prompt):
    """UTF-8 bytes plus a fixed chat-framing allowance. Valid because BPE tokens are non-empty."""
    if not isinstance(prompt, str) or not prompt:
        raise H5Error("xAI prompt is empty")
    return len(prompt.encode("utf-8")) + CHAT_FRAMING_TOKENS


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


def seal_live_grant(*, run_root, evidence_root, runtime_binding, seed_registry,
                    issued_epoch_seconds, expires_epoch_seconds, environment_profile="H10", h15_donor=None,
                    donor_bootstrap=None, evolution_contract=None, adaptive_stopping=None, dynamic_bank=None):
    from cardx.environment_profile import H10, environment_contract

    grant = {
        "scope": SCOPE, "researcher_approved": True, "fixture_only": False, "provider": "xai",
        "model": MODEL, "reasoning_effort": "none", "automatic_retries": 0, "generations": 3,
        "max_requests": 3, "max_input_tokens": MAX_INPUT, "max_output_tokens": MAX_OUTPUT,
        "cost_ceiling_ticks": MAX_TICKS, "run_root": str(Path(run_root).resolve()),
        "evidence_root": str(Path(evidence_root).resolve()), "runtime_binding": runtime_binding,
        "seed_registry": seed_registry, "issued_epoch_seconds": int(issued_epoch_seconds),
        "expires_epoch_seconds": int(expires_epoch_seconds), "h5_selective_refinement": False,
        "vanilla_fallback": False, "held_out_access": False, "new_donor_training": 0,
        "committed_training_ceiling": 1_350_000, "charged_training_ceiling": 1_530_000,
        "charged_evaluation_ceiling": 132_000, "reconstruction_ceiling": 5_400,
        "slots_per_generation": 3, "policy": "SHARED_THIN_3_V1",
        "official_pricing": {
            "model": MODEL, "input_usd_per_million": INPUT_USD_PER_MILLION,
            "output_usd_per_million": OUTPUT_USD_PER_MILLION, "long_context_threshold_tokens": 200_000,
            "source": "https://docs.grok.com/developers/models/grok-4.3",
        },
        "worst_case_request_usd": worst_case_request_usd(),
        "endpoint": ENDPOINTS["xai"][0],
    }
    if environment_profile != H10:
        contract = environment_contract(environment_profile)
        if h15_donor is not None:
            if "experience_bank_version" in h15_donor:
                raise H5Error("A DEB publication cannot serve as an external campaign donor")
            if donor_bootstrap not in (None, "EXTERNAL_FROZEN_MODE_A"):
                raise H5Error("An external H15 donor pin selects the frozen Mode A comparison path")
            if h15_donor.get("environment_contract") != contract:
                raise H5Error("H15 requires a separately pinned compatible donor")
            grant.update(environment_profile=environment_profile, h15_donor=h15_donor,
                         donor_bootstrap="EXTERNAL_FROZEN_MODE_A", new_donor_training=0)
        else:
            if donor_bootstrap not in (None, "CAMPAIGN_OWNED_NATIVE_V1"):
                raise H5Error("Fresh H15 campaigns acquire their donor inside the campaign")
            grant.update(
                environment_profile=environment_profile, donor_bootstrap="CAMPAIGN_OWNED_NATIVE_V1",
                new_donor_training=300_000, donor_training_ceiling=300_000,
                donor_evaluation_ceiling=0, donor_reconstruction_ceiling=1_800,
                donor_inclusive_committed_training_ceiling=1_650_000,
                donor_inclusive_charged_training_ceiling=1_830_000,
                donor_inclusive_reconstruction_ceiling=7_200,
            )
    elif h15_donor is not None or donor_bootstrap is not None:
        raise H5Error("An H15 donor cannot be used in the H10 campaign")
    if adaptive_stopping is not None:
        grant["adaptive_stopping"] = adaptive_stopping
    if dynamic_bank is not None:
        grant["dynamic_bank"] = dynamic_bank
    if evolution_contract is not None:
        grant["evolution_contract"] = evolution_contract
    if evolution_contract is not None or adaptive_stopping is not None or dynamic_bank is not None:
        sealed = seal_authorization(grant)
        verify_grant(sealed, Path(run_root))
        return sealed
    return seal_authorization(grant)


@dataclass(frozen=True)
class XaiTransport:
    credential_root: Path

    def credential_available(self):
        return bool(api_key_for("xai", root=self.credential_root))

    def _authorized_request(self, url, payload, timeout):
        key = api_key_for("xai", root=self.credential_root)
        if not key:
            raise H5Error("xAI credential unavailable")
        key_bytes = key.encode("ascii")
        body = payload if isinstance(payload, bytes) else encoded(payload)
        if key_bytes in body:
            raise H5Error("Credential unexpectedly present in xAI prompt")
        request = Request(url, data=body, method="POST", headers={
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

    def tokenize_count(self, prompt):
        raw, _ = self._authorized_request(TOKENIZE_URL, {"model": MODEL, "text": prompt}, 30)
        try:
            payload = parse_json_strict(raw.decode("utf-8"))
            tokens = payload["token_ids"]
            if not isinstance(tokens, list) or not tokens:
                raise ValueError
            return len(tokens)
        except (UnicodeError, ValueError, KeyError, TypeError, RecursionError):
            raise H5Error("xAI tokenize-text response is unusable for input admission") from None

    def input_upper_bound(self, body):
        prompt = prompt_text(body)
        bound = byte_token_upper_bound(prompt)
        if bound <= MAX_INPUT:
            return bound
        # Byte count can exceed the cap while billed tokens still fit. Count the exact
        # prompt with the free tokenize endpoint, then add chat-framing tokens.
        return self.tokenize_count(prompt) + CHAT_FRAMING_TOKENS

    def send(self, body, timeout):
        return self._authorized_request(ENDPOINTS["xai"][0], body, timeout)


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
        profile = self.grant.get("environment_profile", "H10")
        if self.grant.get("evolution_contract") and generation > 1:
            from cardx.integrated.evolution_campaign import evolutionary_request
            request = evolutionary_request(generation, feedback, profile)
        else:
            request = request_body(generation, feedback, environment_profile=profile)
        body = encoded(request)
        request_id = f"{self.root}#generation-{generation}"
        request_sha = sha256(body).hexdigest()
        request_file = root / "request.json"
        prompt_file = root / "prompt.txt"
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
            reserved = sum(r["metadata"]["reserved_ticks"] for r in reservations)
            if reserved + RESERVE_TICKS > self.grant["cost_ceiling_ticks"]:
                raise H5Error("xAI cost reservation exceeds the remaining authorization")
            remaining_usd = (self.grant["cost_ceiling_ticks"] - reserved) / 10_000_000_000
            if worst_case_request_usd() > remaining_usd:
                raise H5Error("xAI worst-case request cost exceeds the remaining monetary authorization")
            bound = self.transport.input_upper_bound(request)
            if type(bound) is not int or not 1 <= bound <= MAX_INPUT:
                raise H5Error("xAI complete input exceeds the qualified pre-dispatch token limit")
            prompt = prompt_text(request)
            if prompt_file.exists() and prompt_file.read_text(encoding="utf-8") != prompt:
                raise H5Error("Existing prompt.txt differs from the computed prompt")
            if not prompt_file.exists():
                atomic_write_bytes(prompt_file, prompt.encode("utf-8"))
            immutable_json(root / "input_admission.json", {
                "generation": generation, "input_upper_bound": bound,
                "utf8_bytes": len(prompt.encode("utf-8")), "max_input_tokens": MAX_INPUT,
                "chat_framing_tokens": CHAT_FRAMING_TOKENS,
                "used_tokenize": byte_token_upper_bound(prompt) > MAX_INPUT,
            })
            immutable_json(request_file, request)
            self.journal.seal_open(authorization_sha256=f"{self.digest}:{generation}", attempt_key=request_id,
                                   interactions={}, metadata=self._metadata(generation, request_sha))
            remaining = self.grant["expires_epoch_seconds"] - time()
            if remaining <= 0:
                raise H5Error("xAI grant expired after reservation")
            raw, provider_request_id = self.transport.send(body, min(DISPATCH_TIMEOUT_SECONDS, remaining))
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
