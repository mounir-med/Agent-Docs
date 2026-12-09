"""Shared state: the single place where agents exchange data."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4


@dataclass
class SharedState:
    project_name: str
    root: Path | None = None
    previous_snapshot: dict | None = None
    exclude_paths: tuple[str, ...] = ()
    run_id: str = field(default_factory=lambda: str(uuid4()))
    # Fields below are produced by agents; ``None`` means "not produced yet".
    snapshot: dict | None = None
    api_report: dict | None = None
    classification: dict | None = None
    documents: dict[str, str] | None = None
    verification: dict | None = None

    def has(self, key: str) -> bool:
        value = getattr(self, key, None)
        return value is not None and value != {} and value != []

    def clear(self, key: str) -> None:
        setattr(self, key, None)
