import asyncio
import io
import json
import zipfile
from datetime import UTC, datetime

import pytest
import yaml
from app import main
from app.database import SessionLocal
from app.models import Analysis
from app.schemas import ApplyDocumentsRequest, UpdateChangeRequest
from fastapi import HTTPException
from starlette.background import BackgroundTasks


def _zip(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, content in entries:
            archive.writestr(path, content)
    return buffer.getvalue()


def _expect_status(call, status):
    with pytest.raises(HTTPException) as error:
        call()
    assert error.value.status_code == status


def test_missing_project_and_child_routes_return_consistent_errors():
    from app.multiagent.api import get_run, list_runs

    db = SessionLocal()
    try:
        _expect_status(lambda: main.project_detail("missing", db), 404)
        _expect_status(lambda: main.delete_project("missing", db), 404)
        _expect_status(
            lambda: main.analyze("missing", BackgroundTasks(), db), 404
        )
        _expect_status(lambda: main.analysis("missing", db), 404)
        _expect_status(lambda: main.structure("missing", db), 404)
        _expect_status(lambda: main.generate("missing", db), 404)
        _expect_status(lambda: main.documentation("missing", db), 404)
        _expect_status(lambda: main.document("missing", "doc", db), 404)
        _expect_status(lambda: main.issues("missing", db), 404)
        _expect_status(lambda: main.history("missing", db), 404)
        _expect_status(lambda: main.generation_preview("missing", "gen", db), 404)
        _expect_status(
            lambda: main.restore_generation("missing", "gen", db), 404
        )
        _expect_status(lambda: main.compare("missing", db), 404)
        _expect_status(
            lambda: main.update_change(
                "missing", "change", UpdateChangeRequest(status="résolu"), db
            ),
            404,
        )
        _expect_status(
            lambda: main.apply(
                "missing", ApplyDocumentsRequest(document_ids=["unknown"]), db
            ),
            404,
        )
        _expect_status(lambda: main.download("missing", db), 404)
        _expect_status(lambda: list_runs("missing", db), 404)
        _expect_status(lambda: get_run("missing", "run", db), 404)
    finally:
        db.close()


def test_project_route_conflicts_and_empty_states():
    db = SessionLocal()
    project_id = None
    try:
        project_id = main.store_zip("empty-state.zip", _zip([("main.py", "x=1")]), db)[
            "id"
        ]
        assert main.project_detail(project_id, db)["status"] == "not_analyzed"
        _expect_status(lambda: main.structure(project_id, db), 409)
        _expect_status(lambda: main.generate(project_id, db), 409)
        _expect_status(lambda: main.download(project_id, db), 404)
        _expect_status(lambda: main.compare(project_id, db), 409)
        queued = Analysis(
            id="api-edge-queued",
            project_id=project_id,
            status="queued",
            progress=0,
            snapshot={},
        )
        db.add(queued)
        db.commit()
        _expect_status(lambda: main.delete_project(project_id, db), 409)
        result = main.analyze(project_id, BackgroundTasks(), db)
        assert result["reused"] is True
        assert result["analysis_id"] == queued.id
    finally:
        if project_id:
            db.query(Analysis).filter_by(project_id=project_id).delete()
            db.commit()
            main.delete_project(project_id, db)
        db.close()


def test_analysis_queue_enforces_capacity(monkeypatch):
    db = SessionLocal()
    pid = None
    try:
        pid = main.store_zip("queue-capacity.zip", _zip([("main.py", "x=1")]), db)["id"]
        monkeypatch.setattr(main, "MAX_QUEUED_ANALYSES", 0)
        _expect_status(
            lambda: main.analyze(pid, BackgroundTasks(), db), 429
        )
    finally:
        if pid:
            main.delete_project(pid, db)
        db.close()


@pytest.mark.parametrize(
    "entries",
    [
        [("A.py", "x=1"), ("a.py", "x=2")],
        [("folder/../escape.py", "x=1")],
    ],
)
def test_zip_rejects_collisions_and_non_normalized_paths(entries):
    db = SessionLocal()
    try:
        _expect_status(
            lambda: main.store_zip("bad.zip", _zip(entries), db), 400
        )
    finally:
        db.close()


def test_zip_rejects_encryption_flag_and_document_links_skip_external_targets():
    from app.main import _missing_document_links

    raw = bytearray(_zip([("main.py", "x=1")]))
    local = raw.index(b"PK\x03\x04")
    central = raw.index(b"PK\x01\x02")
    raw[local + 6] |= 1
    raw[central + 8] |= 1
    db = SessionLocal()
    try:
        _expect_status(lambda: main.store_zip("encrypted.zip", bytes(raw), db), 400)
    finally:
        db.close()

    missing = _missing_document_links({
        "README.md": "[present](docs/api.md) [fragment](#top) [web](https://example.test) [absent](missing.md)",
        "docs/api.md": "# API",
    })
    assert missing == ["README.md → missing.md"]


def test_zip_limits_raw_count_and_decompressed_size(monkeypatch):
    db = SessionLocal()
    try:
        monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 10)
        _expect_status(lambda: main.store_zip("large.zip", b"x" * 11, db), 413)

        monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 100_000)
        monkeypatch.setattr(main, "MAX_FILES", 0)
        _expect_status(lambda: main.store_zip("many.zip", _zip([("a.py", "x")]), db), 413)

        compressed = io.BytesIO()
        with zipfile.ZipFile(compressed, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("large.txt", "A" * 10_000)
        monkeypatch.setattr(main, "MAX_FILES", 100)
        monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 200)
        assert len(compressed.getvalue()) < 200
        _expect_status(
            lambda: main.store_zip("expanded.zip", compressed.getvalue(), db), 413
        )
    finally:
        db.close()


def test_failed_analysis_is_persisted_and_empty_issue_snapshot_warns(monkeypatch):
    db = SessionLocal()
    project_id = None
    try:
        project_id = main.store_zip("failed-analysis.zip", _zip([("main.py", "x=1")]), db)[
            "id"
        ]
        queued = main.analyze(project_id, BackgroundTasks(), db)

        def fail_scan(*args, **kwargs):
            raise ValueError("synthetic scanner failure")

        monkeypatch.setattr(main, "scan", fail_scan)
        main.run_analysis(queued["analysis_id"], project_id)
        db.expire_all()
        assert main.analysis(queued["analysis_id"], db)["status"] == "failed"
        assert "synthetic scanner failure" in main.analysis(
            queued["analysis_id"], db
        )["error"]
        main._issues(db, project_id, {"symbols": [], "warnings": ["warning"]})
        issue_rows = main.issues(project_id, db)
        assert {row["kind"] for row in issue_rows} == {
            "missing_symbols",
            "analysis_warning",
        }
    finally:
        if project_id:
            db.query(Analysis).filter_by(project_id=project_id).delete()
            db.commit()
            main.delete_project(project_id, db)
        db.close()


def test_no_queued_analysis_and_cancelled_worker_are_idle():
    assert main.process_next_queued_analysis() is False
    event = asyncio.Event()
    event.set()
    asyncio.run(main.analysis_worker(event))


def test_analysis_worker_recovers_after_transient_queue_error(monkeypatch):
    event = asyncio.Event()
    calls = 0

    async def fail_once(_):
        nonlocal calls
        calls += 1
        event.set()
        raise RuntimeError("temporary database issue")

    monkeypatch.setattr(main.asyncio, "to_thread", fail_once)
    asyncio.run(main.analysis_worker(event))
    assert calls == 1


def test_analysis_worker_retries_after_idle_poll_timeout(monkeypatch):
    event = asyncio.Event()
    calls = 0

    async def idle(awaitable, **kwargs):
        nonlocal calls
        awaitable.close()
        calls += 1
        event.set()
        raise TimeoutError

    monkeypatch.setattr(main, "process_next_queued_analysis", lambda: False)
    monkeypatch.setattr(main.asyncio, "wait_for", idle)
    asyncio.run(main.analysis_worker(event))
    assert calls == 1


def test_run_analysis_records_missing_job_without_leaking_slot():
    main.run_analysis("job-that-disappeared", "project-that-disappeared")
    assert main.process_next_queued_analysis() is False


def test_store_zip_skips_sensitive_and_oversized_files(monkeypatch):
    db = SessionLocal()
    pid = None
    try:
        monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 5_000_000)
        result = main.store_zip(
            "filtered.zip",
            _zip([(".env", "SECRET=hidden"), ("large.py", "x" * (2 * 1024 * 1024 + 1)), ("ok.py", "x=1")]),
            db,
        )
        pid = result["id"]
        assert result["files"] == 1
        root = main.Path(result["root_path"]) if "root_path" in result else main.PROJECTS / pid
        assert (root / "ok.py").exists()
        assert not (root / ".env").exists()
        assert not (root / "large.py").exists()
    finally:
        if pid:
            main.delete_project(pid, db)
        db.close()


@pytest.mark.parametrize(
    "document",
    [
        "null",
        "openapi: 3.0.3\ninfo: {}\npaths: {}\n",
        "openapi: 3.0.3\ninfo: {title: x, version: '1'}\npaths: []\n",
        "openapi: 3.0.3\ninfo: {title: x, version: '1'}\npaths: {items: {}}\n",
        "openapi: 3.0.3\ninfo: {title: x, version: '1'}\npaths: {'/x': {get: {}}}\n",
    ],
)
def test_openapi_validator_rejects_invalid_shapes(document):
    with pytest.raises((ValueError, TypeError)):
        main._validate_openapi(document)


def test_openapi_duplicate_routes_and_request_response_metadata():
    generated = main.openapi_yaml(
        {
            "endpoints": [
                {
                    "method": "POST",
                    "path": "/items/{item_id}",
                    "handler": "create_item",
                    "source": {"file": "api/routes.py", "line": 12},
                    "parameter_details": [
                        {
                            "name": "item_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        },
                        {
                            "name": "token",
                            "in": "header",
                            "required": False,
                            "schema": {"type": "string"},
                        },
                    ],
                    "request_body": {
                        "required": True,
                        "schema": {"type": "object"},
                    },
                    "response_model": "bool",
                },
                {
                    "method": "POST",
                    "path": "/items/{item_id}",
                    "handler": "alternate",
                    "source": {"file": "api/other.py", "line": 22},
                },
            ]
        }
    )
    operation = yaml.safe_load(generated)["paths"]["/items/{item_id}"]["post"]
    assert operation["requestBody"]["required"] is True
    assert operation["parameters"][1]["name"] == "token"
    assert operation["responses"]["default"]["content"]["application/json"][
        "schema"
    ] == {"type": "boolean"}
    assert len(operation["x-static-analysis"]["sources"]) == 2
    assert "Route ambiguë" in operation["description"]


def _completed_project(db):
    uploaded = main.store_zip(
        "generated.zip",
        _zip(
            [
                (
                    "main.py",
                    'from fastapi import FastAPI\napp=FastAPI()\n@app.get("/x")\ndef endpoint(): return 1\n',
                )
            ]
        ),
        db,
    )
    pid = uploaded["id"]
    job = main.analyze(pid, BackgroundTasks(), db)
    main.run_analysis(job["analysis_id"], pid)
    db.expire_all()
    return pid


def test_generate_uses_llm_and_keeps_deterministic_output_on_bad_reply(
    monkeypatch,
):
    from app.models import Document

    class GoodProvider:
        def complete(self, prompt):
            assert "main.py" in prompt
            return json.dumps(
                {
                    "description": "The endpoint returns a scalar.",
                    "facts": ["A GET route is declared."],
                    "uncertainties": ["Runtime behavior was not executed."],
                }
            )

    class BadProvider:
        def complete(self, prompt):
            return "not-json"

    db = SessionLocal()
    pid = None
    try:
        pid = _completed_project(db)
        monkeypatch.setattr("app.agents.orchestrator.get_provider", GoodProvider)
        monkeypatch.setattr(main, "LLM_PROVIDER", "ollama")
        result = main.generate(pid, db)
        assert result["provider"] == "ollama"
        module = next(
            item
            for item in db.query(Document).filter_by(project_id=pid)
            if item.path == "modules/main.py.md"
        )
        assert "The endpoint returns a scalar." in module.content
        assert "Runtime behavior was not executed." in module.content

        monkeypatch.setattr("app.agents.orchestrator.get_provider", BadProvider)
        failed = main.generate(pid, db)
        assert failed["provider"] == "deterministic"
        assert any("Explication IA indisponible" in w for w in failed["warnings"])
        assert "Fournisseur IA" not in failed["warnings"][0]
    finally:
        if pid:
            db.query(Analysis).filter_by(project_id=pid).delete()
            db.commit()
            main.delete_project(pid, db)
        db.close()


def test_generate_catches_provider_factory_failure(monkeypatch):
    db = SessionLocal()
    pid = None
    try:
        pid = _completed_project(db)

        def unavailable():
            raise RuntimeError("provider setup failed")

        monkeypatch.setattr("app.agents.orchestrator.get_provider", unavailable)
        result = main.generate(pid, db)
        assert result["provider"] == "deterministic"
        assert result["warnings"] == [
            "Fournisseur IA indisponible; génération déterministe conservée (RuntimeError)."
        ]
    finally:
        if pid:
            db.query(Analysis).filter_by(project_id=pid).delete()
            db.commit()
            main.delete_project(pid, db)
        db.close()


def test_generate_removes_unmodified_stale_documents_and_blocks_unsafe_paths(
    tmp_path,
):
    from app.config import DOCS
    from app.models import Document

    db = SessionLocal()
    pid = None
    try:
        pid = _completed_project(db)
        main.generate(pid, db)
        stale = Document(
            id="stale-doc-edge",
            project_id=pid,
            path="docs/removed.md",
            title="removed.md",
            content="old generated content\n",
        )
        db.add(stale)
        db.commit()
        stale_file = DOCS / pid / "docs" / "removed.md"
        stale_file.parent.mkdir(parents=True, exist_ok=True)
        stale_file.write_text(stale.content, encoding="utf-8")
        main.generate(pid, db)
        assert not stale_file.exists()
        assert db.get(Document, stale.id) is None

        unsafe = Document(
            id="unsafe-doc-edge",
            project_id=pid,
            path="../escape.md",
            title="escape.md",
            content="unsafe",
        )
        db.add(unsafe)
        db.commit()
        with pytest.raises(HTTPException) as error:
            main.generate(pid, db)
        assert error.value.status_code == 400
    finally:
        if pid:
            db.query(Analysis).filter_by(project_id=pid).delete()
            db.commit()
            main.delete_project(pid, db)
        db.close()


def test_apply_validates_ids_manual_edits_and_traversal(tmp_path):
    from app.config import DOCS
    from app.models import Document

    db = SessionLocal()
    pid = None
    try:
        pid = main.store_zip("apply.zip", _zip([("main.py", "x=1")]), db)["id"]
        _expect_status(
            lambda: main.apply(
                pid, ApplyDocumentsRequest(document_ids=["missing"]), db
            ),
            404,
        )
        document = Document(
            id="apply-doc-edge",
            project_id=pid,
            path="README.md",
            title="README.md",
            content="# Expected\n",
        )
        db.add(document)
        db.commit()
        assert main.apply(
            pid, ApplyDocumentsRequest(document_ids=[document.id, document.id]), db
        )["count"] == 1
        output = DOCS / pid / "README.md"
        assert output.read_text(encoding="utf-8") == document.content
        output.write_text("manual\n", encoding="utf-8")
        _expect_status(
            lambda: main.apply(
                pid, ApplyDocumentsRequest(document_ids=[document.id]), db
            ),
            409,
        )
        output.unlink()
        document.path = "../outside.md"
        db.commit()
        _expect_status(
            lambda: main.apply(
                pid, ApplyDocumentsRequest(document_ids=[document.id]), db
            ),
            400,
        )
    finally:
        if pid:
            main.delete_project(pid, db)
        db.close()


def test_generation_preview_and_restore_reconcile_files_and_reject_edits(tmp_path):
    from app.config import DOCS
    from app.models import Document, Generation, GenerationDocument

    db = SessionLocal()
    pid = None
    try:
        pid = main.store_zip("restore.zip", _zip([("main.py", "x=1")]), db)["id"]
        root = DOCS / pid
        root.mkdir(parents=True, exist_ok=True)
        old = Generation(id="restore-old", project_id=pid, provider="deterministic")
        db.add(old)
        db.add(GenerationDocument(
            id="restore-old-readme", generation_id=old.id, path="README.md",
            title="README.md", content="# Old snapshot\n",
        ))
        db.commit()
        preview = main.generation_preview(pid, old.id, db)
        assert preview["documents"][0]["content"] == "# Old snapshot\n"
        current = Document(
            id="restore-current", project_id=pid, path="obsolete.md",
            title="obsolete.md", content="agent content\n",
        )
        db.add(current)
        db.commit()
        obsolete = root / current.path
        obsolete.write_text(current.content, encoding="utf-8")
        result = main.restore_generation(pid, old.id, db)
        assert result["count"] == 1
        assert not obsolete.exists()
        restored = db.query(Document).filter_by(project_id=pid).one()
        assert restored.path == "README.md"
        assert (root / "README.md").read_text(encoding="utf-8") == "# Old snapshot\n"

        (root / "README.md").write_text("manual edit\n", encoding="utf-8")
        _expect_status(lambda: main.restore_generation(pid, old.id, db), 409)
    finally:
        if pid:
            db.query(Analysis).filter_by(project_id=pid).delete()
            db.commit()
            main.delete_project(pid, db)
        db.close()


def test_generation_preview_and_restore_reject_empty_and_unsafe_snapshots():
    from app.models import Generation, GenerationDocument

    db = SessionLocal()
    pid = None
    try:
        pid = main.store_zip("bad-restore.zip", _zip([("main.py", "x=1")]), db)["id"]
        empty = Generation(id="restore-empty", project_id=pid, provider="test")
        db.add(empty)
        unsafe = Generation(id="restore-unsafe", project_id=pid, provider="test")
        db.add(unsafe)
        db.add(GenerationDocument(
            id="restore-unsafe-doc", generation_id=unsafe.id, path="../escape.md",
            title="escape.md", content="unsafe",
        ))
        db.commit()
        _expect_status(lambda: main.generation_preview(pid, empty.id, db), 409)
        _expect_status(lambda: main.restore_generation(pid, empty.id, db), 409)
        _expect_status(lambda: main.restore_generation(pid, unsafe.id, db), 400)
    finally:
        if pid:
            db.query(Analysis).filter_by(project_id=pid).delete()
            db.commit()
            main.delete_project(pid, db)
        db.close()


def test_compare_reports_file_symbol_route_and_documentation_changes():
    from app.models import ChangeRecord, Document, Project

    db = SessionLocal()
    pid = "compare-edge-project"
    try:
        db.add(Project(id=pid, name="compare", root_path="/tmp/compare"))
        old = Analysis(
            id="compare-old", project_id=pid, status="completed", progress=100,
            created_at=datetime(2025, 1, 1, tzinfo=UTC),
            snapshot={
                "files": [{"path": "api.py", "sha256": "old"}, {"path": "gone.py", "sha256": "gone"}],
                "symbols": [
                    {"source": {"file": "api.py"}, "name": "change", "kind": "function", "signature": "change(x)"},
                    {"source": {"file": "api.py"}, "name": "removed", "kind": "function", "signature": "removed()"},
                ],
                "endpoints": [
                    {"method": "GET", "path": "/old", "source": {"file": "api.py"}, "parameters": []},
                    {"method": "GET", "path": "/gone", "source": {"file": "api.py"}, "parameters": []},
                ],
            },
        )
        new = Analysis(
            id="compare-new", project_id=pid, status="completed", progress=100,
            created_at=datetime(2025, 1, 2, tzinfo=UTC),
            snapshot={
                "files": [{"path": "api.py", "sha256": "new"}, {"path": "added.py", "sha256": "added"}],
                "symbols": [
                    {"source": {"file": "api.py"}, "name": "change", "kind": "function", "signature": "change(x, y=1)"},
                    {"source": {"file": "api.py"}, "name": "added", "kind": "function", "signature": "added()"},
                ],
                "endpoints": [
                    {"method": "GET", "path": "/new", "source": {"file": "api.py"}, "parameters": ["q"]},
                    {"method": "GET", "path": "/old", "source": {"file": "api.py"}, "parameters": ["id"]},
                ],
            },
        )
        readme = Document(
            id="compare-readme", project_id=pid, path="README.md", title="README.md",
            content="Removed symbol removed() remains documented.",
        )
        db.add_all([old, new, readme])
        db.commit()
        result = main.compare(pid, db)
        kinds = {item["type"] for item in result["changes"]}
        assert kinds >= {
            "added", "removed", "modified", "symbol_added", "symbol_removed",
            "signature_changed", "endpoint_added", "endpoint_removed",
            "endpoint_parameters_changed", "outdated_document", "undocumented_endpoint",
        }
        assert db.query(ChangeRecord).filter_by(project_id=pid).count() > 0
        again = main.compare(pid, db)
        assert {item["id"] for item in again["changes"]} == {
            item["id"] for item in result["changes"]
        }
    finally:
        db.query(ChangeRecord).filter_by(project_id=pid).delete()
        db.query(Document).filter_by(project_id=pid).delete()
        db.query(Analysis).filter_by(project_id=pid).delete()
        db.query(main.Project).filter_by(id=pid).delete()
        db.commit()
        db.close()
