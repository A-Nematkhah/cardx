"""Small Chat Completions adapter and deterministic offline fixture."""
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


ENDPOINTS = {
    "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY"),
    "xai": ("https://api.x.ai/v1/chat/completions", "XAI_API_KEY"),
}
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MOCK_REWARDS = (
    "def compute_dense_reward(self, action, obs):\n"
    "    return np.linalg.norm(self.pre_obs[0:2] - self.pre_obs[4:6]) - np.linalg.norm(obs[0:2] - obs[4:6])\n",
    "def compute_dense_reward(self, action, obs):\n"
    "    progress = np.linalg.norm(self.pre_obs[0:2] - self.pre_obs[4:6]) - np.linalg.norm(obs[0:2] - obs[4:6])\n"
    "    return progress - 0.25 * max(0, 0.25 - obs[7])\n",
)
SECRET_PATTERN = re.compile(r"(?i)(?:\b(?:sk-(?:proj-)?|xai-|gh[pousr]_)[a-z0-9_-]{16,}|\bbearer\s+[a-z0-9_.-]{12,})")


@dataclass(frozen=True)
class Provider:
    provider: str
    model: str
    temperature: float
    output_tokens: int
    timeout_seconds: float
    retries: int

    def __post_init__(self):
        if self.provider not in (*ENDPOINTS, "mock") or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,100}", self.model):
            raise ValueError("Unsupported provider or model syntax")
        if SECRET_PATTERN.search(self.model):
            raise ValueError("Credential-like model setting")
        if (type(self.output_tokens) is not int or not 1 <= self.output_tokens <= 8192
                or type(self.retries) is not int or not 0 <= self.retries <= 3
                or not isinstance(self.temperature, (int, float)) or not 0 <= self.temperature <= 2
                or not isinstance(self.timeout_seconds, (int, float))
                or not math.isfinite(self.timeout_seconds) or not 0 < self.timeout_seconds <= 300):
            raise ValueError("Invalid provider limits")


class ProviderError(RuntimeError):
    def __init__(self, kind, *, retryable=False, ambiguous=False):
        super().__init__(kind)
        self.retryable = retryable
        self.ambiguous = ambiguous


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


def api_key_for(provider, *, root=None):
    """Resolve the environment override or the first key in the local provider file."""
    variable = ENDPOINTS[provider][1]
    key = os.environ.get(variable)
    if key:
        return key

    path = (PROJECT_ROOT if root is None else root) / f"{provider}_keys.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError):
        raise ValueError(f"Unable to read valid credentials from {path.name}") from None
    keys = data.get("keys") if isinstance(data, dict) else None
    if not isinstance(keys, list) or not all(isinstance(item, str) for item in keys):
        raise ValueError(f'{path.name} must contain a "keys" array of strings')
    for item in keys:
        key = item.strip()
        if key:
            if not key.isascii() or not all(33 <= ord(char) <= 126 for char in key):
                raise ValueError(f"{path.name} contains an invalid API key")
            return key
    return None


class Client:
    def __init__(self, config, authorized=False):
        self.config = config
        self.key = None
        if config.provider != "mock":
            if not authorized:
                raise ValueError("Real provider execution requires --authorize-paid-api")
            self.key = api_key_for(config.provider)
            if not self.key:
                variable = ENDPOINTS[config.provider][1]
                raise ValueError(f"Set {variable} or add a key to {config.provider}_keys.json")

    def redact(self, text):
        if self.key:
            text = text.replace(self.key, "[REDACTED]")
        return SECRET_PATTERN.sub("[REDACTED]", text)

    def complete(self, prompt, kind):
        cfg = self.config
        if cfg.provider == "mock":
            if kind == "refine":
                try:
                    feedback = json.loads(prompt.rsplit("\n\n", 1)[1])
                    metrics = [feedback["metrics"][field] for field in ("success_rate", "collision_rate", "timeout_rate")]
                    expected = (feedback["reward"] == MOCK_REWARDS[0] or feedback["reward"] == MOCK_REWARDS[1])
                    if (not expected or not all(math.isfinite(v) and 0 <= v <= 1 for v in metrics)
                            or not math.isclose(sum(metrics), 1)
                            or feedback["episodes"] < 1 or feedback["gradient_updates"] < 1
                            or feedback["training_steps"] <= 100 or "failure_case" not in feedback):
                        raise ValueError
                except (ValueError, IndexError, KeyError, TypeError):
                    raise ProviderError("mock_missing_feedback") from None
            body = MOCK_REWARDS[kind == "refine"]
            if cfg.model == "mock-invalid" and kind != "repair":
                body = None
            if cfg.model == "mock-always-invalid":
                body = None
            return (f"```python\n{body}```" if body else "invalid response"), None

        request = Request(ENDPOINTS[cfg.provider][0], headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
        }, data=json.dumps({
            "model": cfg.model, "temperature": cfg.temperature, "max_completion_tokens": cfg.output_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }).encode(), method="POST")
        try:
            with build_opener(NoRedirect()).open(request, timeout=cfg.timeout_seconds) as response:
                body = json.loads(response.read(1_048_577))
        except HTTPError as exc:
            raise ProviderError(f"http_{exc.code}", retryable=exc.code == 429,
                                ambiguous=exc.code >= 500) from None
        except (TimeoutError, URLError, OSError) as exc:
            raise ProviderError(type(exc).__name__, ambiguous=True) from None
        except (ValueError, RecursionError):
            raise ProviderError("malformed_provider_json", ambiguous=True) from None
        try:
            content = body["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise TypeError
        except (KeyError, IndexError, TypeError):
            raise ProviderError("malformed_provider_response", ambiguous=True) from None
        usage = body.get("usage") or {}
        return self.redact(content), {
            target: usage.get(source) if isinstance(usage, dict) and type(usage.get(source)) is int
            and usage[source] >= 0 else None
            for source, target in (
                ("prompt_tokens", "input_tokens"), ("completion_tokens", "output_tokens"),
                ("total_tokens", "total_tokens"),
            )
        }
