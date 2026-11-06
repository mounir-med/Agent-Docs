import zipfile

from app.cli import run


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
