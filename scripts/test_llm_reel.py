"""Exécute trois workflows Ollama réels puis vérifie le repli réseau."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.agents.ollama_provider import OllamaProvider
from app.config import OLLAMA_MODEL, OLLAMA_URL
from app.multiagent import agents as agents_module
from app.multiagent import run_workflow

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = [ROOT / "data/sample/fastapi", ROOT / "data/sample/flask", ROOT / "data/sample/express"]
TRACE = ROOT / "docs/traces"

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fallback-only", action="store_true")
    args = parser.parse_args()
    TRACE.mkdir(parents=True, exist_ok=True)
    unavailable = OllamaProvider("http://127.0.0.1:1", OLLAMA_MODEL)
    original_provider = agents_module.get_provider
    if args.fallback_only:
        agents_module.get_provider = lambda: unavailable
        report, state = run_workflow(PROJECTS[0], "fallback-check")
        result = {"provider": "unreachable local port", "status": report.status, "documents": sorted(state.documents or {}), "warnings": report.warnings}
        (TRACE / "llm_fallback.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        return 0 if state.documents and report.status in {"completed", "degraded"} else 1

    # Ollama is queried before any workflow so an unavailable local service is explicit.
    probe = OllamaProvider(OLLAMA_URL, OLLAMA_MODEL)
    events = []
    send = probe.complete
    def record(prompt: str) -> str:
        start = time.perf_counter()
        response = send(prompt)
        events.append({"latency_ms": round((time.perf_counter()-start)*1000, 3), "response": response, "json_valid": _valid_json(response)})
        return response
    probe.complete = record
    agents_module.get_provider = lambda: probe
    summary = []
    for project in PROJECTS:
        events.clear()
        start = time.perf_counter()
        report, state = run_workflow(project, project.name)
        payload = {"project": project.name, "model": OLLAMA_MODEL, "provider_url": OLLAMA_URL, "workflow_status": report.status, "workflow_latency_ms": round((time.perf_counter()-start)*1000,3), "valid_json": sum(e["json_valid"] for e in events), "responses": list(events), "documents": sorted(state.documents or {}), "warnings": report.warnings}
        out = TRACE / f"llm_{project.name}.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        summary.append({"project": project.name, "status": report.status, "calls": len(events), "json_valid": payload["valid_json"], "latency_ms": payload["workflow_latency_ms"]})
    agents_module.get_provider = lambda: unavailable
    fallback_report, fallback_state = run_workflow(PROJECTS[0], "fallback-check")
    fallback = {"provider": "unreachable local port", "status": fallback_report.status, "documents": sorted(fallback_state.documents or {}), "warnings": fallback_report.warnings}
    (TRACE / "llm_fallback.json").write_text(json.dumps(fallback, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    agents_module.get_provider = original_provider
    summary.append({"fallback": fallback})
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if all(item.get("status") in {"completed", "degraded"} for item in summary[:-1]) and fallback_state.documents else 1

def _valid_json(raw: str) -> bool:
    try:
        json.loads(raw)
        return True
    except (TypeError, ValueError):
        return False

if __name__ == "__main__":
    raise SystemExit(main())
