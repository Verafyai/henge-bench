import pytest

from henge_bench.providers import (
    AnthropicProvider,
    FakeProvider,
    OpenAICompatProvider,
    ProviderError,
    Request,
    make_provider,
    oracle_responder,
)

REQ = Request(
    model="m-1",
    system="sys",
    messages=({"role": "user", "content": "hi"},),
    max_tokens=32,
    temperature=0.0,
    seed=7,
    metadata={"item_id": "x", "role": "answer"},
)
SECRET = "sk-test-not-a-real-key-123"


class Capture:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def __call__(self, url, headers, body):
        self.calls.append((url, dict(headers), body))
        return self.response


def test_openai_compat_request_and_usage(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    cap = Capture(
        {
            "choices": [{"message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 3, "cost": 0.002},
        }
    )
    p = OpenAICompatProvider(base_url="https://llm.example.invalid/v1", transport=cap)
    c = p.complete(REQ)
    url, headers, body = cap.calls[0]
    assert url == "https://llm.example.invalid/v1/chat/completions"
    assert headers["Authorization"] == f"Bearer {SECRET}"
    assert body["messages"][0] == {"role": "system", "content": "sys"}
    assert body["seed"] == 7 and "metadata" not in body
    assert (c.text, c.input_tokens, c.output_tokens, c.cost_usd) == ("ok", 11, 3, 0.002)
    assert SECRET not in repr(p)


def test_anthropic_request_and_usage(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    cap = Capture(
        {
            "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}],
            "usage": {"input_tokens": 9, "output_tokens": 2},
        }
    )
    p = AnthropicProvider(transport=cap)
    c = p.complete(REQ)
    url, headers, body = cap.calls[0]
    assert url.endswith("/v1/messages")
    assert headers["x-api-key"] == SECRET and headers["anthropic-version"]
    assert body["system"] == "sys" and body["messages"] == [{"role": "user", "content": "hi"}]
    assert "metadata" not in body
    assert (c.text, c.input_tokens, c.output_tokens, c.cost_usd) == ("ab", 9, 2, None)
    assert SECRET not in repr(p)


def test_missing_key_message_names_env_var_only(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="ANTHROPIC_API_KEY"):
        AnthropicProvider(transport=Capture({})).complete(REQ)


def test_bad_response_shape(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    p = OpenAICompatProvider(base_url="https://x.invalid", transport=Capture({"nope": 1}))
    with pytest.raises(ProviderError) as e:
        p.complete(REQ)
    assert SECRET not in str(e.value)


def test_fake_is_deterministic_and_records_calls():
    r = oracle_responder({"x": ("forecast", True)}, skill=0.5)
    a, b = FakeProvider(r), FakeProvider(r)
    assert a.complete(REQ).text == b.complete(REQ).text
    assert len(a.calls) == 1
    assert make_provider("fake").name == "fake"
    with pytest.raises(ValueError):
        make_provider("nope")


def test_no_real_network_in_tests(monkeypatch):
    import urllib.request

    def boom(*a, **k):
        raise AssertionError("network call attempted")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    p = OpenAICompatProvider(base_url="https://x.invalid")
    with pytest.raises(ProviderError):
        p.complete(REQ)
