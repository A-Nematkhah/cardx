"""Run the authorized one-use E1.1 proposal-only requalification."""
import hashlib
import os
from pathlib import Path
import shutil
import sys
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from cardx.llm import ENDPOINTS, NoRedirect, api_key_for
from cardx.integrated.xai_generation import completion

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[4]
OLD = REPO / "handover/CARDX_E1_1_EVOLUTION_V2_QUALIFICATION"
sys.path.insert(0, str(OLD))
import run_e11 as frozen


def post(body, key):
    """Use the frozen endpoint without proxy, redirect or transport retry."""
    url = ENDPOINTS["xai"][0]
    assert url == "https://api.x.ai/v1/chat/completions"
    private = key.encode("ascii")
    if private in body:
        raise ValueError("Credential unexpectedly present in frozen request")
    req = Request(url, data=body, method="POST", headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json",
    })
    try:
        try:
            response = build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=45)
        except HTTPError as exc:
            response = exc
        with response:
            status = response.code
            raw = response.read(frozen.MAX_RESPONSE_BYTES + 1)
            request_id = response.headers.get("x-request-id")
    except (URLError, OSError, TimeoutError):
        return None, None, None
    if len(raw) > frozen.MAX_RESPONSE_BYTES or private in raw or frozen.SECRET_PATTERN.search(raw.decode("utf-8", errors="replace")):
        raw = None
    if request_id and (key in request_id or frozen.SECRET_PATTERN.search(request_id)):
        request_id = None
    return status, raw, request_id


def main():
    if os.environ.get("CARDX_EXECUTION_SCOPE") != "offline":
        raise RuntimeError("Physical execution must be disabled")
    frozen.OUT = OUT
    ledger = frozen.AuthorizationLedger(OUT / "REQUEST_LEDGER.jsonl")
    if ledger.entries():
        raise RuntimeError("Existing dispatch seals prohibit rerun")
    if len(sys.argv) != 2 or sys.argv[1] not in ("prepare", "dispatch", "analyze"):
        raise ValueError("Choose prepare, dispatch, or analyze")
    if sys.argv[1] == "analyze":
        # Analysis is called separately so it also works after a settled dispatch.
        return
    if sys.argv[1] == "prepare":
        shutil.copyfile(OLD / "analyze_e11.py", OUT / "analyze_e11.py")
        frozen.preflight()
        report = frozen.read(OUT / "FROZEN_PROTOCOL.json")
        report.update(researcher_authorization="Real campaign renewed authorization SHA256 e6e5588c840d7c9f3726000c521b4416ddaabc2c0a6c9cb94d02fdf463b44468",
                      strict_transport_sha256=frozen.file_sha256(Path(__file__)),
                      stop_on_first_access_or_ambiguous_failure=True,
                      observed_pricing_at_utc=frozen.utc())
        frozen.write_json(OUT / "FROZEN_PROTOCOL.json", report)
        frozen.authorize()
        return
    digest, manifest = frozen.verify_execution()
    protocol = frozen.read(OUT / "FROZEN_PROTOCOL.json")
    assert protocol["strict_transport_sha256"] == frozen.file_sha256(Path(__file__))
    key = api_key_for("xai", root=REPO)
    if not key:
        raise RuntimeError("Secure xAI credential unavailable")
    owner = OUT / "dispatch-owner"
    owner.mkdir(exist_ok=True)
    stage = OUT / "provider"
    stage.mkdir(exist_ok=True)
    with frozen.writer_lock(owner):
        if ledger.entries():
            raise RuntimeError("Dispatch already consumed")
        for record in manifest["requests"]:
            tag = record["context"]
            body = record["body_utf8"].encode("utf-8")
            assert hashlib.sha256(body).hexdigest() == record["body_sha256"]
            assert (len(ledger.entries()) + 1) * frozen.RESERVE_TICKS <= frozen.COST_CAP
            ledger.seal_open(authorization_sha256=f"{digest}:{tag}", attempt_key=tag, interactions={},
                             metadata={"body_sha256": record["body_sha256"], "reserved_ticks": frozen.RESERVE_TICKS,
                                       "grant_sha256": digest, "dispatched_at_utc": frozen.utc()})
            status, raw, request_id = post(body, key)
            capture = {"context": tag, "http_status": status, "body_sha256": record["body_sha256"],
                       "provider_request_id": request_id, "received_at_utc": frozen.utc()}
            if status == 200 and raw is not None:
                path = stage / f"{tag}.response.json"
                capture.update(status="RECEIVED", authenticated_transport=True)
            else:
                path = stage / f"{tag}.error.raw"
                capture.update(status="UNRESOLVED_OR_REJECTED", reservation_retained=True,
                               safe_error=f"xAI returned HTTP {status}" if status is not None else "Transport ambiguous")
            if raw is not None:
                frozen.atomic_write_bytes(path, raw)
                capture["response_sha256"] = frozen.file_sha256(path)
            frozen.write_json(stage / f"{tag}.capture.json", capture)
            print(f"{tag}: {status or 'AMBIGUOUS'}", flush=True)
            if status != 200 or raw is None:
                break
            try:
                usage = frozen.parse_json_strict(raw.decode()).get("usage") or {}
                bounded = all(type(usage.get(k)) is int and 0 <= usage[k] <= ceiling for k, ceiling in
                              (("prompt_tokens", frozen.MAX_INPUT), ("completion_tokens", frozen.MAX_OUTPUT),
                               ("cost_in_usd_ticks", frozen.RESERVE_TICKS)))
            except (ValueError, KeyError, TypeError, AttributeError):
                bounded = False
            if not bounded:
                break


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "analyze":
        frozen.OUT = OUT
        import runpy
        runpy.run_path(str(OUT / "analyze_e11.py"), run_name="__main__")
    else:
        main()
