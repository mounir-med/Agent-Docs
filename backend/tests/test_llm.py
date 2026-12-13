import httpx
import pytest
from app.agents import transport
from app.agents.cloud_provider import CloudProvider
from app.agents.ollama_provider import OllamaProvider


def test_local_llm_timeout_defaults_allow_slow_cpu_responses(monkeypatch):
    from app.config import _bounded_float, _bounded_int

    monkeypatch.delenv("ADA_AGENT_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("ADA_LLM_TIMEOUT_SECONDS", raising=False)
    assert _bounded_float("ADA_AGENT_TIMEOUT_SECONDS", 180.0, 0.1, 600.0) == 180
    assert _bounded_int("ADA_LLM_TIMEOUT_SECONDS", 180, 1, 300) == 180


def test_transport_retries_transient_server_failure(monkeypatch):
    attempts = []
    request = httpx.Request("POST", "https://llm.test/chat")

    def post(url, **kwargs):
        attempts.append(kwargs["timeout"])
        if len(attempts) == 1:
            return httpx.Response(503, request=request)
        return httpx.Response(200, request=request, json={"ok": True})

    monkeypatch.setattr(transport.httpx, "post", post)
    monkeypatch.setattr(transport.time, "sleep", lambda _: None)
    monkeypatch.setattr(transport, "LLM_MAX_RETRIES", 1)

    response = transport.post_with_retries("https://llm.test/chat", json={})

    assert response.json() == {"ok": True}
    assert attempts == [transport.LLM_TIMEOUT_SECONDS] * 2


def test_transport_does_not_retry_client_errors(monkeypatch):
    attempts = []

    def post(url, **kwargs):
        attempts.append(url)
        return httpx.Response(401, request=httpx.Request("POST", url))

    monkeypatch.setattr(transport.httpx, "post", post)
    monkeypatch.setattr(transport, "LLM_MAX_RETRIES", 3)

    with pytest.raises(httpx.HTTPStatusError):
        transport.post_with_retries("https://llm.test/chat")

    assert len(attempts) == 1


def test_providers_reject_empty_or_malformed_content(monkeypatch):
    monkeypatch.setattr(
        "app.agents.ollama_provider.post_with_retries",
        lambda *args, **kwargs: httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost:11434/api/generate"),
            json={"response": "  "},
        ),
    )
    with pytest.raises(ValueError, match="vide"):
        OllamaProvider("http://localhost:11434", "model").complete("prompt")

    monkeypatch.setattr(
        "app.agents.cloud_provider.post_with_retries",
        lambda *args, **kwargs: httpx.Response(
            200,
            request=httpx.Request("POST", "https://llm.test/chat"),
            json={"choices": [{"message": {"content": " "}}]},
        ),
    )
    with pytest.raises(ValueError, match="vide"):
        CloudProvider("https://llm.test/chat", "secret", "model").complete("prompt")
