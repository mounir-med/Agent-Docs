"""Bounded HTTP retries shared by remote language-model providers."""

import time

import httpx

from ..config import LLM_MAX_RETRIES, LLM_TIMEOUT_SECONDS


def post_with_retries(url: str, **kwargs) -> httpx.Response:
    kwargs["timeout"] = LLM_TIMEOUT_SECONDS
    for attempt in range(LLM_MAX_RETRIES + 1):
        try:
            response = httpx.post(url, **kwargs)
            if response.status_code not in {429} and response.status_code < 500:
                response.raise_for_status()
                return response
            if attempt >= LLM_MAX_RETRIES:
                response.raise_for_status()
            response.close()
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
            if attempt >= LLM_MAX_RETRIES:
                raise
        time.sleep(min(0.25 * (2**attempt), 2.0))
    raise RuntimeError("Nombre maximal de tentatives LLM atteint")  # pragma: no cover - le nombre de tentatives est borné à 0..3 et chaque tour retourne ou lève
