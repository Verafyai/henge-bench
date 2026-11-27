"""OpenAI-compatible chat completions adapter (OpenAI, OpenRouter, local servers).

Reads the key from an env var (default OPENAI_API_KEY) and the base URL from OPENAI_BASE_URL.
Metered cost is taken from usage.cost when the endpoint reports it (OpenRouter does); otherwise
cost_usd is None and the scorer needs an operator price table.
"""

from __future__ import annotations

import os

from henge_bench.providers.base import (
    Completion,
    ProviderError,
    Request,
    Transport,
    read_key,
    urllib_transport,
)


class OpenAICompatProvider:
    def __init__(
        self,
        *,
        provider_name: str = "openai_compat",
        api_key_env: str = "OPENAI_API_KEY",
        base_url: str | None = None,
        base_url_env: str = "OPENAI_BASE_URL",
        transport: Transport | None = None,
    ):
        self.name = provider_name
        self._api_key_env = api_key_env
        self.base_url = (base_url or os.environ.get(base_url_env) or "").rstrip("/")
        self._transport = transport or urllib_transport()

    def __repr__(self) -> str:
        return f"OpenAICompatProvider(name={self.name!r}, base_url={self.base_url!r})"

    def complete(self, req: Request) -> Completion:
        if not self.base_url:
            raise ProviderError("missing base URL: set OPENAI_BASE_URL or pass base_url")
        key = read_key(self._api_key_env)
        messages = [{"role": "system", "content": req.system}] if req.system else []
        messages += [{"role": m["role"], "content": m["content"]} for m in req.messages]
        body = {
            "model": req.model,
            "messages": messages,
            "max_tokens": req.max_tokens,
            "temperature": req.temperature,
        }
        if req.seed is not None:
            body["seed"] = req.seed
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        data = self._transport(f"{self.base_url}/chat/completions", headers, body)
        try:
            text = data["choices"][0]["message"]["content"] or ""
            usage = data.get("usage") or {}
            return Completion(
                text=text,
                input_tokens=int(usage.get("prompt_tokens", 0)),
                output_tokens=int(usage.get("completion_tokens", 0)),
                cost_usd=None if usage.get("cost") is None else float(usage["cost"]),
                provider=self.name,
                model=req.model,
            )
        except (KeyError, IndexError, TypeError, ValueError) as e:
            raise ProviderError(f"unexpected response shape: {type(e).__name__}") from None
