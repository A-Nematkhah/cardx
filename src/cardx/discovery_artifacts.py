"""Write-once experiment evidence with integrity and request reservation."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from cardx.files import atomic_write_text
from cardx.llm import ProviderError
from cardx.scenarios import canonical_digest
from cardx.transitions import read_json, write_json


class IntegrityError(RuntimeError):
    pass


class BudgetError(RuntimeError):
    pass


def sealed(path, value):
    if path.exists():
        if load(path) != value:
            raise IntegrityError(f"Artifact differs: {path.name}")
        return
    write_json(path, {"data": value, "sha256": canonical_digest(value)})


def load(path):
    value = read_json(path)
    if canonical_digest(value["data"]) != value.get("sha256"):
        raise IntegrityError(f"Artifact hash mismatch: {path.name}")
    return value["data"]


def text(path, value):
    if path.exists():
        if path.read_text(encoding="utf-8") != value:
            raise IntegrityError(f"Artifact differs: {path.name}")
    else:
        atomic_write_text(path, value)


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


@dataclass
class Budget:
    root: Path
    config: object
    started: float
    prior_seconds: float = 0.0

    def disk_bytes(self):
        return sum(path.stat().st_size for path in self.root.rglob("*") if path.is_file())

    def wall_seconds(self):
        return self.prior_seconds + perf_counter() - self.started

    def check(self):
        if self.wall_seconds() >= self.config.max_wall_seconds:
            raise BudgetError("wall budget exhausted")
        if self.disk_bytes() >= self.config.max_disk_bytes:
            raise BudgetError("disk budget exhausted")

    def check_work(self, phase, planned):
        self.check()
        if phase == "training":
            shards = (shard for file in self.root.glob("iterations/*/training/seed_*/transitions/manifest.json")
                      for shard in read_json(file)["shards"])
            used = sum(row["last"] - row["first"] + 1 for row in shards)
            limit = self.config.max_train_steps
        else:
            used = sum(read_json(path)["environment_steps"]
                       for path in self.root.glob("iterations/*/training/seed_*/resources/validation-*.json"))
            limit = self.config.max_eval_steps
        if used + planned > limit:
            raise BudgetError(f"{phase} transition budget exhausted")

    def requests(self):
        return [load(file) for file in sorted(self.root.glob("iterations/*/requests/*/*/reservation.json"))]

    def ask(self, directory, client, kind, prompt_value):
        prompt_value = client.redact(prompt_value)
        for attempt in range(client.config.retries + 1):
            slot = directory / f"attempt_{attempt:02d}"
            reservation = slot / "reservation.json"
            response = slot / "response.json"
            reserved = len(prompt_value.encode("utf-8")) + 256 + client.config.output_tokens
            charge = {"kind": kind, "prompt": prompt_value, "prompt_sha256": digest(prompt_value),
                      "reserved_tokens": reserved}
            if reservation.is_file():
                sealed(reservation, charge)
                if not response.is_file() and client.config.provider != "mock":
                    raise IntegrityError("An external request has unknown completion; automatic resubmission blocked")
            else:
                self.check()
                requests = self.requests()
                if len(requests) >= self.config.max_requests:
                    raise BudgetError("request budget exhausted")
                if sum(row["reserved_tokens"] for row in requests) + reserved > self.config.max_tokens:
                    raise BudgetError("token reservation budget exhausted")
                slot.mkdir(parents=True, exist_ok=True)
                sealed(reservation, charge)
            if response.is_file():
                result = load(response)
            else:
                started = perf_counter()
                try:
                    content, usage = client.complete(prompt_value, kind)
                    result = {"status": "response", "content": client.redact(content), "usage": usage}
                except ProviderError as exc:
                    result = {"status": "error", "kind": str(exc), "retryable": exc.retryable,
                              "ambiguous": exc.ambiguous, "usage": None}
                result["wall_seconds"] = perf_counter() - started
                result["prompt_sha256"] = charge["prompt_sha256"]
                sealed(response, result)
            if result["prompt_sha256"] != charge["prompt_sha256"]:
                raise IntegrityError("Response belongs to a different prompt")
            if result["status"] == "response":
                usage = result["usage"] or {}
                total = usage.get("total_tokens")
                if total is None and usage.get("input_tokens") is not None and usage.get("output_tokens") is not None:
                    total = usage["input_tokens"] + usage["output_tokens"]
                if total is not None and total > reserved:
                    raise BudgetError("provider accounting exceeded the reservation")
                return result["content"]
            if result["ambiguous"]:
                raise IntegrityError(f"External request completion unknown ({result['kind']}); resubmission blocked")
            if not result["retryable"] or attempt == client.config.retries:
                raise ProviderError(result["kind"])
        raise AssertionError("No request outcome")
