from __future__ import annotations

import io
import time
import zipfile

from app.main import app
from fastapi.testclient import TestClient


def test_e2e_import_analyze_generate_agents_trace_and_download():
    source = io.BytesIO()
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr(
            "main.py",
            'from fastapi import FastAPI\napp=FastAPI()\n'
            '@app.get("/e2e")\ndef e2e(): return {"ok": True}\n',
        )

    with TestClient(app) as client:
        upload = client.post(
            "/api/projects/upload",
            files={"file": ("e2e.zip", source.getvalue(), "application/zip")},
        )
        assert upload.status_code == 200
        project_id = upload.json()["id"]
        try:
            queued = client.post(f"/api/projects/{project_id}/analyze")
            assert queued.status_code == 202
            analysis_id = queued.json()["analysis_id"]
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                result = client.get(f"/api/analyses/{analysis_id}")
                assert result.status_code == 200
                if result.json()["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.1)
            assert result.json()["status"] == "completed"
            assert any(
                endpoint["path"] == "/e2e"
                for endpoint in result.json()["result"]["endpoints"]
            )

            generated = client.post(f"/api/projects/{project_id}/generate")
            assert generated.status_code == 200
            workflow = client.post(f"/api/projects/{project_id}/agents/run")
            assert workflow.status_code == 200
            run = workflow.json()
            assert run["status"] == "completed"
            assert run["verification"]["score"] == 100
            assert run["trace"]
            stored = client.get(
                f"/api/projects/{project_id}/agents/runs/{run['id']}"
            )
            assert stored.status_code == 200
            assert stored.json()["trace"]

            downloaded = client.get(f"/api/projects/{project_id}/download")
            assert downloaded.status_code == 200
            with zipfile.ZipFile(io.BytesIO(downloaded.content)) as bundle:
                assert "README.md" in bundle.namelist()
        finally:
            deleted = client.delete(f"/api/projects/{project_id}")
            assert deleted.status_code == 200
