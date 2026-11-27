"""Provider interface. Every model call in henge-bench goes through Provider.complete."""

from __future__ import annotations

import json
import os
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol


class ProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class Request:
    model: str
    system: str
    messages: tuple[dict, ...]  # {"role": "user"|"assistant", "content": str}
    max_tokens: int = 512
    temperature: float = 0.0
    seed: int | None = None
    # Harness-only metadata (item id, role, member id). Adapters never send it upstream.
    metadata: Mapping = field(default_factory=dict)


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None
    provider: str
    model: str


class Provider(Protocol):
    name: str

    def complete(self, req: Request) -> Completion: ...


# A transport takes (url, headers, body) and returns the decoded JSON response.
Transport = Callable[[str, Mapping[str, str], dict], dict]


def urllib_transport(timeout_s: float = 120.0) -> Transport:
    def send(url: str, headers: Mapping[str, str], body: dict) -> dict:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=dict(headers), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:  # never echo headers, they hold the key
            raise ProviderError(f"request to {url} failed: {type(e).__name__}") from None

    return send


def read_key(env_var: str) -> str:
    key = os.environ.get(env_var, "").strip()
    if not key:
        raise ProviderError(f"missing API key: set {env_var} in the environment")
    return key
