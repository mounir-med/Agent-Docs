"""Orchestrator: dispatches agents, retries transient failures, isolates errors.

``Orchestrator.run`` never raises because of an agent: every failure becomes a
structured ``AgentResult`` and a trace event, so one broken agent cannot take
the application down.
"""

from __future__ import annotations

import copy
import threading
import time
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..config import AGENT_TIMEOUT_SECONDS
from .base import Agent, AgentError, AgentResult, Outcome
from .state import SharedState
from .trace import Tracer

ORCHESTRATOR = "orchestrator"
MAX_BACKOFF_SECONDS = 5.0

RunStatus = Literal["completed", "degraded", "failed"]


class RunReport(BaseModel):
    run_id: str
    status: RunStatus
    started_at: str
    finished_at: str
    duration_ms: int
    agents: list[AgentResult]
    warnings: list[str] = Field(default_factory=list)
    trace: list[dict] = Field(default_factory=list)
    verification: dict | None = None
    summary: dict = Field(default_factory=dict)


STATUS_WORDS = {"completed": "terminé", "degraded": "dégradé", "failed": "échec"}


def format_summary(summary: dict, limit: int = 4) -> str:
    """Human-readable ``cle=valeur`` list; nested structures are left out."""
    parts = []
    for key, value in summary.items():
        if isinstance(value, bool):
            parts.append(f"{key}={'oui' if value else 'non'}")
        elif isinstance(value, int | float | str):
            parts.append(f"{key}={value}")
    return ", ".join(parts[:limit])


def _short_error(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"[:300]


class Orchestrator:
    def __init__(
        self,
        agents: list[Agent],
        *,
        max_retries: int = 2,
        backoff_seconds: float = 0.25,
        sleep=time.sleep,
        tracer: Tracer | None = None,
        timeout_seconds: float = AGENT_TIMEOUT_SECONDS,
    ) -> None:
        names = [agent.name for agent in agents]
        if len(set(names)) != len(names):
            raise ValueError("Les noms d'agents doivent être uniques")
        self.agents = agents
        self.max_retries = max(0, max_retries)
        self.backoff_seconds = max(0.0, backoff_seconds)
        self.sleep = sleep
        self.timeout_seconds = max(0.1, timeout_seconds)
        self.tracer = tracer or Tracer()

    # -- public ---------------------------------------------------------
    def run(self, state: SharedState) -> RunReport:
        started_at = datetime.now(UTC)
        clock = time.perf_counter()
        self.tracer.record(
            ORCHESTRATOR,
            "workflow_started",
            detail=f"{len(self.agents)} agent(s) planifié(s)",
        )
        results: list[AgentResult] = []
        produced: set[str] = set()
        critical_failure = False
        any_issue = False

        for index, agent in enumerate(self.agents):
            if critical_failure:
                results.append(
                    self._skip(
                        agent, "Arrêt du workflow après l'échec d'un agent critique"
                    )
                )
                continue
            missing = [key for key in agent.consumes if key not in produced]
            if missing:
                results.append(
                    self._skip(agent, "Entrée manquante : " + ", ".join(missing))
                )
                if agent.critical:
                    critical_failure = True
                any_issue = True
                continue

            self.tracer.record(
                ORCHESTRATOR,
                "dispatch",
                to_agent=agent.name,
                detail=f"Tâche confiée : {agent.responsibility}",
            )
            result = self._execute(agent, state)
            results.append(result)
            if result.status == "ok":
                produced.update(agent.produces)
                self._trace_handoffs(agent, self.agents[index + 1 :])
            else:
                any_issue = True
                if agent.critical:
                    critical_failure = True

        status: RunStatus = (
            "failed" if critical_failure else "degraded" if any_issue else "completed"
        )
        finished_at = datetime.now(UTC)
        duration_ms = int((time.perf_counter() - clock) * 1000)
        self.tracer.record(
            ORCHESTRATOR,
            "workflow_finished",
            detail=f"Statut : {STATUS_WORDS[status]}",
            duration_ms=duration_ms,
        )
        warnings = [w for result in results for w in result.warnings]
        return RunReport(
            run_id=state.run_id,
            status=status,
            started_at=started_at.isoformat(timespec="milliseconds"),
            finished_at=finished_at.isoformat(timespec="milliseconds"),
            duration_ms=duration_ms,
            agents=results,
            warnings=warnings,
            trace=list(self.tracer.events),
            verification=state.verification,
            summary={
                "agents_ok": sum(r.status == "ok" for r in results),
                "agents_failed": sum(r.status == "failed" for r in results),
                "agents_skipped": sum(r.status == "skipped" for r in results),
                "documents": len(state.documents or {}),
                "endpoints": len((state.snapshot or {}).get("endpoints", [])),
                "files": len((state.snapshot or {}).get("files", [])),
            },
        )

    # -- internals ------------------------------------------------------
    def _skip(self, agent: Agent, reason: str) -> AgentResult:
        self.tracer.record(agent.name, "agent_skipped", detail=reason)
        return AgentResult(
            agent=agent.name, title=agent.title, status="skipped", error=reason
        )

    def _trace_handoffs(self, producer: Agent, downstream: list[Agent]) -> None:
        for consumer in downstream:
            wanted = set(consumer.consumes) | set(consumer.optional_inputs)
            shared = [key for key in producer.produces if key in wanted]
            if shared:
                self.tracer.record(
                    producer.name,
                    "handoff",
                    to_agent=consumer.name,
                    detail="Données transmises : " + ", ".join(shared),
                )

    def _check_outcome(self, agent: Agent, state: SharedState, outcome) -> None:
        if not isinstance(outcome, Outcome):
            raise AgentError("L'agent n'a pas retourné de résultat structuré (Outcome)")
        absent = [key for key in agent.produces if not state.has(key)]
        if absent:
            raise AgentError(
                "L'agent n'a pas produit les données annoncées : " + ", ".join(absent)
            )

    def _execute(self, agent: Agent, state: SharedState) -> AgentResult:
        attempts_allowed = self.max_retries + 1
        for attempt in range(1, attempts_allowed + 1):
            clock = time.perf_counter()
            self.tracer.record(agent.name, "agent_started", attempt=attempt)
            try:
                isolated_state = copy.deepcopy(state)
                completed = threading.Event()
                result_box: list[tuple[bool, Outcome | Exception]] = []

                def invoke(
                    run_agent=agent,
                    worker_state=isolated_state,
                    box=result_box,
                    done=completed,
                ) -> None:
                    try:
                        box.append((True, run_agent.run(worker_state)))
                    except Exception as error:  # noqa: BLE001 - relay worker errors to orchestrator
                        box.append((False, error))
                    finally:
                        done.set()

                worker = threading.Thread(target=invoke, daemon=True)
                worker.start()
                if not completed.wait(self.timeout_seconds):
                    duration_ms = int((time.perf_counter() - clock) * 1000)
                    message = f"Délai maximal de {self.timeout_seconds:g}s dépassé"
                    self.tracer.record(
                        agent.name,
                        "agent_timed_out",
                        attempt=attempt,
                        duration_ms=duration_ms,
                        detail=message,
                    )
                    return self._fail(
                        agent,
                        state,
                        TimeoutError(message),
                        attempt,
                        duration_ms,
                        record_event=False,
                    )
                ok, outcome = result_box[0]
                if not ok:
                    assert isinstance(outcome, Exception)
                    raise outcome
                for key in agent.produces:
                    setattr(state, key, getattr(isolated_state, key))
                self._check_outcome(agent, state, outcome)
            except agent.retry_on as exc:
                duration_ms = int((time.perf_counter() - clock) * 1000)
                if attempt < attempts_allowed:
                    delay = min(
                        self.backoff_seconds * (2 ** (attempt - 1)), MAX_BACKOFF_SECONDS
                    )
                    self.tracer.record(
                        agent.name,
                        "retry_scheduled",
                        attempt=attempt,
                        duration_ms=duration_ms,
                        detail=f"{_short_error(exc)} — nouvelle tentative dans {delay:.2f}s",
                    )
                    self.sleep(delay)
                    continue
                return self._fail(agent, state, exc, attempt, duration_ms)
            except Exception as exc:  # noqa: BLE001 - isolation: no agent may crash the app
                duration_ms = int((time.perf_counter() - clock) * 1000)
                return self._fail(agent, state, exc, attempt, duration_ms)
            assert isinstance(outcome, Outcome)
            duration_ms = int((time.perf_counter() - clock) * 1000)
            self.tracer.record(
                agent.name,
                "agent_succeeded",
                attempt=attempt,
                duration_ms=duration_ms,
                detail=format_summary(outcome.summary),
            )
            return AgentResult(
                agent=agent.name,
                title=agent.title,
                status="ok",
                attempts=attempt,
                duration_ms=duration_ms,
                summary=outcome.summary,
                warnings=list(outcome.warnings),
            )
        raise AssertionError("unreachable")  # pragma: no cover

    def _fail(
        self,
        agent: Agent,
        state: SharedState,
        exc: BaseException,
        attempt: int,
        ms: int,
        *,
        record_event: bool = True,
    ) -> AgentResult:
        for key in agent.produces:  # never leave partial output behind
            state.clear(key)
        message = _short_error(exc)
        if record_event:
            self.tracer.record(
                agent.name,
                "agent_failed",
                attempt=attempt,
                duration_ms=ms,
                detail=message,
            )
        return AgentResult(
            agent=agent.name,
            title=agent.title,
            status="failed",
            attempts=attempt,
            duration_ms=ms,
            error=message,
            error_type=type(exc).__name__,
        )
