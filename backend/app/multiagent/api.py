"""HTTP routes: run the multi-agent workflow and browse its recorded runs."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AgentRun, Analysis, Project
from .workflow import describe_pipeline, run_workflow

logger = logging.getLogger(__name__)
router = APIRouter(tags=["multi-agents"])
MAX_RUNS_PER_PROJECT = 20


def _iso(value):
    return value.isoformat() if value else None


def _list_item(run: AgentRun) -> dict:
    return {
        "id": run.id,
        "project_id": run.project_id,
        "status": run.status,
        "duration_ms": run.duration_ms,
        "created_at": _iso(run.created_at),
        "summary": run.summary,
        "verification": (
            {
                "passed": run.verification["passed"],
                "score": run.verification["score"],
            }
            if run.verification
            else None
        ),
    }


def _detail(run: AgentRun) -> dict:
    return {
        **_list_item(run),
        "agents": run.agents,
        "trace": run.trace,
        "verification": run.verification,
        "documents": [
            {"path": path, "content": content}
            for path, content in sorted(run.documents.items())
        ],
    }


@router.get("/api/agents/pipeline")
def pipeline():
    return describe_pipeline()


@router.post("/api/projects/{project_id}/agents/run")
def run_agents(project_id: str, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Projet introuvable")
    previous = (
        db.query(Analysis)
        .filter_by(project_id=project_id, status="completed")
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .first()
    )
    try:
        report, state = run_workflow(
            Path(project.root_path),
            project.name,
            previous.snapshot if previous else None,
        )
    except Exception as exc:
        logger.exception("Multi-agent workflow crashed")
        raise HTTPException(
            500, f"Le workflow multi-agents a échoué ({type(exc).__name__})"
        ) from exc
    record = AgentRun(
        id=report.run_id,
        project_id=project_id,
        status=report.status,
        duration_ms=report.duration_ms,
        summary=report.summary,
        agents=[agent.model_dump() for agent in report.agents],
        trace=report.trace,
        verification=report.verification,
        documents=state.documents or {},
    )
    db.add(record)
    db.commit()
    stale = (
        db.query(AgentRun)
        .filter_by(project_id=project_id)
        .order_by(AgentRun.created_at.desc(), AgentRun.id.desc())
        .offset(MAX_RUNS_PER_PROJECT)
        .all()
    )
    for old in stale:
        db.delete(old)
    if stale:
        db.commit()
    return _detail(record)


@router.get("/api/projects/{project_id}/agents/runs")
def list_runs(project_id: str, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    runs = (
        db.query(AgentRun)
        .filter_by(project_id=project_id)
        .order_by(AgentRun.created_at.desc(), AgentRun.id.desc())
        .all()
    )
    return [_list_item(run) for run in runs]


@router.get("/api/projects/{project_id}/agents/runs/{run_id}")
def get_run(project_id: str, run_id: str, db: Session = Depends(get_db)):
    run = db.get(AgentRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(404, "Exécution introuvable")
    return _detail(run)
