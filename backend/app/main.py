import asyncio
import hashlib
import io
import json
import logging
import re
import shutil
import stat
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from threading import BoundedSemaphore, Lock
from typing import Any, cast
from uuid import uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from .config import (
    CORS_ORIGINS,
    DOCS,
    LLM_PROVIDER,
    MAX_CONCURRENT_ANALYSES,
    MAX_FILES,
    MAX_QUEUED_ANALYSES,
    MAX_UPLOAD_BYTES,
    PROJECTS,
)
from .database import Base, SessionLocal, engine, get_db
from .models import (
    Analysis,
    APIEndpointRecord,
    ChangeRecord,
    CodeSymbolRecord,
    Document,
    Generation,
    GenerationDocument,
    Issue,
    Project,
    SourceFileRecord,
)
from .multiagent.api import router as agents_router
from .scanner import scan
from .schemas import ApplyDocumentsRequest, UpdateChangeRequest

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
PROJECTS.mkdir(parents=True, exist_ok=True)
DOCS.mkdir(parents=True, exist_ok=True)
ANALYSIS_SLOTS = BoundedSemaphore(MAX_CONCURRENT_ANALYSES)
ANALYSIS_LOCK = Lock()


def recover_interrupted_analyses(db):
    """Return interrupted work to the durable queue for a fresh scan."""
    interrupted = (
        db.query(Analysis).filter(Analysis.status.in_(["queued", "running"])).all()
    )
    for item in interrupted:
        item.status = "queued"
        item.progress = 0
        item.error = None
    if interrupted:
        db.commit()
    return len(interrupted)


def process_next_queued_analysis():
    """Atomically claim and run one persisted analysis job."""
    with ANALYSIS_LOCK, SessionLocal() as db:
        candidate = (
            db.query(Analysis)
            .filter_by(status="queued")
            .order_by(Analysis.created_at, Analysis.id)
            .first()
        )
        if candidate is None:
            return False
        aid, pid = candidate.id, candidate.project_id
        claimed = db.execute(
            update(Analysis)
            .where(Analysis.id == aid, Analysis.status == "queued")
            .values(status="running", progress=1, error=None)
        )
        db.commit()
        if cast(CursorResult, claimed).rowcount != 1:
            return False
    run_analysis(aid, pid)
    return True


async def analysis_worker(stop_event: asyncio.Event):
    """Drain SQLite-backed work without blocking FastAPI's event loop."""
    while not stop_event.is_set():
        try:
            processed = await asyncio.to_thread(process_next_queued_analysis)
        except Exception:
            logger.exception("Analysis queue worker encountered a database error")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=1)
            except TimeoutError:
                pass
            continue
        if not processed:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.5)
            except TimeoutError:
                pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        recovered = recover_interrupted_analyses(db)
    if recovered:
        logger.info("Requeued %s interrupted analysis job(s)", recovered)
    stop_event = asyncio.Event()
    workers = [
        asyncio.create_task(
            analysis_worker(stop_event), name=f"ada-analysis-worker-{index + 1}"
        )
        for index in range(max(1, MAX_CONCURRENT_ANALYSES))
    ]
    app.state.analysis_workers = workers
    try:
        yield
    finally:
        stop_event.set()
        await asyncio.gather(*workers)


app = FastAPI(title="AI Documentation Agent", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents_router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "provider": LLM_PROVIDER,
        "mode": "deterministic" if LLM_PROVIDER == "none" else LLM_PROVIDER,
    }


@app.post("/api/projects/upload")
async def upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        if not file.filename or not file.filename.lower().endswith(".zip"):
            raise HTTPException(400, "Une archive ZIP est requise")
        raw = await file.read(MAX_UPLOAD_BYTES + 1)
        return store_zip(file.filename, raw, db)
    finally:
        await file.close()


def store_zip(filename: str, raw: bytes, db: Session):
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Archive trop volumineuse")
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        raise HTTPException(400, "Archive ZIP invalide")
    infos = archive.infolist()
    if len(infos) > MAX_FILES:
        raise HTTPException(413, "Trop de fichiers dans l'archive")
    pid = str(uuid4())
    root = (PROJECTS / pid).resolve()
    root.mkdir(parents=True, exist_ok=False)
    total = 0
    seen = set()
    try:
        for info in infos:
            name = info.filename.replace("\\", "/")
            parts = Path(name).parts
            if name.startswith("/") or ".." in parts or ":" in name or "\x00" in name:
                raise HTTPException(400, "Chemin ZIP non autorisé")
            unix_type = stat.S_IFMT(info.external_attr >> 16)
            if unix_type not in {0, stat.S_IFREG, stat.S_IFDIR}:
                raise HTTPException(400, "Type de fichier ZIP non autorisé")
            if info.flag_bits & 0x1:
                raise HTTPException(
                    400, "Les archives ZIP chiffrées ne sont pas prises en charge"
                )
            if info.is_dir() or info.file_size > 2 * 1024 * 1024:
                continue
            total += info.file_size
            if total > MAX_UPLOAD_BYTES:
                raise HTTPException(413, "Taille décompressée trop élevée")
            target = (root / name).resolve()
            if root not in target.parents:
                raise HTTPException(400, "Chemin ZIP hors du projet")
            normalized = target.as_posix().casefold()
            if normalized in seen:
                raise HTTPException(400, "Noms de fichiers ZIP en collision")
            seen.add(normalized)
            from .scanner import SECRET

            if SECRET.search(target.relative_to(root).as_posix()):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                contents = archive.read(info)
            except (
                zipfile.BadZipFile,
                RuntimeError,
                NotImplementedError,
                OSError,
            ) as exc:
                raise HTTPException(400, "Entrée ZIP malformée ou illisible") from exc
            target.write_bytes(contents)
        project = Project(id=pid, name=Path(filename).stem[:200], root_path=str(root))
        db.add(project)
        db.commit()
    except Exception:
        db.rollback()
        shutil.rmtree(root, ignore_errors=True)
        raise
    return {
        "id": pid,
        "name": project.name,
        "created_at": project.created_at.isoformat(),
        "files": sum(p.is_file() for p in root.rglob("*")),
    }


@app.get("/api/projects")
def projects(db: Session = Depends(get_db)):
    return [
        {
            "id": p.id,
            "name": p.name,
            "created_at": p.created_at.isoformat(),
            "analyses": len(p.analyses),
            "documents": len(p.documents),
        }
        for p in db.query(Project).order_by(Project.created_at.desc()).all()
    ]


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    """Return dashboard metrics derived from persisted application records."""
    project_rows = db.query(Project).order_by(Project.created_at.desc()).all()
    analysis_rows = (
        db.query(Analysis)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .all()
    )
    project_by_id = {project.id: project for project in project_rows}
    recent = analysis_rows[:8]
    active = [item for item in analysis_rows if item.status in {"queued", "running"}]
    failed = [item for item in analysis_rows if item.status == "failed"]
    open_changes = (
        db.query(ChangeRecord)
        .filter(ChangeRecord.status.in_(["nouveau", "à examiner"]))
        .count()
    )
    projects_needing_update = []
    for project in project_rows:
        latest_analysis = next(
            (
                item
                for item in analysis_rows
                if item.project_id == project.id and item.status == "completed"
            ),
            None,
        )
        if latest_analysis is None:
            continue
        latest_generation = (
            db.query(Generation)
            .filter_by(project_id=project.id)
            .order_by(Generation.created_at.desc())
            .first()
        )
        if (
            latest_generation is None
            or latest_generation.created_at < latest_analysis.created_at
        ):
            projects_needing_update.append(
                {
                    "id": project.id,
                    "name": project.name,
                    "analysis_id": latest_analysis.id,
                    "reason": "Analyse plus récente que la dernière génération documentaire",
                }
            )
    return {
        "project_count": len(project_rows),
        "analysis_count": len(analysis_rows),
        "document_count": db.query(Document).count(),
        "open_change_count": open_changes,
        "active_analyses": [
            {
                "id": item.id,
                "project_id": item.project_id,
                "project_name": project_by_id[item.project_id].name
                if item.project_id in project_by_id
                else "Projet supprimé",
                "status": item.status,
                "progress": item.progress,
            }
            for item in active
        ],
        "recent_analyses": [
            {
                "id": item.id,
                "project_id": item.project_id,
                "project_name": project_by_id[item.project_id].name
                if item.project_id in project_by_id
                else "Projet supprimé",
                "status": item.status,
                "progress": item.progress,
                "error": item.error,
                "created_at": item.created_at.isoformat(),
            }
            for item in recent
        ],
        "recent_failures": [
            {
                "id": item.id,
                "project_id": item.project_id,
                "project_name": project_by_id[item.project_id].name
                if item.project_id in project_by_id
                else "Projet supprimé",
                "error": item.error,
                "created_at": item.created_at.isoformat(),
            }
            for item in failed[:5]
        ],
        "projects_needing_update": projects_needing_update[:8],
        "freshness_basis": "Comparaison des dates de la dernière analyse terminée et de la dernière génération; indicateur temporel, pas une preuve de différence de contenu.",
    }


@app.get("/api/projects/{project_id}")
def project_detail(project_id: str, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Projet introuvable")
    last = max(p.analyses, key=lambda a: a.created_at, default=None)
    return {
        "id": p.id,
        "name": p.name,
        "created_at": p.created_at.isoformat(),
        "analysis_count": len(p.analyses),
        "document_count": len(p.documents),
        "latest_analysis": last.id if last else None,
        "status": last.status if last else "not_analyzed",
    }


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Projet introuvable")
    if (
        db.query(Analysis)
        .filter(
            Analysis.project_id == project_id,
            Analysis.status.in_(["queued", "running"]),
        )
        .first()
    ):
        raise HTTPException(409, "Impossible de supprimer un projet en cours d'analyse")
    root = Path(p.root_path).resolve()
    if root.parent == PROJECTS.resolve():
        shutil.rmtree(root, ignore_errors=True)
    generated = (DOCS / project_id).resolve()
    if generated.parent == DOCS.resolve():
        shutil.rmtree(generated, ignore_errors=True)
    (DOCS / f"{project_id}.zip").unlink(missing_ok=True)
    db.delete(p)
    db.commit()
    return {"deleted": True}


def _issues(db, pid, result):
    db.query(Issue).filter(Issue.project_id == pid).delete()
    if not result.get("symbols"):
        db.add(
            Issue(
                id=str(uuid4()),
                project_id=pid,
                kind="missing_symbols",
                severity="warning",
                message="Aucun symbole détecté par les analyseurs pris en charge",
                source={},
            )
        )
    for warning in result.get("warnings", []):
        db.add(
            Issue(
                id=str(uuid4()),
                project_id=pid,
                kind="analysis_warning",
                severity="info",
                message=warning,
                source={},
            )
        )
    db.commit()


def run_analysis(aid, pid):
    ANALYSIS_SLOTS.acquire()
    db = SessionLocal()
    try:
        a = db.get(Analysis, aid)
        p = db.get(Project, pid)
        if a is None:
            raise LookupError(f"Analysis {aid} disappeared before execution")
        if p is None:
            raise LookupError(f"Project {pid} disappeared before execution")
        previous = (
            db.query(Analysis)
            .filter(
                Analysis.project_id == pid,
                Analysis.status == "completed",
                Analysis.id != aid,
            )
            .order_by(Analysis.created_at.desc(), Analysis.id.desc())
            .first()
        )
        a.status = "running"
        a.progress = 10
        db.commit()
        result = scan(
            Path(p.root_path),
            previous_snapshot=previous.snapshot if previous else None,
        )
        a.snapshot = result
        # A resumed scan replaces, rather than duplicates, any partial records.
        db.query(SourceFileRecord).filter_by(analysis_id=aid).delete()
        db.query(CodeSymbolRecord).filter_by(analysis_id=aid).delete()
        db.query(APIEndpointRecord).filter_by(analysis_id=aid).delete()
        db.add_all(
            [
                SourceFileRecord(
                    id=str(uuid4()),
                    analysis_id=aid,
                    path=f["path"],
                    sha256=f["sha256"],
                    metadata_json=f,
                )
                for f in result["files"]
            ]
        )
        db.add_all(
            [
                CodeSymbolRecord(
                    id=str(uuid4()),
                    analysis_id=aid,
                    name=s["name"],
                    kind=s["kind"],
                    signature=s["signature"],
                    source=s["source"],
                )
                for s in result["symbols"]
            ]
        )
        db.add_all(
            [
                APIEndpointRecord(
                    id=str(uuid4()),
                    analysis_id=aid,
                    method=e["method"],
                    path=e["path"],
                    handler=e["handler"],
                    source=e["source"],
                    parameters=e["parameters"],
                )
                for e in result["endpoints"]
            ]
        )
        a.progress = 100
        a.status = "completed"
        db.commit()
        _issues(db, pid, result)
    except Exception as exc:
        db.rollback()
        logger.exception("Analysis %s failed", aid)
        try:
            a = db.get(Analysis, aid)
            if a:
                a.status = "failed"
                a.error = f"{type(exc).__name__}: {str(exc)[:1000]}"
                db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not persist failure state for analysis %s", aid)
    finally:
        db.close()
        ANALYSIS_SLOTS.release()


@app.post("/api/projects/{project_id}/analyze", status_code=202)
def analyze(project_id: str, bg: BackgroundTasks, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    with ANALYSIS_LOCK:
        existing = (
            db.query(Analysis)
            .filter(
                Analysis.project_id == project_id,
                Analysis.status.in_(["queued", "running"]),
            )
            .order_by(Analysis.created_at.desc())
            .first()
        )
        if existing:
            return {
                "analysis_id": existing.id,
                "status": existing.status,
                "progress": existing.progress,
                "reused": True,
            }
        active = (
            db.query(Analysis)
            .filter(Analysis.status.in_(["queued", "running"]))
            .count()
        )
        if active >= MAX_QUEUED_ANALYSES:
            raise HTTPException(
                429, "Trop d'analyses en attente; réessayez ultérieurement"
            )
        a = Analysis(
            id=str(uuid4()),
            project_id=project_id,
            status="queued",
            progress=0,
            snapshot={},
        )
        db.add(a)
        db.commit()
    # The SQLite queue is consumed by the lifespan worker; BackgroundTasks is
    # retained in the function signature for compatibility with direct callers.
    return {"analysis_id": a.id, "status": a.status, "progress": a.progress}


@app.get("/api/analyses/{analysis_id}")
def analysis(analysis_id: str, db: Session = Depends(get_db)):
    a = db.get(Analysis, analysis_id)
    if not a:
        raise HTTPException(404, "Analyse introuvable")
    return {
        "id": a.id,
        "project_id": a.project_id,
        "status": a.status,
        "progress": a.progress,
        "error": a.error,
        "result": a.snapshot if a.status == "completed" else None,
        "created_at": a.created_at.isoformat(),
    }


def latest(db, pid):
    return (
        db.query(Analysis)
        .filter_by(project_id=pid, status="completed")
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .first()
    )


@app.get("/api/projects/{project_id}/structure")
def structure(project_id: str, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    a = latest(db, project_id)
    if not a:
        raise HTTPException(409, "Analysez le projet avant de consulter sa structure")
    return a.snapshot


def make_docs(result, name):
    languages = (
        "\n".join(
            f"- {k}: {v} fichier(s)" for k, v in result.get("languages", {}).items()
        )
        or "Aucun langage reconnu"
    )
    files = "\n".join(
        f"- `{f['path']}` ({f.get('language') or 'configuration'})"
        for f in result.get("files", [])
    )
    endpoints = (
        "\n".join(
            f"- `{e['method']} {e['path']}` → `{e['handler']}` ({e['source']['file']}:{e['source']['line']})"
            for e in result.get("endpoints", [])
        )
        or "Aucun endpoint pris en charge détecté"
    )
    imports = (
        "\n".join(
            f"- `{item['source'].replace('`', '')}` → `{item['target'].replace('`', '')}` ({item['confidence']})"
            for item in result.get("imports", [])[:200]
        )
        or "Aucune référence d'import prise en charge détectée"
    )
    graph = result.get("dependency_graph", {})
    resolved = graph.get("edges", [])
    internal_edges = [edge for edge in resolved if edge.get("resolution") == "internal"]
    unresolved_edges = [
        edge for edge in resolved if edge.get("resolution") == "unresolved"
    ]
    dependency_doc = (
        "# Dépendances et imports\n\n"
        f"{len(internal_edges)} import(s) interne(s) résolu(s), "
        f"{len(unresolved_edges)} référence(s) locale(s) non résolue(s).\n\n"
        "## Graphe d'import\n\n"
        + (
            "\n".join(
                f"- `{edge['source']}` → `{edge['resolved']}`"
                for edge in internal_edges
            )
            or "Aucun lien interne résolu par les règles statiques."
        )
        + "\n\n## Références non résolues\n\n"
        + (
            "\n".join(
                f"- `{edge['source']}` → `{edge['target']}`"
                for edge in unresolved_edges
            )
            or "Aucune référence locale non résolue détectée."
        )
        + "\n\n## Cycles détectés\n\n"
        + (
            "\n".join(f"- `{' → '.join(cycle)}`" for cycle in graph.get("cycles", []))
            or "Aucun cycle détecté dans les imports résolus."
        )
        + "\n\nLa résolution est statique et limitée aux conventions de fichiers reconnues; elle ne prouve pas le comportement à l'exécution.\n"
    )
    configuration_files = [
        f["path"]
        for f in result.get("files", [])
        if Path(f["path"]).name
        in {
            "pyproject.toml",
            "requirements.txt",
            "package.json",
            "composer.json",
            "Cargo.toml",
            "go.mod",
            "pom.xml",
            "build.gradle",
            "Gemfile",
            "Dockerfile",
            ".env.example",
        }
    ]
    config_doc = (
        "# Configuration détectée\n\n"
        + (
            "\n".join(f"- `{path}`" for path in configuration_files)
            or "Aucun fichier de configuration pris en charge détecté."
        )
        + "\n\nLes valeurs de configuration ne sont pas extraites lorsqu'elles peuvent contenir des secrets. Consultez chaque fichier dans le projet d'origine pour connaître les options exactes.\n"
    )
    limits = result.get("warnings", [])
    report_doc = (
        "# Rapport d'analyse\n\n"
        f"- Fichiers inventoriés : {len(result.get('files', []))}\n"
        f"- Symboles extraits : {len(result.get('symbols', []))}\n"
        f"- Endpoints détectés : {len(result.get('endpoints', []))}\n"
        f"- Imports internes résolus : {len(internal_edges)}\n"
        f"- Références locales non résolues : {len(unresolved_edges)}\n\n"
        f"- Fichiers réutilisés sans réanalyse syntaxique : {result.get('incremental', {}).get('reused_files', 0)}\n"
        f"- Fichiers réanalysés : {result.get('incremental', {}).get('reanalyzed_files', len(result.get('files', [])))}\n"
        f"- Fichiers supprimés depuis le snapshot précédent : {result.get('incremental', {}).get('removed_files', 0)}\n\n"
        "## Limites et avertissements\n\n"
        + (
            "\n".join(f"- {warning}" for warning in limits)
            or "Aucun avertissement du scanner. Les résultats restent limités à l'analyse statique et aux langages/frameworks pris en charge."
        )
        + "\n"
    )
    readme = (
        f"# {name}\n\nDocumentation déterministe produite à partir de l'analyse statique du code.\n\n## Langages\n{languages}\n\n## Frameworks détectés\n"
        + ("\n".join(f"- {x}" for x in result.get("frameworks", [])) or "Aucun")
        + "\n\n## Dépendances détectées\n"
        + (
            "\n".join(f"- `{d}`" for d in result.get("dependencies", []))
            or "Aucune dépendance reconnue"
        )
        + f"\n\n## Fichiers\n{files}\n\n## Entrées détectées\n"
        + ("\n".join(f"- `{e}`" for e in result.get("entry_points", [])) or "Aucune")
        + f"\n\n## API détectée\n{endpoints}\n\n## Références d'import détectées\n{imports}\n\n## Scripts du manifeste\n"
        + (
            "\n".join(
                f"- `{name}` : `{command.replace('`', '')}`"
                for name, command in result.get("scripts", {}).items()
            )
            or "Aucun script de manifeste détecté"
        )
        + "\n\n## Limites\nAnalyse statique uniquement. Les références d'import ne prouvent pas la résolution à l'exécution. Les commandes de lancement et comportements impossibles à déduire ne sont pas inventés. Les bundles JavaScript minifiés et les distributions Bootstrap restent dans l'inventaire, mais leurs symboles sont ignorés afin d'éviter de produire des fiches trompeuses sur du code tiers.\n"
        + "\n## Documentation complémentaire\n\n- [Architecture](docs/architecture.md)\n- [Modules](docs/modules.md)\n- [API](docs/api.md)\n- [Dépendances](docs/dependencies.md)\n- [Configuration](docs/configuration.md)\n- [Rapport d'analyse](docs/analysis-report.md)\n"
    )
    scanner_warnings = result.get("warnings", [])
    if scanner_warnings:
        readme += (
            "\n## Avertissements d'analyse\n\n"
            + "\n".join(f"- {warning}" for warning in scanner_warnings)
            + "\n"
        )
    modules: dict[str, list[dict[str, Any]]] = {}
    for symbol in result.get("symbols", []):
        modules.setdefault(symbol["source"]["file"], []).append(symbol)
    docs = {
        "README.md": readme,
        "docs/architecture.md": architecture_doc(result, name),
        "docs/api.md": "# API détectée\n\n"
        + (
            endpoints + "\n\n[Spécification OpenAPI](../openapi.yaml)."
            if result.get("endpoints")
            else "Aucun endpoint pris en charge détecté."
        ),
        "docs/dependencies.md": dependency_doc,
        "docs/configuration.md": config_doc,
        "docs/analysis-report.md": report_doc,
        "docs/modules.md": "# Modules analysés\n\n"
        + (
            "\n".join(
                f"- [`{path}`](../modules/{path}.md) — {len(items)} symbole(s)"
                for path, items in sorted(modules.items())
            )
            or "Aucun symbole documenté par les extracteurs pris en charge."
        ),
    }
    if result.get("endpoints"):
        docs["openapi.yaml"] = openapi_yaml(result, name)
    for path, items in modules.items():
        content = f"# Module `{path}`\n\nSource : `{path}`\n\n## Symboles détectés\n"
        for s in items:
            content += f"\n### {s['kind']} `{s['signature']}`\n\n{s['docstring'] or 'Aucune docstring déclarée.'}\n\nRéférence : `{path}:{s['source']['line']}`\n"
        docs[f"modules/{path}.md"] = content
    if configuration_files:
        docs["docs/installation.md"] = (
            "# Installation (indices détectés)\n\n"
            + "\n".join(
                f"- Manifeste présent : `{path}`" for path in configuration_files
            )
            + "\n\nLes instructions d'installation exactes dépendent du manifeste et de l'environnement cible. Aucune commande n'est fournie sans preuve suffisante.\n"
        )
        docs["README.md"] += "\n- [Installation](docs/installation.md)\n"
    documented_module_paths = set(modules)
    detected_modules = len(documented_module_paths)
    symbol_count = len(result.get("symbols", []))
    symbol_docstrings = sum(
        bool(symbol.get("docstring", "").strip())
        for symbol in result.get("symbols", [])
    )
    endpoint_count = len(result.get("endpoints", []))
    referenced_symbols = sum(
        bool(symbol.get("source", {}).get("file"))
        for symbol in result.get("symbols", [])
    )
    referenced_endpoints = sum(
        bool(endpoint.get("source", {}).get("file"))
        for endpoint in result.get("endpoints", [])
    )
    evidence_total = symbol_count + endpoint_count
    verified_percent = (
        (100 * (referenced_symbols + referenced_endpoints) / evidence_total)
        if evidence_total
        else None
    )
    missing_local_links = _missing_document_links(docs)
    quality = (
        "\n## Indicateurs documentaires (définitions)\n\n"
        f"- Modules avec symboles extraits et fiche générée : {detected_modules}/{detected_modules} (couverture de génération; les fichiers sans symbole extrait sont hors dénominateur).\n"
        f"- Symboles extraits avec docstring déclarée dans le code : {symbol_docstrings}/{symbol_count}"
        + (
            f" ({100 * symbol_docstrings / symbol_count:.1f} %)."
            if symbol_count
            else " (non applicable : aucun symbole extrait)."
        )
        + f"\n- Endpoints listés dans la documentation API : {endpoint_count}/{endpoint_count}"
        + (
            " (100 %)."
            if endpoint_count
            else " (non applicable : aucun endpoint pris en charge détecté)."
        )
        + f"\n- Éléments extraits avec référence de fichier : {referenced_symbols + referenced_endpoints}/{evidence_total}"
        + (
            f" ({verified_percent:.1f} %; cela mesure la présence d'une référence source, pas la vérité d'une description)."
            if verified_percent is not None
            else " (non applicable)."
        )
        + f"\n- Liens Markdown locaux cassés détectés à la génération : {len(missing_local_links)}.\n"
        + (
            "\nLiens en erreur :\n"
            + "\n".join(f"- {link}" for link in missing_local_links)
            + "\n"
            if missing_local_links
            else ""
        )
    )
    docs["docs/analysis-report.md"] += quality
    return docs


def _missing_document_links(documents):
    import posixpath
    from urllib.parse import unquote, urlsplit

    generated_paths = set(documents)
    missing = []
    for source, content in documents.items():
        if not source.endswith(".md"):
            continue
        for target in re.findall(r"\]\(([^)]+)\)", content):
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            linked_path = posixpath.normpath(
                posixpath.join(posixpath.dirname(source), unquote(parsed.path))
            )
            if linked_path not in generated_paths:
                missing.append(f"{source} → {target}")
    return missing


def architecture_doc(result, name):
    nodes = result.get("files", [])[:50]

    def diagram_label(value):
        return re.sub(r"[^A-Za-z0-9 _./:-]", "_", str(value))[:120] or "inconnu"

    project_label = diagram_label(name)
    node_ids = {f["path"]: f"F{i}" for i, f in enumerate(nodes)}
    declarations = "\n".join(
        f'  {node_ids[f["path"]]}["{diagram_label(f["path"])}"]' for f in nodes
    )
    edges = [
        edge
        for edge in result.get("dependency_graph", {}).get("edges", [])
        if edge.get("source") in node_ids and edge.get("resolved") in node_ids
    ][:100]
    links = "\n".join(
        f"  {node_ids[edge['source']]} --> {node_ids[edge['resolved']]}"
        for edge in edges
    )
    if not links:
        links = (
            f"  Project --> {next(iter(node_ids.values()))}"
            if node_ids
            else '  Project --> StaticAnalysis["Aucun fichier reconnu"]'
        )
    return f"# Architecture\n\nInventaire statique de **{name}**. Le diagramme relie les modules lorsque l'import a été résolu dans le projet.\n\n```mermaid\nflowchart TD\n  Project[\"{project_label}\"]\n{declarations}\n{links}\n```\n\n## Limites\nLes relations montrent des imports statiques, pas des appels d'exécution prouvés. Le diagramme est limité aux 50 premiers fichiers et 100 liens résolus. Les libellés sont assainis pour éviter toute interprétation comme syntaxe Mermaid.\n"


def openapi_yaml(result, project_name="API détectée"):
    import yaml

    paths: dict[str, Any] = {}
    unrepresented_routes = []
    for e in result.get("endpoints", []):
        raw_path = e["path"]
        path = re.sub(r"<(?:(?:\w+):)?([A-Za-z_]\w*)>", r"{\1}", raw_path)
        path = re.sub(r":([A-Za-z_]\w*)", r"{\1}", path)
        method = e["method"].lower()
        if method not in {
            "get",
            "post",
            "put",
            "patch",
            "delete",
            "options",
            "head",
            "trace",
        }:
            unrepresented_routes.append(
                {
                    "path": path,
                    "method": e["method"],
                    "handler": e.get("handler"),
                    "source": e.get("source", {}),
                    "reason": "La méthode HTTP n'est pas déductible statiquement.",
                }
            )
            continue
        source = e.get("source", {})
        operation = paths.setdefault(path, {}).get(method)
        if operation is not None:
            sources = operation["x-static-analysis"]["sources"]
            sources.append({"file": source.get("file"), "line": source.get("line")})
            operation["description"] = (
                "Route ambiguë : plusieurs déclarations partagent ce chemin et cette méthode. "
                "Vérifiez les sources listées dans x-static-analysis."
            )
            continue
        path_parameters = re.findall(r"\{([^{}]+)\}", path)
        known_details = {
            item.get("name"): item
            for item in e.get("parameter_details", [])
            if item.get("in") in {"path", "query", "header"}
        }
        parameters = []
        for parameter_name in path_parameters:
            detail = known_details.get(parameter_name, {})
            parameters.append(
                {
                    "name": parameter_name,
                    "in": "path",
                    "required": True,
                    "schema": detail.get("schema") or {"type": "string"},
                    "description": detail.get(
                        "description", "Type non déterminé par l'analyse statique."
                    ),
                }
            )
        parameters.extend(
            {
                "name": detail["name"],
                "in": detail["in"],
                "required": detail["required"],
                "schema": detail.get("schema") or {},
                "description": detail.get("description", "Type partiel."),
            }
            for name, detail in known_details.items()
            if name not in path_parameters and detail.get("in") in {"query", "header"}
        )
        source_ref = {"file": source.get("file"), "line": source.get("line")}
        operation_id = re.sub(
            r"\W+",
            "_",
            f"{method}_{e.get('handler', 'handler')}_{path}_{source.get('line', 'unknown')}",
        ).strip("_")
        paths[path] = paths.get(path, {})
        paths[path][method] = {
            "operationId": operation_id,
            "summary": f"Route détectée : {e.get('handler', 'handler')}",
            "description": f"Détection statique depuis {source.get('file', 'source inconnue')}:{source.get('line', '?')}. Les réponses et les types de paramètres ne sont pas déduits.",
            "tags": [Path(source.get("file", "API")).parent.name or "API"],
            "parameters": parameters,
            "responses": {
                str(e["declared_status_code"]): {
                    "description": "Code HTTP déclaré dans le décorateur de route."
                }
            }
            if e.get("declared_status_code")
            else {
                "default": {
                    "description": "Réponse et code HTTP non déterminés par l'analyse statique."
                }
            },
            "x-static-analysis": {
                "confidence": e.get("confidence", "medium"),
                "sources": [source_ref],
            },
        }
        request_body = e.get("request_body")
        if request_body:
            paths[path][method]["requestBody"] = {
                "required": request_body.get("required", False),
                "description": request_body.get(
                    "description", "Corps détecté; schéma partiel."
                ),
                "content": {
                    "application/json": {"schema": request_body.get("schema") or {}}
                },
            }
        response_model = e.get("response_model")
        if response_model:
            response_schema = {
                "str": {"type": "string"},
                "int": {"type": "integer"},
                "float": {"type": "number"},
                "bool": {"type": "boolean"},
            }.get(response_model)
            if response_schema:
                response_key = (
                    "default"
                    if "default" in paths[path][method]["responses"]
                    else next(iter(paths[path][method]["responses"]))
                )
                paths[path][method]["responses"][response_key]["content"] = {
                    "application/json": {"schema": response_schema}
                }
    document = yaml.safe_dump(
        {
            "openapi": "3.0.3",
            "info": {
                "title": project_name,
                "version": "0.1.0",
                "description": "Schémas limités aux informations vérifiables.",
            },
            "paths": paths,
            **(
                {"x-static-analysis-unrepresented-routes": unrepresented_routes}
                if unrepresented_routes
                else {}
            ),
        },
        sort_keys=False,
        allow_unicode=True,
    )
    _validate_openapi(document)
    return document


def _validate_openapi(document: str):
    import yaml

    parsed = yaml.safe_load(document)
    if not isinstance(parsed, dict) or parsed.get("openapi") != "3.0.3":
        raise ValueError("Document OpenAPI invalide: version absente ou inconnue")
    if (
        not isinstance(parsed.get("info"), dict)
        or not parsed["info"].get("title")
        or not parsed["info"].get("version")
    ):
        raise ValueError("Document OpenAPI invalide: info incomplet")
    if not isinstance(parsed.get("paths"), dict):
        raise TypeError("Document OpenAPI invalide: paths absent")
    for path, operations in parsed["paths"].items():
        if (
            not isinstance(path, str)
            or not path.startswith("/")
            or not isinstance(operations, dict)
        ):
            raise ValueError("Document OpenAPI invalide: chemin mal formé")
        for method, operation in operations.items():
            if (
                method
                not in {
                    "get",
                    "post",
                    "put",
                    "patch",
                    "delete",
                    "options",
                    "head",
                    "trace",
                }
                or not isinstance(operation, dict)
                or not isinstance(operation.get("responses"), dict)
            ):
                raise ValueError("Document OpenAPI invalide: opération sans réponses")
    try:
        from openapi_spec_validator import validate
    except ImportError:
        # Minimal installations keep the structural checks above; the declared
        # production dependency performs full OpenAPI schema validation.
        return
    validate(parsed)


@app.post("/api/projects/{project_id}/generate")
def generate(project_id: str, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    a = latest(db, project_id)
    if not p:
        raise HTTPException(404, "Projet introuvable")
    if not a:
        raise HTTPException(409, "Une analyse terminée est requise")
    output = make_docs(a.snapshot, p.name)
    selected_provider = "deterministic"
    warnings = []
    try:
        import json

        from .agents.orchestrator import get_provider
        from .agents.prompts import module_prompt

        llm = get_provider()
        if llm is not None:
            modules: dict[str, list[dict[str, Any]]] = {}
            for symbol in a.snapshot.get("symbols", []):
                modules.setdefault(symbol["source"]["file"], []).append(symbol)
            enriched = 0
            for source, symbols in list(modules.items())[:15]:
                try:
                    payload = json.loads(llm.complete(module_prompt(source, symbols)))
                    description = payload.get("description")
                    if not isinstance(description, str) or len(description) > 1200:
                        raise ValueError("description LLM invalide")
                    path = f"modules/{source}.md"
                    if path in output:
                        output[path] += (
                            "\n## Explication générée par IA — à valider\n\n"
                            + description.strip()
                            + "\n"
                        )
                        facts = payload.get("facts", [])
                        uncertainties = payload.get("uncertainties", [])
                        if isinstance(facts, list) and facts:
                            output[path] += (
                                "\nFaits déduits des symboles fournis :\n"
                                + "\n".join(f"- {str(x)[:300]}" for x in facts[:8])
                                + "\n"
                            )
                        if isinstance(uncertainties, list) and uncertainties:
                            output[path] += (
                                "\nIncertitudes signalées :\n"
                                + "\n".join(
                                    f"- {str(x)[:300]}" for x in uncertainties[:8]
                                )
                                + "\n"
                            )
                        enriched += 1
                except Exception as exc:  # noqa: BLE001 - provider failures must preserve deterministic generation
                    warnings.append(
                        f"Explication IA indisponible pour {source} ({type(exc).__name__})."
                    )
            selected_provider = LLM_PROVIDER if enriched else "deterministic"
            if enriched < len(modules):
                warnings.append(
                    f"{len(modules) - enriched} module(s) non enrichi(s) par IA (limite de 15 ou réponse invalide)."
                )
    except Exception as exc:  # noqa: BLE001 - provider failures must preserve deterministic generation
        warnings.append(
            "Fournisseur IA indisponible; génération déterministe conservée "
            f"({type(exc).__name__})."
        )
    if warnings:
        output["README.md"] += (
            "\n## Avertissements de génération\n\n"
            + "\n".join(f"- {warning}" for warning in warnings)
            + "\n"
        )
    out = (DOCS / project_id).resolve()
    out.mkdir(parents=True, exist_ok=True)
    previous_documents = db.query(Document).filter_by(project_id=project_id).all()
    previous_by_path = {document.path: document for document in previous_documents}
    for relative_path in output:
        target = (out / relative_path).resolve()
        if out not in target.parents:
            raise HTTPException(400, "Chemin documentaire non autorisé")
        if target.exists():
            previous = previous_by_path.get(relative_path)
            if (
                not previous
                or not target.is_file()
                or target.read_text(encoding="utf-8") != previous.content
            ):
                raise HTTPException(
                    409,
                    f"Le document {relative_path} a été modifié manuellement ou créé hors de l'agent; sauvegardez-le avant de générer à nouveau.",
                )
    output_paths = set(output)
    for previous in previous_documents:
        if previous.path in output_paths:
            continue
        stale_path = (out / previous.path).resolve()
        if out not in stale_path.parents:
            raise HTTPException(400, "Chemin documentaire existant non autorisé")
        if stale_path.exists():
            if (
                not stale_path.is_file()
                or stale_path.read_text(encoding="utf-8") != previous.content
            ):
                raise HTTPException(
                    409,
                    f"Le document {previous.path} a été modifié manuellement; il n'a pas été supprimé.",
                )
            stale_path.unlink()
    db.query(Document).filter_by(project_id=project_id).delete()
    for path, content in output.items():
        target = (out / path).resolve()
        if out not in target.parents:
            raise HTTPException(400, "Chemin documentaire non autorisé")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        db.add(
            Document(
                id=str(uuid4()),
                project_id=project_id,
                path=path,
                title=Path(path).name,
                content=content,
            )
        )
    generation = Generation(
        id=str(uuid4()), project_id=project_id, provider=selected_provider
    )
    db.add(generation)
    db.flush()
    db.add_all(
        [
            GenerationDocument(
                id=str(uuid4()),
                generation_id=generation.id,
                path=path,
                title=Path(path).name,
                content=content,
            )
            for path, content in output.items()
        ]
    )
    db.commit()
    return {
        "generated": len(output),
        "provider": selected_provider,
        "warnings": warnings,
        "documents": [{"path": k, "title": Path(k).name} for k in output],
    }


@app.get("/api/projects/{project_id}/documentation")
def documentation(project_id: str, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    return [
        {
            "id": d.id,
            "path": d.path,
            "title": d.title,
            "content": d.content,
            "created_at": d.created_at.isoformat(),
        }
        for d in db.query(Document).filter_by(project_id=project_id).all()
    ]


@app.get("/api/projects/{project_id}/documentation/{document_id}")
def document(project_id: str, document_id: str, db: Session = Depends(get_db)):
    d = db.query(Document).filter_by(project_id=project_id, id=document_id).first()
    if not d:
        raise HTTPException(404, "Document introuvable")
    return {"id": d.id, "path": d.path, "title": d.title, "content": d.content}


@app.get("/api/projects/{project_id}/issues")
def issues(project_id: str, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    return [
        {
            "id": i.id,
            "kind": i.kind,
            "severity": i.severity,
            "message": i.message,
            "source": i.source,
            "resolved": i.resolved,
        }
        for i in db.query(Issue).filter_by(project_id=project_id).all()
    ]


@app.get("/api/projects/{project_id}/history")
def history(project_id: str, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    analyses = (
        db.query(Analysis)
        .filter_by(project_id=project_id)
        .order_by(Analysis.created_at.desc())
        .all()
    )
    generations = (
        db.query(Generation)
        .filter_by(project_id=project_id)
        .order_by(Generation.created_at.desc())
        .all()
    )
    return {
        "analyses": [
            {
                "id": item.id,
                "status": item.status,
                "progress": item.progress,
                "error": item.error,
                "created_at": item.created_at.isoformat(),
                "files": len(item.snapshot.get("files", [])),
                "symbols": len(item.snapshot.get("symbols", [])),
            }
            for item in analyses
        ],
        "generations": [
            {
                "id": item.id,
                "provider": item.provider,
                "created_at": item.created_at.isoformat(),
                "document_count": db.query(GenerationDocument)
                .filter_by(generation_id=item.id)
                .count(),
            }
            for item in generations
        ],
    }


@app.get("/api/projects/{project_id}/generations/{generation_id}")
def generation_preview(
    project_id: str, generation_id: str, db: Session = Depends(get_db)
):
    generation = db.get(Generation, generation_id)
    if not generation or generation.project_id != project_id:
        raise HTTPException(404, "Version documentaire introuvable")
    documents = (
        db.query(GenerationDocument)
        .filter_by(generation_id=generation_id)
        .order_by(GenerationDocument.path)
        .all()
    )
    if not documents:
        raise HTTPException(
            409, "Cette ancienne génération ne contient pas de snapshot restaurable"
        )
    return {
        "id": generation.id,
        "provider": generation.provider,
        "created_at": generation.created_at.isoformat(),
        "documents": [
            {"path": doc.path, "title": doc.title, "content": doc.content}
            for doc in documents
        ],
    }


@app.post("/api/projects/{project_id}/generations/{generation_id}/restore")
def restore_generation(
    project_id: str, generation_id: str, db: Session = Depends(get_db)
):
    project = db.get(Project, project_id)
    generation = db.get(Generation, generation_id)
    if not project:
        raise HTTPException(404, "Projet introuvable")
    if not generation or generation.project_id != project_id:
        raise HTTPException(404, "Version documentaire introuvable")
    target_documents = (
        db.query(GenerationDocument)
        .filter_by(generation_id=generation_id)
        .order_by(GenerationDocument.path)
        .all()
    )
    if not target_documents:
        raise HTTPException(
            409, "Cette génération ne contient pas de snapshot restaurable"
        )

    output_root = (DOCS / project_id).resolve()
    current_documents = db.query(Document).filter_by(project_id=project_id).all()
    current_by_path = {doc.path: doc for doc in current_documents}
    target_paths = set()
    planned_writes = []
    for doc in target_documents:
        target = (output_root / doc.path).resolve()
        if output_root not in target.parents:
            raise HTTPException(400, "Chemin documentaire de version non autorisé")
        if target in target_paths:
            raise HTTPException(409, "Version documentaire ambiguë : chemin dupliqué")
        target_paths.add(target)
        if target.exists():
            current = current_by_path.get(doc.path)
            expected = current.content if current else doc.content
            if not target.is_file() or target.read_text(encoding="utf-8") != expected:
                raise HTTPException(
                    409,
                    f"Le document {doc.path} a été modifié manuellement ou créé hors de l'agent.",
                )
        planned_writes.append((target, doc.content))

    planned_removals = []
    for current_doc in current_documents:
        current_path = (output_root / current_doc.path).resolve()
        if output_root not in current_path.parents:
            raise HTTPException(400, "Chemin documentaire courant non autorisé")
        if current_path.exists():
            if (
                not current_path.is_file()
                or current_path.read_text(encoding="utf-8") != current_doc.content
            ):
                raise HTTPException(
                    409,
                    f"Le document {current_doc.path} a été modifié manuellement; restaurez-le ou régénérez avant de continuer.",
                )
            if current_path not in target_paths:
                planned_removals.append(current_path)

    for path in planned_removals:
        path.unlink()
    for target, content in planned_writes:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    db.query(Document).filter_by(project_id=project_id).delete()
    restored = [
        Document(
            id=str(uuid4()),
            project_id=project_id,
            path=doc.path,
            title=doc.title,
            content=doc.content,
        )
        for doc in target_documents
    ]
    db.add_all(restored)
    restore_record = Generation(
        id=str(uuid4()), project_id=project_id, provider=f"restore:{generation_id}"
    )
    db.add(restore_record)
    db.flush()
    db.add_all(
        [
            GenerationDocument(
                id=str(uuid4()),
                generation_id=restore_record.id,
                path=doc.path,
                title=doc.title,
                content=doc.content,
            )
            for doc in target_documents
        ]
    )
    db.commit()
    return {
        "restored_from": generation_id,
        "generation_id": restore_record.id,
        "count": len(restored),
    }


@app.post("/api/projects/{project_id}/compare")
def compare(project_id: str, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    rows = (
        db.query(Analysis)
        .filter_by(project_id=project_id, status="completed")
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .limit(2)
        .all()
    )
    if len(rows) < 2:
        raise HTTPException(409, "Deux analyses terminées sont nécessaires")
    current, previous = rows[0].snapshot, rows[1].snapshot
    old = {f["path"]: f for f in previous.get("files", [])}
    new = {f["path"]: f for f in current.get("files", [])}
    changes = (
        [
            {"type": "added", "file": p, "severity": "info"}
            for p in new.keys() - old.keys()
        ]
        + [
            {"type": "removed", "file": p, "severity": "warning"}
            for p in old.keys() - new.keys()
        ]
        + [
            {"type": "modified", "file": p, "severity": "info"}
            for p in old.keys() & new.keys()
            if old[p]["sha256"] != new[p]["sha256"]
        ]
    )

    def symbol_map(snapshot):
        return {
            (s["source"]["file"], s["name"], s["kind"]): s
            for s in snapshot.get("symbols", [])
        }

    old_symbols, new_symbols = symbol_map(previous), symbol_map(current)
    changes += [
        {
            "type": "symbol_added",
            "file": key[0],
            "symbol": value["signature"],
            "severity": "info",
        }
        for key, value in new_symbols.items()
        if key not in old_symbols
    ]
    changes += [
        {
            "type": "symbol_removed",
            "file": key[0],
            "symbol": value["signature"],
            "severity": "warning",
        }
        for key, value in old_symbols.items()
        if key not in new_symbols
    ]
    changes += [
        {
            "type": "signature_changed",
            "file": key[0],
            "before": old_symbols[key]["signature"],
            "after": new_symbols[key]["signature"],
            "severity": "warning",
        }
        for key in old_symbols.keys() & new_symbols.keys()
        if old_symbols[key]["signature"] != new_symbols[key]["signature"]
    ]

    def endpoint_map(snapshot):
        return {(e["method"], e["path"]): e for e in snapshot.get("endpoints", [])}

    old_endpoints, new_endpoints = endpoint_map(previous), endpoint_map(current)
    changes += [
        {
            "type": "endpoint_added",
            "endpoint": key,
            "source": value["source"],
            "severity": "warning",
        }
        for key, value in new_endpoints.items()
        if key not in old_endpoints
    ]
    changes += [
        {
            "type": "endpoint_removed",
            "endpoint": key,
            "source": value["source"],
            "severity": "warning",
        }
        for key, value in old_endpoints.items()
        if key not in new_endpoints
    ]
    changes += [
        {
            "type": "endpoint_parameters_changed",
            "endpoint": key,
            "before": old_endpoints[key].get("parameters", []),
            "after": new_endpoints[key].get("parameters", []),
            "severity": "warning",
        }
        for key in old_endpoints.keys() & new_endpoints.keys()
        if old_endpoints[key].get("parameters", [])
        != new_endpoints[key].get("parameters", [])
    ]
    docs = db.query(Document).filter_by(project_id=project_id).all()
    for change in changes:
        removed_symbol = (
            change.get("symbol") if change["type"] == "symbol_removed" else None
        )
        if removed_symbol:
            referenced = next(
                (doc for doc in docs if removed_symbol in doc.content), None
            )
            if referenced:
                changes.append(
                    {
                        "type": "outdated_document",
                        "document": referenced.path,
                        "symbol": removed_symbol,
                        "severity": "warning",
                    }
                )
        if change["type"] == "endpoint_added":
            method, path = change["endpoint"]
            readme = next((doc for doc in docs if doc.path == "README.md"), None)
            if readme and f"{method} {path}" not in readme.content:
                changes.append(
                    {
                        "type": "undocumented_endpoint",
                        "document": readme.path,
                        "endpoint": change["endpoint"],
                        "source": change["source"],
                        "severity": "warning",
                    }
                )
    existing_changes = {
        item.id: item
        for item in db.query(ChangeRecord).filter_by(
            project_id=project_id, from_analysis=rows[1].id, to_analysis=rows[0].id
        )
    }
    enriched_changes = []
    for change in changes:
        fingerprint = json.dumps(
            change, ensure_ascii=False, sort_keys=True, default=str
        )
        change_id = hashlib.sha256(
            f"{project_id}:{rows[1].id}:{rows[0].id}:{fingerprint}".encode()
        ).hexdigest()
        record = existing_changes.get(change_id)
        source = change.get("source") or {}
        evidence = {
            "source": source,
            "details": {
                key: value
                for key, value in change.items()
                if key not in {"type", "severity", "source"}
            },
        }
        proposal = {
            "endpoint_added": "Documenter la route dans docs/api.md et openapi.yaml.",
            "endpoint_removed": "Vérifier puis retirer ou remplacer la route dans la documentation API.",
            "symbol_removed": "Vérifier les fiches de module et retirer la référence au symbole supprimé.",
            "signature_changed": "Mettre à jour la signature documentée et vérifier ses exemples.",
            "outdated_document": "Relire les références de ce document et les aligner sur le code actuel.",
            "undocumented_endpoint": "Ajouter cet endpoint à la documentation API.",
        }.get(
            change["type"],
            "Examiner les documents liés au fichier et valider la mise à jour nécessaire.",
        )
        if not record:
            record = ChangeRecord(
                id=change_id,
                project_id=project_id,
                from_analysis=rows[1].id,
                to_analysis=rows[0].id,
                kind=change["type"],
                file=change.get("file") or source.get("file"),
                document=change.get("document"),
                before_value={"value": change["before"]} if "before" in change else {},
                after_value={"value": change["after"]} if "after" in change else {},
                severity=change.get("severity", "info"),
                confidence="high"
                if source.get("file") or change.get("file")
                else "medium",
                evidence=evidence,
                proposal=proposal,
                status="nouveau",
            )
            db.add(record)
        enriched_changes.append(
            {
                **change,
                "id": change_id,
                "status": record.status,
                "confidence": record.confidence,
                "evidence": record.evidence,
                "proposal": record.proposal,
                "document": record.document or change.get("document"),
            }
        )
    db.commit()
    return {
        "changes": enriched_changes,
        "from_analysis": rows[1].id,
        "to_analysis": rows[0].id,
        "semantic_changes": "Les empreintes repèrent les fichiers modifiés, pas tous les changements sémantiques.",
    }


@app.patch("/api/projects/{project_id}/changes/{change_id}")
def update_change(
    project_id: str,
    change_id: str,
    body: UpdateChangeRequest,
    db: Session = Depends(get_db),
):
    change = db.get(ChangeRecord, change_id)
    if not change or change.project_id != project_id:
        raise HTTPException(404, "Écart introuvable")
    change.status = body.status
    db.commit()
    return {"id": change.id, "status": change.status}


@app.post("/api/projects/{project_id}/apply")
def apply(
    project_id: str,
    body: ApplyDocumentsRequest,
    db: Session = Depends(get_db),
):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    ids = list(dict.fromkeys(body.document_ids))
    docs = (
        db.query(Document)
        .filter(Document.project_id == project_id, Document.id.in_(ids))
        .all()
    )
    if len(docs) != len(ids):
        raise HTTPException(404, "Un ou plusieurs documents sont introuvables")
    out = (DOCS / project_id).resolve()
    for d in docs:
        target = (out / d.path).resolve()
        if out not in target.parents:
            raise HTTPException(400, "Chemin documentaire non autorisé")
        if target.exists() and (
            not target.is_file() or target.read_text(encoding="utf-8") != d.content
        ):
            raise HTTPException(
                409, f"Le document {d.path} a été modifié manuellement."
            )
    for d in docs:
        target = (out / d.path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(d.content, encoding="utf-8")
    return {"applied": [d.id for d in docs], "count": len(docs)}


@app.get("/api/projects/{project_id}/download")
def download(project_id: str, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projet introuvable")
    out = (DOCS / project_id).resolve()
    if not out.exists() or not list(out.rglob("*")):
        raise HTTPException(404, "Aucune documentation générée")
    archive = DOCS / f"{project_id}.zip"
    shutil.make_archive(str(archive.with_suffix("")), "zip", out)
    return FileResponse(
        archive,
        filename=f"{project_id}-documentation.zip",
        media_type="application/zip",
    )
