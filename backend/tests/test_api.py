import io
import stat
import zipfile
from pathlib import Path

import pytest
import yaml
from app.database import Base, SessionLocal, engine
from app.main import (
    analysis,
    analyze,
    apply,
    compare,
    dashboard,
    documentation,
    download,
    generate,
    health,
    history,
    openapi_yaml,
    process_next_queued_analysis,
    recover_interrupted_analyses,
    restore_generation,
    run_analysis,
    store_zip,
    update_change,
)
from app.schemas import ApplyDocumentsRequest, UpdateChangeRequest
from fastapi import HTTPException
from starlette.background import BackgroundTasks

Base.metadata.create_all(engine)


def make_zip(
    path="sample.py",
    content='from fastapi import FastAPI\napp=FastAPI()\n@app.get("/ping")\ndef ping(): return {"ok": True}\n',
):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(path, content)
    return data.getvalue()


def test_health():
    assert health()["status"] == "ok"


def test_dashboard_returns_persisted_real_metrics():
    db = SessionLocal()
    try:
        result = dashboard(db)
        assert result["project_count"] >= 0
        assert result["analysis_count"] >= 0
        assert result["document_count"] >= 0
        assert isinstance(result["recent_analyses"], list)
        assert isinstance(result["active_analyses"], list)
        assert "freshness_basis" in result
    finally:
        db.close()


def test_config_rejects_out_of_bounds_resource_limits(monkeypatch):
    from app.config import _bounded_int

    monkeypatch.setenv("ADA_TEST_LIMIT", "0")
    with pytest.raises(ValueError, match="compris entre"):
        _bounded_int("ADA_TEST_LIMIT", 5, 1, 10)
    monkeypatch.setenv("ADA_TEST_LIMIT", "pas-un-entier")
    with pytest.raises(ValueError, match="entier"):
        _bounded_int("ADA_TEST_LIMIT", 5, 1, 10)


def test_zip_upload_traversal_rejected():
    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as error:
            store_zip("unsafe.zip", make_zip("../escape.txt", "bad"), db)
        assert error.value.status_code == 400
    finally:
        db.close()


def test_zip_upload_rejects_absolute_and_special_file_paths():
    db = SessionLocal()
    try:
        for path in ("/absolute.txt", "C:/outside.txt"):
            with pytest.raises(HTTPException) as error:
                store_zip("unsafe.zip", make_zip(path, "bad"), db)
            assert error.value.status_code == 400

        data = io.BytesIO()
        link = zipfile.ZipInfo("link.py")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr(link, "../../outside.py")
        with pytest.raises(HTTPException) as error:
            store_zip("symlink.zip", data.getvalue(), db)
        assert error.value.status_code == 400
        with pytest.raises(HTTPException) as error:
            store_zip("malformed.zip", b"not a zip archive", db)
        assert error.value.status_code == 400
    finally:
        db.close()


def test_openapi_includes_proven_path_parameters_and_conservative_responses():
    import yaml

    document = yaml.safe_load(
        openapi_yaml(
            {
                "endpoints": [
                    {
                        "method": "GET",
                        "path": "/people/{person_id}",
                        "handler": "get_person",
                        "source": {"file": "api.py", "line": 12},
                        "parameters": ["person_id"],
                    }
                ]
            }
        )
    )
    operation = document["paths"]["/people/{person_id}"]["get"]
    assert operation["parameters"] == [
        {
            "name": "person_id",
            "in": "path",
            "required": True,
            "schema": {"type": "string"},
            "description": "Type non déterminé par l'analyse statique.",
        }
    ]
    assert "default" in operation["responses"]


def test_openapi_keeps_unknown_framework_methods_as_vendor_extension():
    import yaml

    document = yaml.safe_load(
        openapi_yaml(
            {
                "endpoints": [
                    {
                        "method": "ANY",
                        "path": "items/<int:item_id>/",
                        "handler": "detail",
                        "source": {"file": "urls.py", "line": 3},
                        "parameters": [],
                    }
                ]
            }
        )
    )
    assert document["paths"] == {}
    route = document["x-static-analysis-unrepresented-routes"][0]
    assert route["path"] == "items/{item_id}/"
    assert "pas déductible" in route["reason"]


def test_import_analyze_generate_and_download():
    db = SessionLocal()
    try:
        uploaded = store_zip("sample.zip", make_zip(), db)
        pid = uploaded["id"]
        queued = analyze(pid, BackgroundTasks(), db)
        aid = queued["analysis_id"]
        duplicate = analyze(pid, BackgroundTasks(), db)
        assert duplicate["analysis_id"] == aid and duplicate["reused"] is True
        run_analysis(aid, pid)
        db.expire_all()
        assert analysis(aid, db)["status"] == "completed"
        assert generate(pid, db)["generated"] >= 3
        history_result = history(pid, db)
        assert history_result["analyses"][0]["status"] == "completed"
        assert history_result["generations"][0]["provider"] == "deterministic"
        docs = documentation(pid, db)
        assert any(document["path"] == "README.md" for document in docs)
        generated_paths = {document["path"] for document in docs}
        assert {
            "docs/architecture.md",
            "docs/api.md",
            "docs/dependencies.md",
            "docs/configuration.md",
            "docs/analysis-report.md",
            "docs/modules.md",
        } <= generated_paths
        applied = apply(
            pid,
            ApplyDocumentsRequest(document_ids=[document["id"] for document in docs]),
            db,
        )
        assert applied["count"] == len(docs)
        openapi = yaml.safe_load(
            next(
                document["content"]
                for document in docs
                if document["path"] == "openapi.yaml"
            )
        )
        assert openapi["openapi"] == "3.0.3" and "/ping" in openapi["paths"]
        from app.models import Project

        project = db.get(Project, pid)
        source = Path(project.root_path) / "sample.py"
        source.write_text(
            source.read_text(encoding="utf-8")
            + '\n@app.post("/pong")\ndef pong(): return {"ok": True}\n',
            encoding="utf-8",
        )
        second = analyze(pid, BackgroundTasks(), db)
        run_analysis(second["analysis_id"], pid)
        db.expire_all()
        comparison = compare(pid, db)
        changes = comparison["changes"]
        assert any(change["type"] == "modified" for change in changes)
        assert any(change["type"] == "endpoint_added" for change in changes)
        assert any(change["type"] == "undocumented_endpoint" for change in changes)
        endpoint_change = next(
            change for change in changes if change["type"] == "endpoint_added"
        )
        assert (
            endpoint_change["id"]
            and endpoint_change["proposal"]
            and endpoint_change["evidence"]
        )
        updated_change = update_change(
            pid,
            endpoint_change["id"],
            UpdateChangeRequest(status="à examiner"),
            db,
        )
        assert updated_change["status"] == "à examiner"
        repeated = compare(pid, db)["changes"]
        repeated_endpoint = next(
            change for change in repeated if change["id"] == endpoint_change["id"]
        )
        assert repeated_endpoint["status"] == "à examiner"
        first_generation = history(pid, db)["generations"][-1]["id"]
        generate(pid, db)
        restored = restore_generation(pid, first_generation, db)
        assert restored["restored_from"] == first_generation
        restored_docs = documentation(pid, db)
        restored_openapi = next(
            document["content"]
            for document in restored_docs
            if document["path"] == "openapi.yaml"
        )
        assert "/ping" in restored_openapi and "/pong" not in restored_openapi
        assert history(pid, db)["generations"][0]["provider"].startswith("restore:")
        assert str(download(pid, db).path).endswith(".zip")
    finally:
        if "pid" in locals():
            from app.models import Project

            project = db.get(Project, pid)
            if project:
                import shutil

                from app.config import DOCS

                shutil.rmtree(project.root_path, ignore_errors=True)
                shutil.rmtree(DOCS / pid, ignore_errors=True)
                (DOCS / f"{pid}.zip").unlink(missing_ok=True)
                db.delete(project)
                db.commit()
        db.close()


def test_restore_refuses_documents_modified_manually(tmp_path):
    from app.config import DOCS
    from app.models import Document, Generation, GenerationDocument, Project

    db = SessionLocal()
    pid = None
    try:
        pid = store_zip("manual.zip", make_zip(), db)["id"]
        generation = Generation(
            id="manual-restore-test", project_id=pid, provider="deterministic"
        )
        db.add(generation)
        db.add(
            GenerationDocument(
                id="manual-snapshot",
                generation_id=generation.id,
                path="README.md",
                title="README.md",
                content="# Expected\n",
            )
        )
        current = Document(
            id="manual-current",
            project_id=pid,
            path="README.md",
            title="README.md",
            content="# Database version\n",
        )
        db.add(current)
        db.commit()
        output = DOCS / pid
        output.mkdir(parents=True, exist_ok=True)
        (output / "README.md").write_text("# Manual edit\n", encoding="utf-8")

        with pytest.raises(HTTPException) as error:
            restore_generation(pid, generation.id, db)

        assert error.value.status_code == 409
        assert "modifié manuellement" in error.value.detail
    finally:
        if pid:
            from app.config import DOCS
            from app.models import Project

            project = db.get(Project, pid)
            if project:
                import shutil

                shutil.rmtree(project.root_path, ignore_errors=True)
                shutil.rmtree(DOCS / pid, ignore_errors=True)
                db.delete(project)
                db.commit()
        db.close()


def test_generation_preserves_manually_edited_output(tmp_path):
    from app.config import DOCS
    from app.models import Project

    db = SessionLocal()
    pid = None
    try:
        pid = store_zip("edited-output.zip", make_zip(), db)["id"]
        job = analyze(pid, BackgroundTasks(), db)
        run_analysis(job["analysis_id"], pid)
        generate(pid, db)
        project = db.get(Project, pid)
        source_path = Path(project.root_path) / "sample.py"
        source_before = source_path.read_bytes()
        readme = DOCS / pid / "README.md"
        readme.write_text("manual content\n", encoding="utf-8")

        with pytest.raises(HTTPException) as error:
            generate(pid, db)

        assert error.value.status_code == 409
        assert readme.read_text(encoding="utf-8") == "manual content\n"
        assert source_path.read_bytes() == source_before
    finally:
        if pid:
            project = db.get(Project, pid)
            if project:
                import shutil

                shutil.rmtree(project.root_path, ignore_errors=True)
                shutil.rmtree(DOCS / pid, ignore_errors=True)
                (DOCS / f"{pid}.zip").unlink(missing_ok=True)
                db.delete(project)
                db.commit()
        db.close()


def test_startup_recovery_requeues_interrupted_jobs_for_worker():
    from app.models import Analysis, Project

    db = SessionLocal()
    pid = None
    try:
        uploaded = store_zip("interrupted.zip", make_zip(), db)
        pid = uploaded["id"]
        job = Analysis(
            id="interrupted-test-job",
            project_id=pid,
            status="running",
            progress=10,
            snapshot={},
        )
        db.add(job)
        db.commit()

        assert recover_interrupted_analyses(db) >= 1
        assert job.status == "queued"
        assert job.progress == 0
        assert job.error is None
        assert process_next_queued_analysis() is True
        db.refresh(job)
        assert job.status == "completed"
        assert job.snapshot["files"]
    finally:
        if pid:
            project = db.get(Project, pid)
            if project:
                import shutil

                shutil.rmtree(project.root_path, ignore_errors=True)
                db.delete(project)
                db.commit()
        db.close()


def test_zip_traversal_property_is_rejected():
    from hypothesis import given
    from hypothesis import strategies as st

    @given(
        st.text(
            alphabet=st.characters(blacklist_categories=("Cs",)),
            min_size=1,
            max_size=30,
        )
    )
    def check(name):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr(f"../{name}.txt", "payload")
        db = SessionLocal()
        try:
            with pytest.raises(HTTPException) as error:
                store_zip("generated.zip", data.getvalue(), db)
            assert error.value.status_code == 400
        finally:
            db.close()

    check()


@pytest.mark.parametrize(
    ("before_files", "after_files", "expected_file_changes", "expected_endpoint_change"),
    [
        (
            {"main.py": 'from fastapi import FastAPI\napp=FastAPI()\n@app.get("/one")\ndef one(): return 1\n'},
            {"main.py": 'from fastapi import FastAPI\napp=FastAPI()\n@app.get("/one")\ndef one(): return 1\n@app.get("/two")\ndef two(): return 2\n'},
            {"modified"}, "endpoint_added",
        ),
        (
            {"main.py": 'from fastapi import FastAPI\napp=FastAPI()\n@app.get("/old")\ndef old(): return 1\n'},
            {"main.py": 'from fastapi import FastAPI\napp=FastAPI()\n'},
            {"modified"}, "endpoint_removed",
        ),
        (
            {"old.py": 'def retained(): return 1\n'},
            {"renamed.py": 'def retained(): return 1\n'},
            {"added", "removed"}, None,
        ),
        (
            {"main.py": 'def run(): return 1\n', "requirements.txt": "fastapi\n"},
            {"main.py": 'def run(): return 1\n', "requirements.txt": "flask\n"},
            {"modified"}, None,
        ),
    ],
    ids=["route-added", "route-removed", "file-renamed", "dependency-changed"],
)
def test_real_before_after_regressions(
    before_files, after_files, expected_file_changes, expected_endpoint_change
):
    from app.config import DOCS
    from app.models import Project

    db = SessionLocal()
    pid = None
    try:
        pid = store_zip("regression.zip", make_zip(), db)["id"]
        project = db.get(Project, pid)
        root = Path(project.root_path)
        for name in list(root.iterdir()):
            if name.is_file():
                name.unlink()
        for name, content in before_files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        first = analyze(pid, BackgroundTasks(), db)
        run_analysis(first["analysis_id"], pid)
        db.expire_all()
        generate(pid, db)

        for name in list(root.rglob("*")):
            if name.is_file():
                name.unlink()
        for directory in sorted((path for path in root.rglob("*") if path.is_dir()), reverse=True):
            directory.rmdir()
        for name, content in after_files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        second = analyze(pid, BackgroundTasks(), db)
        run_analysis(second["analysis_id"], pid)
        db.expire_all()
        result = compare(pid, db)
        changes = result["changes"]
        assert {change["type"] for change in changes if change.get("file")} & {"added", "removed", "modified"} == expected_file_changes
        endpoint_changes = [change for change in changes if change["type"].startswith("endpoint_")]
        if expected_endpoint_change:
            assert [change["type"] for change in endpoint_changes] == [expected_endpoint_change]
            if expected_endpoint_change == "endpoint_added":
                assert any(change["type"] == "undocumented_endpoint" for change in changes)
        else:
            assert endpoint_changes == []
    finally:
        if pid:
            project = db.get(Project, pid)
            if project:
                import shutil

                shutil.rmtree(project.root_path, ignore_errors=True)
                shutil.rmtree(DOCS / pid, ignore_errors=True)
                (DOCS / f"{pid}.zip").unlink(missing_ok=True)
                db.delete(project)
                db.commit()
        db.close()
