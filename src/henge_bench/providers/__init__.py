from henge_bench.providers.anthropic import AnthropicProvider
from henge_bench.providers.base import Completion, Provider, ProviderError, Request
from henge_bench.providers.fake import FakeProvider, oracle_responder
from henge_bench.providers.openai_compat import OpenAICompatProvider


def make_provider(name: str, **kwargs) -> Provider:
    if name == "anthropic":
        return AnthropicProvider(**kwargs)
    if name in {"openai", "openai_compat", "openrouter"}:
        return OpenAICompatProvider(provider_name=name, **kwargs)
    if name == "fake":
        return FakeProvider(**kwargs)
    raise ValueError(f"unknown provider: {name}")


__all__ = [
    "AnthropicProvider",
    "Completion",
    "FakeProvider",
    "OpenAICompatProvider",
    "Provider",
    "ProviderError",
    "Request",
    "make_provider",
    "oracle_responder",
]
