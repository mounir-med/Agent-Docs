import json
from pathlib import Path

from eval import evaluate


def test_eval_writes_measured_metrics(tmp_path, monkeypatch):
    import eval as module

    root = Path(__file__).resolve().parents[2]
    monkeypatch.setattr(module, "ROOT", root)
    monkeypatch.setattr(module, "CASES", root / "data/tests/cases.json")
    metrics_path = tmp_path / "metrics.json"
    metrics = evaluate(metrics_path)
    assert metrics["cases_total"] >= 20
    assert metrics["cases_measured"] == 27
    assert metrics["archive_cases_measured"] == 9
    assert metrics["regression_cases_measured"] == 4
    assert metrics["symbols_fraction"] == 1.0
    assert metrics["required_documents_fraction"] == 1.0
    assert json.loads(metrics_path.read_text(encoding="utf-8"))["cases_total"] >= 20
