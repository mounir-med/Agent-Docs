"""Évaluation reproductible du scanner et du workflow ADA."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.multiagent import run_workflow
from app.scanner import scan

CASES = ROOT / "data/tests/cases.json"

def evaluate(output_path: Path | None = None) -> dict:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    expected_routes: set[tuple[str, str]] = set()
    found_routes: set[tuple[str, str]] = set()
    symbol_expected = symbol_found = 0
    framework_expected: set[str] = set()
    framework_found: set[str] = set()
    documents_expected = documents_present = 0
    verifier_scores: list[float] = []
    durations: list[float] = []
    workflows = successes = 0
    measured = []
    for case in cases:
        if case.get("regression_mutation"):
            continue
        path = ROOT / case["project"]
        if not path.is_dir() and case.get("workflow_expected") != "failed":
            continue
        start = time.perf_counter()
        snapshot = scan(path)
        elapsed = (time.perf_counter() - start) * 1000
        durations.append(elapsed)
        expected = {tuple(route.split(" ", 1)) for route in case.get("expected_routes", [])}
        actual = {(e["method"], e["path"]) for e in snapshot.get("endpoints", [])}
        expected_routes |= expected
        found_routes |= actual
        symbols = {s.get("name") for s in snapshot.get("symbols", [])}
        targets = set(case.get("expected_symbols", []))
        symbol_expected += len(targets)
        symbol_found += len(targets & symbols)
        expected_frameworks = set(case.get("expected_frameworks", []))
        actual_frameworks = set(snapshot.get("frameworks", []))
        framework_expected |= expected_frameworks
        framework_found |= actual_frameworks
        workflow_status = "not_run"
        score = None
        if case.get("workflow_expected") in {"completed", "degraded", "failed"}:
            workflows += 1
            try:
                report, state = run_workflow(path, path.name)
                workflow_status = report.status
                score = (report.verification or {}).get("score")
                expected_docs = set(case.get("expected_documents", []))
                present_docs = expected_docs & set(state.documents or {})
                documents_expected += len(expected_docs)
                documents_present += len(present_docs)
                if report.status == case["workflow_expected"]:
                    successes += 1
            except Exception as exc:  # noqa: BLE001 - record every workflow failure as a measured row
                workflow_status = f"exception:{type(exc).__name__}"
        if score is not None:
            verifier_scores.append(float(score))
        measured.append({"id": case["id"], "routes_expected": sorted(expected), "routes_found": sorted(actual), "symbols_expected": len(targets), "symbols_found": len(targets & symbols), "frameworks_expected": sorted(expected_frameworks), "frameworks_found": sorted(actual_frameworks), "verification_score": score, "workflow": workflow_status, "analysis_ms": round(elapsed, 3), "warnings": snapshot.get("warnings", [])})
    tp = len(expected_routes & found_routes)
    precision = tp / len(found_routes) if found_routes else (1.0 if not expected_routes else 0.0)
    recall = tp / len(expected_routes) if expected_routes else 1.0
    archive_run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "evaluate_archive_contracts.py")],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    archive_metrics = json.loads(archive_run.stdout)
    expected_archive_ids = {
        case["id"] for case in cases if case["id"].startswith("edge_")
    }
    actual_archive_ids = {item["id"] for item in archive_metrics["details"]}
    if actual_archive_ids != expected_archive_ids:
        raise AssertionError(
            f"Contrats d'archives incomplets : {actual_archive_ids} != {expected_archive_ids}"
        )
    measured.extend(
        {
            "id": item["id"],
            "routes_expected": [],
            "routes_found": [],
            "symbols_expected": 0,
            "symbols_found": 0,
            "frameworks_expected": [],
            "frameworks_found": [],
            "verification_score": None,
            "workflow": "archive_accepted" if item["status"] == 200 else "archive_rejected",
            "analysis_ms": None,
            "warnings": [],
        }
        for item in archive_metrics["details"]
    )
    source_cases_measured = len(measured) - archive_metrics["cases_measured"]
    regression_run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "backend/tests/test_api.py",
            "-q",
            "-k",
            "test_real_before_after_regressions",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    regression_cases = [case for case in cases if case.get("regression_mutation")]
    if len(regression_cases) != 4 or "4 passed" not in regression_run.stdout:
        raise AssertionError(
            "Les quatre tests de régression avant/après ne se sont pas tous exécutés"
        )
    measured.extend(
        {
            "id": case["id"],
            "regression_mutation": case["regression_mutation"],
            "regression_expected": case["regression_expected"],
            "workflow": "regression_verified",
        }
        for case in regression_cases
    )
    metrics = {"cases_total": len(cases), "cases_measured": len(measured), "source_cases_measured": source_cases_measured, "archive_cases_measured": archive_metrics["cases_measured"], "regression_cases_measured": len(regression_cases), "regression_test_output": regression_run.stdout.strip(), "archive_details": archive_metrics["details"], "routes_precision": precision, "routes_recall": recall, "symbols_fraction": symbol_found / symbol_expected if symbol_expected else None, "frameworks_fraction": len(framework_expected & framework_found) / len(framework_expected) if framework_expected else None, "frameworks_expected": sorted(framework_expected), "frameworks_found": sorted(framework_found), "verifier_score_mean": sum(verifier_scores) / len(verifier_scores) if verifier_scores else None, "analysis_ms_mean": sum(durations) / len(durations) if durations else None, "required_documents_fraction": documents_present / documents_expected if documents_expected else None, "workflow_success_rate": successes / workflows if workflows else None, "workflow_cases": workflows, "details": measured}
    (output_path or ROOT / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Indicateur | Valeur")
    for key in ("cases_total", "cases_measured", "source_cases_measured", "archive_cases_measured", "regression_cases_measured", "routes_precision", "routes_recall", "symbols_fraction", "frameworks_fraction", "required_documents_fraction", "verifier_score_mean", "analysis_ms_mean", "workflow_success_rate"):
        print(f"{key} | {metrics[key]}")
    return metrics

if __name__ == "__main__":
    evaluate()
