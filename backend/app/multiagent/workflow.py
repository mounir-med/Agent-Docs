"""Default pipeline: Analyste → API → Classificateur → Documentaliste → Vérificateur."""

from __future__ import annotations

import time
from pathlib import Path

from ..config import AGENT_BACKOFF_SECONDS, AGENT_MAX_RETRIES, AGENT_TIMEOUT_SECONDS
from .agents import (
    AnalystAgent,
    ApiAgent,
    ClassificationAgent,
    DocumentalistAgent,
    VerifierAgent,
)
from .base import Agent
from .orchestrator import ORCHESTRATOR, Orchestrator, RunReport
from .state import SharedState


def build_agents() -> list[Agent]:
    return [
        AnalystAgent(),
        ApiAgent(),
        ClassificationAgent(),
        DocumentalistAgent(),
        VerifierAgent(),
    ]


def describe_pipeline() -> dict:
    return {
        "orchestrator": {
            "name": ORCHESTRATOR,
            "title": "Agent Orchestrateur",
            "responsibility": (
                "Coordonne les agents, distribue les tâches, relance les échecs "
                "transitoires, isole les erreurs et trace chaque échange."
            ),
        },
        "agents": [agent.describe() for agent in build_agents()],
        "max_retries": AGENT_MAX_RETRIES,
        "backoff_seconds": AGENT_BACKOFF_SECONDS,
        "timeout_seconds": AGENT_TIMEOUT_SECONDS,
    }


def run_workflow(
    root: Path,
    project_name: str,
    previous_snapshot: dict | None = None,
    *,
    exclude_paths: tuple[str, ...] = (),
    agents: list[Agent] | None = None,
    max_retries: int | None = None,
    backoff_seconds: float | None = None,
    timeout_seconds: float | None = None,
    sleep=time.sleep,
) -> tuple[RunReport, SharedState]:
    state = SharedState(
        project_name=project_name,
        root=root,
        previous_snapshot=previous_snapshot,
        exclude_paths=exclude_paths,
    )
    orchestrator = Orchestrator(
        agents if agents is not None else build_agents(),
        max_retries=AGENT_MAX_RETRIES if max_retries is None else max_retries,
        backoff_seconds=(
            AGENT_BACKOFF_SECONDS if backoff_seconds is None else backoff_seconds
        ),
        sleep=sleep,
        timeout_seconds=(
            AGENT_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds
        ),
    )
    return orchestrator.run(state), state
