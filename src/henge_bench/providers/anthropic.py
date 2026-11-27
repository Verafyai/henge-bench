"""Anthropic Messages API adapter. Reads the key from ANTHROPIC_API_KEY.

The Messages API reports token usage but not cost, so cost_usd is None and cost per correct
answer needs an operator price table (config/prices.toml).
"""

from __future__ import annotations

from henge_bench.providers.base import (
    Completion,
    ProviderError,
    Request,
    Transport,
    read_key,
    urllib_transport,
)

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self,
        *,
        api_key_env: str = "ANTHROPIC_API_KEY",
        url: str = API_URL,
        transport: Transport | None = None,
    ):
        self._api_key_env = api_key_env
        self.url = url
        self._transport = transport or urllib_transport()

    def __repr__(self) -> str:
        return f"AnthropicProvider(url={self.url!r})"

    def complete(self, req: Request) -> Completion:
        key = read_key(self._api_key_env)
        body = {
            "model": req.model,
            "max_tokens": req.max_tokens,
            "temperature": req.temperature,
            "messages": [{"role": m["role"], "content": m["content"]} for m in req.messages],
        }
        if req.system:
            body["system"] = req.system
        headers = {
            "x-api-key": key,
            "anthropic-version": API_VERSION,
            "content-type": "application/json",
        }
        data = self._transport(self.url, headers, body)
        try:
            text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
            usage = data.get("usage") or {}
            return Completion(
                text=text,
                input_tokens=int(usage.get("input_tokens", 0)),
                output_tokens=int(usage.get("output_tokens", 0)),
                cost_usd=None,
                provider=self.name,
                model=req.model,
            )
        except (KeyError, TypeError, ValueError) as e:
            raise ProviderError(f"unexpected response shape: {type(e).__name__}") from None
