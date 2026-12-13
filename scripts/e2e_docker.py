"""Run a complete upload, scan, documentation and workflow cycle against Compose."""
from __future__ import annotations

import io
import json
import time
import zipfile

import httpx

BASE_URL = "http://localhost:8080"


def main() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=10) as client:
        health = client.get("/api/health")
        health.raise_for_status()
        if client.get("/").status_code != 200:
            raise AssertionError("Frontend root did not return HTTP 200")

        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr(
                "main.py",
                'from fastapi import FastAPI\napp = FastAPI()\n'
                '@app.get("/health-check")\ndef health_check(): return {"ok": True}\n',
            )
        uploaded = client.post(
            "/api/projects/upload",
            files={"file": ("docker-e2e.zip", archive.getvalue(), "application/zip")},
        )
        uploaded.raise_for_status()
        project_id = uploaded.json()["id"]
        try:
            analysis = client.post(f"/api/projects/{project_id}/analyze")
            analysis.raise_for_status()
            analysis_id = analysis.json()["analysis_id"]
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                result = client.get(f"/api/analyses/{analysis_id}")
                result.raise_for_status()
                if result.json()["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.25)
            if result.json()["status"] != "completed":
                raise AssertionError(f"Analysis failed or timed out: {result.text}")

            generated = client.post(f"/api/projects/{project_id}/generate")
            generated.raise_for_status()
            workflow = client.post(f"/api/projects/{project_id}/agents/run")
            workflow.raise_for_status()
            workflow_data = workflow.json()
            if not workflow_data.get("trace") or workflow_data.get("verification") is None:
                raise AssertionError("Workflow did not return score and trace")
            download = client.get(f"/api/projects/{project_id}/download")
            download.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(download.content)) as bundle:
                names = bundle.namelist()
                if "README.md" not in names:
                    raise AssertionError("Documentation archive does not contain README.md")

            print(
                json.dumps(
                    {
                        "health_status": health.status_code,
                        "frontend_status": 200,
                        "project_id": project_id,
                        "analysis_status": result.json()["status"],
                        "documents_generated": generated.json().get("generated"),
                        "workflow_status": workflow_data["status"],
                        "verification_score": workflow_data["verification"]["score"],
                        "trace_events": len(workflow_data["trace"]),
                        "download_status": download.status_code,
                        "download_bytes": len(download.content),
                        "downloaded_files": len(names),
                    },
                    ensure_ascii=False,
                )
            )
            print(f"PROJECT_ID={project_id}")
        except Exception:
            client.delete(f"/api/projects/{project_id}")
            raise


if __name__ == "__main__":
    main()
