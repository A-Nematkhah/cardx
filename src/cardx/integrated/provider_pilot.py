"""One separately authorized OpenAI request for H4 connectivity and provenance."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from time import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

from cardx.files import atomic_write_bytes, file_sha256
from cardx.integrated.external_llm_interface import (
    active_component_registry, admit_recorded_completion, generation_prompt_packet,
    h4_json_schema, load_json_strict, protected_event_contract,
)
from cardx.llm import ENDPOINTS, NoRedirect
from cardx.resources import AuthorizationLedger
from cardx.transitions import write_json

ROOT = Path(__file__).resolve().parents[3]
PILOT_ID = "cardx-h4-openai-connectivity-v1"
MODEL = "gpt-5.4-mini-2026-03-17"
MAX_INPUT_ACCEPTED = 10_000
MAX_OUTPUT = 2_048
MAX_RESPONSE_BYTES = 1_048_576
TIMEOUT_SECONDS = 45
# Standard direct endpoint pricing in USD per million tokens.
INPUT_RATE = 0.75
OUTPUT_RATE = 4.50
CONTEXT_WINDOW = 400_000
MAX_COST_CENTS = 32


def build_request() -> dict:
    prompt = generation_prompt_packet()["exact_prompt"] + "\n" + json.dumps({
        "slot_schema": h4_json_schema(),
        "component_registry": active_component_registry(),
        "protected_events": protected_event_contract(),
    }, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return {
        "model": MODEL, "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}, "max_completion_tokens": MAX_OUTPUT,
        "reasoning_effort": "none", "n": 1, "stream": False, "store": False,
        "service_tier": "default",
    }


def _pilot_contract(run_root: Path, request_path: Path) -> dict:
    return {
        "pilot_id": PILOT_ID, "purpose": "PROVIDER_CONNECTIVITY_AND_H4_ADMISSION_ONLY",
        "provider": "openai", "endpoint": ENDPOINTS["openai"][0], "model": MODEL,
        "run_root": str(run_root.resolve()), "request_sha256": file_sha256(request_path),
        "max_requests": 1, "max_retries": 0, "max_cost_usd_cents": MAX_COST_CENTS,
        "timeout_seconds": TIMEOUT_SECONDS, "simulator_steps": 0, "training_steps": 0,
    }


def prepare(run_root: Path, proposal_path: Path) -> dict:
    if proposal_path.exists():
        raise FileExistsError(proposal_path)
    run_root.mkdir(parents=True, exist_ok=False)
    body = build_request()
    request_path = run_root / "request.json"
    write_json(request_path, body)
    atomic_write_bytes(run_root / "prompt.txt", body["messages"][0]["content"].encode("utf-8"))
    proposal = {
        **_pilot_contract(run_root, request_path),
        "approved": False, "issued_epoch_seconds": None, "expires_epoch_seconds": None,
    }
    proposal_path.parent.mkdir(parents=True, exist_ok=True)
    write_json(proposal_path, proposal)
    return proposal


def execute(run_root: Path, approval_path: Path, approval_sha256: str) -> dict:
    if file_sha256(approval_path) != approval_sha256:
        raise PermissionError("Approval file does not match the operator-supplied digest")
    grant = load_json_strict(approval_path)
    request_path = run_root / "request.json"
    contract = _pilot_contract(run_root, request_path)
    extra = {"approved", "issued_epoch_seconds", "expires_epoch_seconds"}
    if (
        set(grant) != set(contract) | extra
        or grant["approved"] is not True
        or any(type(grant[k]) is not type(v) or grant[k] != v for k, v in contract.items())
    ):
        raise PermissionError("Invalid connectivity-only approval")
    now = time()
    issued, expires = grant["issued_epoch_seconds"], grant["expires_epoch_seconds"]
    if type(issued) is not int or type(expires) is not int or not issued <= now < expires <= issued + 3600:
        raise PermissionError("Pilot approval is outside its one-hour window")
    if (CONTEXT_WINDOW * INPUT_RATE + MAX_OUTPUT * OUTPUT_RATE) / 10_000 > MAX_COST_CENTS:
        raise PermissionError("The token-based pricing bound exceeds the reserved cents")
    request_bytes = request_path.read_bytes()
    request_body = build_request()
    prompt_path = run_root / "prompt.txt"
    if (sha256(request_bytes).hexdigest() != grant["request_sha256"] or json.loads(request_bytes) != request_body
            or prompt_path.read_bytes() != request_body["messages"][0]["content"].encode("utf-8")):
        raise PermissionError("Pilot inputs differ from the frozen request")
    key = os.environ.get(ENDPOINTS["openai"][1])
    if not key or not key.isascii() or any(c.isspace() for c in key):
        raise PermissionError("Set OPENAI_API_KEY in the process environment")
    local_id = str(uuid4())
    ledger = AuthorizationLedger(ROOT / "runs" / ".provider-connectivity" / "requests.jsonl")
    ledger.seal_open(authorization_sha256=approval_sha256, attempt_key=PILOT_ID, interactions={},
                     metadata={**contract, "client_request_id": local_id})
    receipt = {
        **contract, "approval_sha256": approval_sha256, "client_request_id": local_id,
        "reserved_cost_usd_cents": MAX_COST_CENTS, "status": "REQUEST_RESERVED",
    }
    receipt_path = run_root / "receipt.json"
    write_json(receipt_path, receipt)
    request = Request(contract["endpoint"], data=request_bytes, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
        "X-Client-Request-Id": local_id, "Accept": "application/json",
    })
    try:
        # Direct TLS with certificate verification, no environment proxy or redirects.
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=TIMEOUT_SECONDS) as response:
            request_id = response.headers.get("x-request-id")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        receipt.update(status="HTTP_ERROR", http_status=exc.code)
        write_json(receipt_path, receipt)
        return receipt
    except (TimeoutError, URLError, OSError):
        receipt["status"] = "TRANSPORT_OUTCOME_UNKNOWN"
        write_json(receipt_path, receipt)
        return receipt
    if len(raw) > MAX_RESPONSE_BYTES or key.encode("ascii") in raw:
        receipt["status"] = "RESPONSE_REJECTED_BEFORE_STORAGE"
        write_json(receipt_path, receipt)
        return receipt
    raw_path = run_root / "response.json"
    atomic_write_bytes(raw_path, raw)
    receipt.update(status="RESPONSE_RECEIVED", response_sha256=file_sha256(raw_path))
    if request_id and key not in request_id:
        receipt["provider_request_id"] = request_id
    write_json(receipt_path, receipt)
    try:
        if not request_id or key in request_id:
            raise ValueError("Missing or unusable provider request ID")
        captured = admit_recorded_completion(
            raw_path, response_sha256=receipt["response_sha256"], prompt=prompt_path,
            prompt_sha256=file_sha256(prompt_path), model=MODEL, request_id=request_id,
            max_input_tokens=MAX_INPUT_ACCEPTED, max_output_tokens=MAX_OUTPUT,
        )
    except (RuntimeError, ValueError, TypeError, RecursionError):
        receipt["status"] = "PROVIDER_RESPONSE_INVALID"
        write_json(receipt_path, receipt)
        return receipt
    receipt.update(
        status="ADMITTED" if captured["admission"]["status"] == "complete" else "ADMISSION_REJECTED",
        provider_request_id=request_id, provider_completion_id=captured["response_id"],
        resolved_model=captured["resolved_model"], created_at_utc=captured["created_at_utc"],
        input_tokens=captured["input_tokens"], output_tokens=captured["output_tokens"],
        prompt_sha256=captured["prompt_sha256"], admission=captured["admission"],
    )
    write_json(receipt_path, receipt)
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", type=Path, metavar="PROPOSAL")
    action.add_argument("--execute", type=Path, metavar="APPROVAL")
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--approval-sha256")
    args = parser.parse_args(argv)
    if args.prepare:
        prepare(args.run_root, args.prepare)
        return 0
    if not args.approval_sha256:
        parser.error("--execute requires a separately approved manifest digest")
    result = execute(args.run_root, args.execute, args.approval_sha256)
    print(result["status"])
    return 0 if result["status"] == "ADMITTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
