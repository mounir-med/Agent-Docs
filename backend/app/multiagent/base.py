"""Common contract for every agent of the documentation workflow."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar, Literal

from pydantic import BaseModel, Field


class AgentError(Exception):
    """Definitive failure: the agent cannot succeed by simply trying again."""


class RetryableAgentError(AgentError):
    """Transient failure (I/O, temporary resource): the orchestrator may retry."""


@dataclass
class Outcome:
    """What an agent hands back to the orchestrator after a successful run."""

    summary: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class AgentResult(BaseModel):
    """Structured, serialisable record of one agent's execution."""

    agent: str
    title: str
    status: Literal["ok", "failed", "skipped"]
    attempts: int = 0
    duration_ms: int = 0
    summary: dict = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    error_type: str | None = None


class Agent(ABC):
    """An agent owns one responsibility and communicates only through the state.

    ``consumes`` lists the shared-state fields required before the agent can
    start, ``optional_inputs`` those it uses when present, and ``produces`` the
    fields it must fill. The orchestrator enforces all three.
    """

    name: ClassVar[str]
    title: ClassVar[str]
    responsibility: ClassVar[str]
    consumes: ClassVar[tuple[str, ...]] = ()
    optional_inputs: ClassVar[tuple[str, ...]] = ()
    produces: ClassVar[tuple[str, ...]] = ()
    # A critical agent's failure stops the workflow; others only degrade it.
    critical: ClassVar[bool] = True
    # Exceptions worth retrying; anything else fails immediately.
    retry_on: ClassVar[tuple[type[BaseException], ...]] = (
        RetryableAgentError,
        OSError,
        TimeoutError,
    )

    @abstractmethod
    def run(self, state) -> Outcome:
        """Read inputs from ``state``, write outputs to it, report an Outcome."""

    @classmethod
    def describe(cls) -> dict:
        return {
            "name": cls.name,
            "title": cls.title,
            "responsibility": cls.responsibility,
            "consumes": list(cls.consumes),
            "optional_inputs": list(cls.optional_inputs),
            "produces": list(cls.produces),
            "critical": cls.critical,
        }
