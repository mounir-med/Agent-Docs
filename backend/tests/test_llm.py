import httpx
import pytest
from app.agents import transport
from app.agents.cloud_provider import CloudProvider
from app.agents.llm_client import LLMClient
from app.agents.ollama_provider import OllamaProvider
from app.agents.orchestrator import explain, get_provider


def test_local_llm_timeout_defaults_allow_slow_cpu_responses(monkeypatch):
    from app.config import _bounded_float, _bounded_int

    monkeypatch.delenv("ADA_AGENT_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("ADA_LLM_TIMEOUT_SECONDS", raising=False)
    assert _bounded_float("ADA_AGENT_TIMEOUT_SECONDS", 180.0, 0.1, 600.0) == 180
    assert _bounded_int("ADA_LLM_TIMEOUT_SECONDS", 180, 1, 300) == 180
    assert hasattr(LLMClient, "complete")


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


@pytest.mark.parametrize(
    "exception_type",
    [httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError],
)
def test_transport_retries_network_failures_then_returns(monkeypatch, exception_type):
    attempts = []
    url = "https://llm.test/chat"

    def post(target, **kwargs):
        attempts.append(kwargs["timeout"])
        if len(attempts) == 1:
            request = httpx.Request("POST", target)
            raise exception_type("temporary failure", request=request)
        return httpx.Response(200, request=httpx.Request("POST", target))

    monkeypatch.setattr(transport.httpx, "post", post)
    monkeypatch.setattr(transport.time, "sleep", lambda _: None)
    monkeypatch.setattr(transport, "LLM_MAX_RETRIES", 1)
    result = transport.post_with_retries(url)
    assert result.status_code == 200
    assert len(attempts) == 2


def test_transport_stops_after_retry_limit_for_rate_limit(monkeypatch):
    attempts = []
    url = "https://llm.test/chat"

    def post(target, **kwargs):
        attempts.append(target)
        return httpx.Response(429, request=httpx.Request("POST", target))

    monkeypatch.setattr(transport.httpx, "post", post)
    monkeypatch.setattr(transport.time, "sleep", lambda _: None)
    monkeypatch.setattr(transport, "LLM_MAX_RETRIES", 2)
    with pytest.raises(httpx.HTTPStatusError):
        transport.post_with_retries(url)
    assert attempts == [url, url, url]


def test_transport_reraises_final_network_error_without_sleeping(monkeypatch):
    url = "https://llm.test/chat"
    attempts = []

    def fail(target, **kwargs):
        attempts.append(target)
        raise httpx.TimeoutException("offline", request=httpx.Request("POST", target))

    monkeypatch.setattr(transport.httpx, "post", fail)
    monkeypatch.setattr(transport.time, "sleep", lambda _: pytest.fail("final failure must not sleep"))
    monkeypatch.setattr(transport, "LLM_MAX_RETRIES", 0)
    with pytest.raises(httpx.TimeoutException):
        transport.post_with_retries(url)
    assert attempts == [url]


@pytest.mark.parametrize(
    "name,value,minimum,maximum,error",
    [
        ("ADA_TEST_FLOAT", "bad", 0.0, 1.0, "doit être un nombre"),
        ("ADA_TEST_FLOAT", "2", 0.0, 1.0, "compris entre"),
        ("ADA_TEST_INT", "bad", 0, 2, "doit être un entier"),
        ("ADA_TEST_INT", "3", 0, 2, "compris entre"),
    ],
)
def test_bounded_configuration_rejects_invalid_values(
    monkeypatch, name, value, minimum, maximum, error
):
    from app.config import _bounded_float, _bounded_int

    monkeypatch.setenv(name, value)
    bounded = _bounded_float if "FLOAT" in name else _bounded_int
    with pytest.raises(ValueError, match=error):
        bounded(name, 1, minimum, maximum)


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


def test_cloud_provider_validates_configuration_and_response_shape(monkeypatch):
    with pytest.raises(RuntimeError, match="requis"):
        CloudProvider("", "", "").complete("prompt")

    response = httpx.Response(
        200,
        request=httpx.Request("POST", "https://llm.test/chat"),
        json={"choices": [{"message": {"content": "  grounded result  "}}]},
    )
    monkeypatch.setattr(
        "app.agents.cloud_provider.post_with_retries", lambda *a, **k: response
    )
    assert CloudProvider("https://llm.test/chat", "key", "model").complete(
        "prompt"
    ) == "grounded result"

    for payload in ({}, {"choices": []}, {"choices": [{"message": None}]}):
        bad_response = httpx.Response(
            200,
            request=httpx.Request("POST", "https://llm.test/chat"),
            json=payload,
        )
        monkeypatch.setattr(
            "app.agents.cloud_provider.post_with_retries",
            lambda *a, _response=bad_response, **k: _response,
        )
        with pytest.raises(ValueError, match="mal formée"):
            CloudProvider("https://llm.test/chat", "key", "model").complete(
                "prompt"
            )


def test_ollama_provider_rejects_non_string_and_non_object(monkeypatch):
    provider = OllamaProvider("http://localhost:11434/", "model")
    for payload in ([], {"response": 42}, {"response": ""}):
        response = httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost:11434/api/generate"),
            json=payload,
        )
        monkeypatch.setattr(
            "app.agents.ollama_provider.post_with_retries",
            lambda *a, _response=response, **k: _response,
        )
        with pytest.raises((TypeError, ValueError)):
            provider.complete("prompt")


def test_orchestrator_selects_provider_and_surfaces_unconfigured(monkeypatch):
    from app.agents import orchestrator

    monkeypatch.setattr(orchestrator, "LLM_PROVIDER", "none")
    assert get_provider() is None
    with pytest.raises(RuntimeError, match="Aucun fournisseur"):
        explain("prompt")

    monkeypatch.setattr(orchestrator, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(orchestrator, "OLLAMA_URL", "http://ollama")
    monkeypatch.setattr(orchestrator, "OLLAMA_MODEL", "test-model")
    assert isinstance(get_provider(), OllamaProvider)

    monkeypatch.setattr(orchestrator, "LLM_PROVIDER", "cloud")
    monkeypatch.setattr(orchestrator, "LLM_API_URL", "https://llm.test/chat")
    monkeypatch.setattr(orchestrator, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(orchestrator, "LLM_MODEL", "test-model")
    assert isinstance(get_provider(), CloudProvider)

    class StubProvider:
        def complete(self, prompt):
            return f"answer:{prompt}"

    monkeypatch.setattr(orchestrator, "get_provider", StubProvider)
    assert explain("hello") == ("answer:hello", "cloud")
