from ..config import (
    LLM_API_KEY,
    LLM_API_URL,
    LLM_MODEL,
    LLM_PROVIDER,
    OLLAMA_MODEL,
    OLLAMA_URL,
)
from .cloud_provider import CloudProvider
from .ollama_provider import OllamaProvider


def get_provider():
    if LLM_PROVIDER == "ollama":
        return OllamaProvider(OLLAMA_URL, OLLAMA_MODEL)
    if LLM_PROVIDER == "cloud":
        return CloudProvider(LLM_API_URL, LLM_API_KEY, LLM_MODEL)
    return None


def explain(prompt: str) -> tuple[str, str]:
    provider = get_provider()
    if provider is None:
        raise RuntimeError("Aucun fournisseur LLM configuré")
    return provider.complete(prompt), LLM_PROVIDER
