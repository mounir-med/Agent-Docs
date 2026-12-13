import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError as exc:
        raise ValueError(f"{name} doit être un entier") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} doit être compris entre {minimum} et {maximum}")
    return value


STORAGE = Path(os.getenv("ADA_STORAGE", ROOT / "storage")).resolve()
PROJECTS = STORAGE / "projects"
DOCS = STORAGE / "generated_docs"
DATABASE_URL = os.getenv(
    "ADA_DATABASE_URL", f"sqlite:///{(STORAGE / 'agent.db').as_posix()}"
)
MAX_UPLOAD_BYTES = _bounded_int(
    "ADA_MAX_UPLOAD_BYTES", 52_428_800, 1_024, 1_073_741_824
)
MAX_FILES = _bounded_int("ADA_MAX_FILES", 5_000, 1, 100_000)
MAX_CONCURRENT_ANALYSES = _bounded_int("ADA_MAX_CONCURRENT_ANALYSES", 2, 1, 32)
MAX_QUEUED_ANALYSES = _bounded_int("ADA_MAX_QUEUED_ANALYSES", 8, 1, 10_000)
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ADA_CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
LLM_PROVIDER = os.getenv("ADA_LLM_PROVIDER", "none").strip().lower()
if LLM_PROVIDER not in {"none", "ollama", "cloud"}:
    raise ValueError("ADA_LLM_PROVIDER doit valoir none, ollama ou cloud")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
LLM_API_URL = os.getenv("LLM_API_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")


LLM_TIMEOUT_SECONDS = _bounded_int("ADA_LLM_TIMEOUT_SECONDS", 180, 1, 300)
LLM_MAX_RETRIES = _bounded_int("ADA_LLM_MAX_RETRIES", 2, 0, 3)
LLM_MAX_CONTEXT_CHARS = _bounded_int(
    "ADA_LLM_MAX_CONTEXT_CHARS", 20_000, 1_000, 100_000
)

AGENT_MAX_RETRIES = _bounded_int("ADA_AGENT_MAX_RETRIES", 2, 0, 5)


def _bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except ValueError as exc:
        raise ValueError(f"{name} doit être un nombre") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} doit être compris entre {minimum} et {maximum}")
    return value


AGENT_BACKOFF_SECONDS = _bounded_float("ADA_AGENT_BACKOFF_SECONDS", 0.25, 0.0, 10.0)

AGENT_TIMEOUT_SECONDS = _bounded_float("ADA_AGENT_TIMEOUT_SECONDS", 180.0, 0.1, 600.0)

CLASSIFIER_MIN_CONFIDENCE = _bounded_float(
    "ADA_CLASSIFIER_MIN_CONFIDENCE", 0.65, 0.0, 1.0
)
