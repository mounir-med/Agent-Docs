import zipfile

import pytest
from app.cli import (
    _check_documents,
    _fingerprint,
    _run_watch,
    _scan_project,
    _write_documents,
    run,
)


def test_cli_generates_checks_and_exports_docs(tmp_path, capsys):
    project = tmp_path / "demo"
    project.mkdir()
    (project / "app.py").write_text(
        'from fastapi import FastAPI\napp = FastAPI()\n@app.get("/health")\ndef health(): return {"ok": True}\n',
        encoding="utf-8",
    )
    output = tmp_path / "docs"
    exported = tmp_path / "docs.zip"

    assert run(["scan", str(project)]) == 0
    assert run(["generate", str(project), "--output", str(output)]) == 0
    assert run(["check", str(project), "--docs", str(output)]) == 0
    assert run(["export", "--docs", str(output), "--output", str(exported)]) == 0
    with zipfile.ZipFile(exported) as archive:
        assert "README.md" in archive.namelist()
        assert "openapi.yaml" in archive.namelist()

    (project / "app.py").write_text("def changed(): pass\n", encoding="utf-8")
    assert run(["check", str(project), "--docs", str(output)]) == 1
    captured = capsys.readouterr()
    assert "obsolète" in captured.err


def test_cli_refuses_to_overwrite_generated_files_without_force(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main(): pass\n", encoding="utf-8")
    output = tmp_path / "output"

    assert run(["generate", str(project), "--output", str(output)]) == 0
    assert run(["generate", str(project), "--output", str(output)]) == 2


def test_cli_watch_output_is_excluded_from_source_inventory(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main(): pass\n", encoding="utf-8")
    output = project / ".ada-docs"

    assert run(["generate", str(project), "--output", str(output)]) == 0
    assert run(["generate", str(project), "--output", str(output), "--force"]) == 0

    readme = (output / "README.md").read_text(encoding="utf-8")
    assert ".ada-docs/README.md" not in readme


def test_cli_reports_invalid_project_and_output_paths(tmp_path, capsys):
    missing = tmp_path / "missing"
    assert run(["scan", str(missing)]) == 2
    assert "n'est pas un dossier" in capsys.readouterr().err

    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main(): return 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="distinct"):
        _scan_project(project.resolve(), project)

    output_file = tmp_path / "output-file"
    output_file.write_text("occupied", encoding="utf-8")
    with pytest.raises(ValueError, match="est un fichier"):
        _write_documents(output_file, {"README.md": "# Test\n"}, force=False)
    with pytest.raises(ValueError, match="hors du dossier"):
        _write_documents(tmp_path / "safe", {"../escape.md": "bad"}, force=True)


def test_cli_check_reports_missing_broken_and_outside_links(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "README.md").write_text(
        "[broken](missing.md) [outside](../../outside.md)\n", encoding="utf-8"
    )
    issues = _check_documents(
        docs,
        {
            "README.md": "expected content\n",
            "missing.md": "not present\n",
        },
    )
    assert any("modifié" in issue for issue in issues)
    assert any("Document manquant" in issue for issue in issues)
    assert any("Lien cassé" in issue for issue in issues)
    assert any("Lien hors" in issue for issue in issues)


@pytest.mark.parametrize("interval,debounce", [(0, 0), (1, -1)])
def test_cli_watch_rejects_invalid_timing(tmp_path, interval, debounce):
    with pytest.raises(ValueError, match="--interval"):
        _run_watch(tmp_path, tmp_path / "docs", interval, debounce)


def test_cli_watch_stops_cleanly_on_keyboard_interrupt(tmp_path, monkeypatch, capsys):
    from app import cli

    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main(): return 1\n", encoding="utf-8")
    def interrupt(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", interrupt)
    assert _run_watch(project, tmp_path / "docs", 0.1, 0) == 0
    assert "Surveillance arrêtée" in capsys.readouterr().out


def test_cli_watch_regenerates_after_source_change(tmp_path, monkeypatch, capsys):
    from app import cli

    project = tmp_path / "project"
    project.mkdir()
    source = project / "main.py"
    source.write_text("def before(): return 1\n", encoding="utf-8")
    output = project / ".docs"
    sleeps = 0

    def tick(_):
        nonlocal sleeps
        sleeps += 1
        if sleeps == 1:
            source.write_text("def after(): return 2\n", encoding="utf-8")
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", tick)
    monkeypatch.setattr(cli.time, "monotonic", iter([1.0, 2.0]).__next__)
    assert _run_watch(project, output, 0.1, 0) == 0
    readme = (output / "README.md").read_text(encoding="utf-8")
    assert "main.py" in readme
    assert "Documentation actualisée" in capsys.readouterr().out


def test_cli_fingerprint_ignores_output_inside_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main(): return 1\n", encoding="utf-8")
    output = project / ".docs"
    output.mkdir()
    (output / "stale.md").write_text("stale", encoding="utf-8")
    fingerprint = _fingerprint(project, output)
    assert [path for path, _ in fingerprint] == ["main.py"]


def test_cli_check_reports_invalid_openapi(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "openapi.yaml").write_text("not: [valid", encoding="utf-8")
    issues = _check_documents(
        docs,
        {"openapi.yaml": "not: [valid"},
    )
    assert len(issues) == 1
    assert issues[0].startswith("OpenAPI invalide :")
