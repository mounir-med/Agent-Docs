from pathlib import Path

from app.scanner import scan

FIXTURE = Path(__file__).parents[1] / "fixtures" / "demo_project"


def test_scanner_extracts_python_symbols_routes_and_hashes():
    result = scan(FIXTURE)
    assert "Python" in result["languages"]
    assert any(
        s["name"] == "Greeter" and s["kind"] == "class" for s in result["symbols"]
    )
    assert any(s["name"] == "greet" for s in result["symbols"])
    assert any(s["name"] == "say" and s["kind"] == "method" for s in result["symbols"])
    assert any(
        s["name"] == "formatName" and s["source"]["file"] == "service.ts"
        for s in result["symbols"]
    )
    assert any(
        e["path"] == "/hello/{name}" and e["method"] == "GET"
        for e in result["endpoints"]
    )
    assert all(len(f["sha256"]) == 64 for f in result["files"])


def test_scanner_extracts_symbols_from_additional_tree_sitter_languages(tmp_path):
    samples = {
        "Demo.java": "class Demo { public int run(String name) { return 1; } }",
        "Demo.cs": "class Demo { public int Run(string name) { return 1; } }",
        "main.go": "package main\nfunc Run(name string) int { return 1 }\n\ntype Store struct {}\n",
        "lib.rs": "pub struct Store;\npub fn run(name: String) -> i32 { 1 }",
        "demo.rb": "class Demo\n def run(name)\n  1\n end\nend",
    }
    for name, source in samples.items():
        (tmp_path / name).write_text(source, encoding="utf-8")

    result = scan(tmp_path)

    symbols_by_file = {}
    for symbol in result["symbols"]:
        symbols_by_file.setdefault(symbol["source"]["file"], []).append(symbol)
    assert any(item["name"] == "run" for item in symbols_by_file["Demo.java"])
    assert any(item["name"] == "Run" for item in symbols_by_file["Demo.cs"])
    assert any(item["name"] == "Run" for item in symbols_by_file["main.go"])
    assert any(item["name"] == "Store" for item in symbols_by_file["main.go"])
    assert any(item["name"] == "run" for item in symbols_by_file["lib.rs"])
    assert any(item["name"] == "run" for item in symbols_by_file["demo.rb"])


def test_scanner_reuses_unchanged_files_and_reports_incremental_counts(
    tmp_path, monkeypatch
):
    from app import scanner

    (tmp_path / "stable.py").write_text("def stable(): return 1\n", encoding="utf-8")
    (tmp_path / "changed.py").write_text("def old(): return 1\n", encoding="utf-8")
    (tmp_path / "removed.py").write_text("def gone(): return 1\n", encoding="utf-8")
    previous = scan(tmp_path)
    (tmp_path / "changed.py").write_text("def newer(): return 2\n", encoding="utf-8")
    (tmp_path / "removed.py").unlink()
    (tmp_path / "added.py").write_text("def added(): return 3\n", encoding="utf-8")
    parsed_files = []
    original = scanner._python

    def count_parse(path, *args):
        parsed_files.append(path)
        return original(path, *args)

    monkeypatch.setattr(scanner, "_python", count_parse)
    updated = scan(tmp_path, previous_snapshot=previous)

    assert updated["incremental"] == {
        "enabled": True,
        "reused_files": 1,
        "reanalyzed_files": 2,
        "removed_files": 1,
    }
    assert parsed_files == ["added.py", "changed.py"]
    assert {item["name"] for item in updated["symbols"]} == {"stable", "newer", "added"}


def test_scanner_excludes_secret_files(tmp_path):
    (tmp_path / ".env").write_text("TOKEN=secret")
    (tmp_path / "ok.py").write_text("def ok(): return True")
    result = scan(tmp_path)
    assert all(f["path"] != ".env" for f in result["files"])
    assert any("sensible" in w for w in result["warnings"])


def test_scanner_identifies_markup_styles_and_sql(tmp_path):
    (tmp_path / "index.html").write_text("<main>Hello</main>")
    (tmp_path / "styles.css").write_text("main { display: grid; }")
    (tmp_path / "schema.sql").write_text("CREATE TABLE users (id INTEGER);")

    result = scan(tmp_path)

    assert result["languages"] == {"HTML": 1, "CSS": 1, "SQL": 1}
    assert "index.html" in result["entry_points"]


def test_scanner_records_import_references_and_package_scripts(tmp_path):
    (tmp_path / "app.py").write_text("from pathlib import Path\n")
    (tmp_path / "index.ts").write_text("import { run } from './service';\n")
    (tmp_path / "package.json").write_text(
        '{"scripts":{"dev":"vite --host","build":"tsc && vite build"},"dependencies":{"react":"18"}}'
    )

    result = scan(tmp_path)

    assert {item["target"] for item in result["imports"]} >= {"pathlib", "./service"}
    assert result["scripts"]["build"] == "tsc && vite build"
    assert "Node.js" in result["frameworks"]
    assert all(item["confidence"] in {"high", "medium"} for item in result["imports"])


def test_scanner_resolves_local_imports_and_reports_unresolved_references(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("")
    (tmp_path / "pkg" / "service.py").write_text("def run(): pass\n")
    (tmp_path / "main.py").write_text(
        "from pkg import service\nfrom .missing import absent\n"
    )
    (tmp_path / "index.ts").write_text("import { run } from './service';\n")
    (tmp_path / "service.ts").write_text("export function run() {}\n")

    result = scan(tmp_path)

    edges = result["dependency_graph"]["edges"]
    assert any(edge["resolved"] == "pkg/__init__.py" for edge in edges)
    assert any(edge["resolved"] == "service.ts" for edge in edges)
    assert any(edge["resolution"] == "unresolved" for edge in edges)


def test_scanner_bounds_inventory_by_depth_and_file_count(tmp_path, monkeypatch):
    from app import scanner

    monkeypatch.setattr(scanner, "MAX_SCAN_FILES", 2)
    monkeypatch.setattr(scanner, "MAX_SCAN_DEPTH", 1)
    for name in ("a.py", "b.py", "c.py"):
        (tmp_path / name).write_text("def item(): pass\n")
    (tmp_path / "too-deep").mkdir()
    (tmp_path / "too-deep" / "ignored.py").write_text("def ignored(): pass\n")

    result = scan(tmp_path)

    assert len(result["files"]) == 2
    assert any("Limite d'inventaire" in warning for warning in result["warnings"])


def test_scanner_skips_and_warns_on_excessive_depth(tmp_path, monkeypatch):
    from app import scanner

    monkeypatch.setattr(scanner, "MAX_SCAN_DEPTH", 1)
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "ignored.py").write_text("def ignored(): pass\n")

    result = scan(tmp_path)

    assert not result["files"]
    assert any("Limite de profondeur" in warning for warning in result["warnings"])


def test_dependency_graph_reports_cycles_without_recursion_overflow():
    from app.scanner import _resolve_dependencies

    count = 1200
    files = [{"path": f"module_{index}.ts"} for index in range(count)]
    imports = [
        {
            "source": f"module_{index}.ts",
            "target": f"./module_{(index + 1) % count}",
            "kind": "javascript_import_reference",
            "confidence": "medium",
        }
        for index in range(count)
    ]

    graph = _resolve_dependencies(files, imports)

    assert len(graph["edges"]) == count
    assert len(graph["cycles"]) == 1
    assert len(graph["cycles"][0]) == count + 1


def test_scanner_keeps_going_after_python_syntax_errors(tmp_path):
    (tmp_path / "broken.py").write_text("def unfinished(:\n")
    (tmp_path / "good.py").write_text("def healthy(): return True\n")

    result = scan(tmp_path)

    assert any(item["name"] == "healthy" for item in result["symbols"])
    assert any("broken.py" in warning for warning in result["warnings"])


def test_scanner_detects_express_and_laravel_route_patterns(tmp_path):
    (tmp_path / "routes.js").write_text(
        "router.get('/users/:id', (req, res) => res.send(req.params.id));"
    )
    (tmp_path / "routes.php").write_text(
        "Route::post('/users', [UserController::class, 'store']);"
    )

    result = scan(tmp_path)

    assert any(
        endpoint["method"] == "GET" and endpoint["path"] == "/users/:id"
        for endpoint in result["endpoints"]
    )
    assert any(
        endpoint["method"] == "POST" and endpoint["path"] == "/users"
        for endpoint in result["endpoints"]
    )


def test_scanner_detects_django_urlpatterns_without_inventing_http_methods(tmp_path):
    (tmp_path / "urls.py").write_text(
        "from django.urls import path as route_path\n"
        "from .views import detail\n"
        "urlpatterns = [route_path('items/<int:item_id>/', detail)]\n",
        encoding="utf-8",
    )
    result = scan(tmp_path)
    endpoint = next(
        item for item in result["endpoints"] if item["path"].startswith("items")
    )

    assert endpoint["method"] == "ANY"
    assert endpoint["handler"] == "detail"
    assert endpoint["confidence"] == "medium"
    assert any("méthodes HTTP" in warning for warning in result["warnings"])


def test_fastapi_route_metadata_includes_parameter_body_and_declared_status(tmp_path):
    (tmp_path / "api.py").write_text(
        "from fastapi import FastAPI, Body, Header\n"
        "app = FastAPI()\n"
        "@app.post('/items/{item_id}', status_code=201)\n"
        "def create(item_id: int, search: str | None = None, token: str = Header(...), payload: dict = Body(...)) -> int:\n"
        "    return item_id\n",
        encoding="utf-8",
    )

    result = scan(tmp_path)
    endpoint = result["endpoints"][0]
    parameters = {item["name"]: item for item in endpoint["parameter_details"]}

    assert parameters["item_id"]["in"] == "path"
    assert parameters["item_id"]["schema"] == {"type": "integer"}
    assert (
        parameters["search"]["in"] == "query" and not parameters["search"]["required"]
    )
    assert parameters["token"]["in"] == "header" and parameters["token"]["required"]
    assert endpoint["request_body"]["required"]
    assert endpoint["declared_status_code"] == 201
    assert endpoint["response_model"] == "int"

    import yaml
    from app.main import openapi_yaml
    operation = yaml.safe_load(openapi_yaml(result, "Fixture"))["paths"][
        "/items/{item_id}"
    ]["post"]
    assert {item["in"] for item in operation["parameters"]} == {
        "path",
        "query",
        "header",
    }
    assert operation["requestBody"]["required"]
    assert operation["responses"]["201"]["content"]["application/json"]["schema"] == {
        "type": "integer"
    }


def test_scanner_handles_invalid_manifests_bundles_and_fallback_languages(tmp_path):
    (tmp_path / "package.json").write_text("{invalid", encoding="utf-8")
    (tmp_path / "composer.json").write_text("{invalid", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("# comment\n-e .\nFastAPI>=0.1\n", encoding="utf-8")
    (tmp_path / "bundle.min.js").write_text("function misleading() {}", encoding="utf-8")
    (tmp_path / "regular.js").write_text("export function visible() {}", encoding="utf-8")
    (tmp_path / "unknown.zzz").write_text("unrecognized contents", encoding="utf-8")
    (tmp_path / "huge.js").write_text(
        "\n".join("// " + "x" * 4400 for _ in range(30)), encoding="utf-8"
    )

    result = scan(tmp_path)

    assert "FastAPI" in result["frameworks"]
    assert any("Configuration de dépendances illisible" in item for item in result["warnings"])
    assert any("bundle JavaScript minifié" in item for item in result["warnings"])
    assert any("Tree-sitter" in item for item in result["warnings"])
    assert not any(item["name"] == "misleading" for item in result["symbols"])


def test_scanner_reuses_cached_symbols_and_reports_removed_dependencies(tmp_path):
    (tmp_path / "service.py").write_text("from . import gone\ndef keep(x, *args, key=None, **kwargs): pass\n", encoding="utf-8")
    initial = scan(tmp_path)
    (tmp_path / "service.py").unlink()
    (tmp_path / "new.py").write_text("value = 1\n", encoding="utf-8")
    result = scan(tmp_path, previous_snapshot=initial)
    assert result["incremental"]["removed_files"] == 1
    assert result["incremental"]["reanalyzed_files"] == 1
    assert not any(symbol["name"] == "keep" for symbol in result["symbols"])


def test_scanner_detects_dependency_cycles_and_unsupported_project_shapes(tmp_path):
    from app.scanner import _endpoint_metadata, _python_signature

    (tmp_path / "one.py").write_text("from two import run\n", encoding="utf-8")
    (tmp_path / "two.py").write_text("from one import run\n", encoding="utf-8")
    result = scan(tmp_path)
    assert result["dependency_graph"]["cycles"]
    assert result["dependency_graph"]["edges"]

    import ast

    function = ast.parse("def f(a, /, b=1, *args, c, **kwargs) -> str: pass").body[0]
    signature = _python_signature(function)
    assert "*args" in signature and "**kwargs" in signature and "-> str" in signature
    endpoint = ast.parse("def f(request, value: object): pass").body[0]
    metadata = _endpoint_metadata(endpoint, "/", ast.parse("@app.get('/')\ndef f(): pass").body[0].decorator_list[0])
    assert metadata["response_model"] is None
    assert metadata["request_body"]["required"] is True


def test_scanner_framework_and_package_parsing_fallbacks(tmp_path):
    from app.scanner import _detect_frameworks

    frameworks, dependencies, warnings = set(), set(), []
    _detect_frameworks("package.json", '{"dependencies":null,"devDependencies":{"vite":"1"}}', frameworks, dependencies, warnings)
    assert "Node.js" in frameworks
    _detect_frameworks("main.php", "<?php use Illuminate\\Http\\Request;", frameworks, dependencies, warnings)
    assert "Laravel" in frameworks
    _detect_frameworks("pyproject.toml", "[project]\ndependencies = ['fastapi>=1']", frameworks, dependencies, warnings)
    assert any("fastapi" in dep.lower() for dep in dependencies)

def test_tree_sitter_skips_large_bundles_before_native_parse():
    from app.scanner import _tree_sitter_symbols

    # The guard must run before importing/calling the native parser.
    assert _tree_sitter_symbols("bundle.js", "x" * (129 * 1024), []) is False


def test_scanner_does_not_follow_file_symlinks(tmp_path):
    outside = tmp_path.parent / "outside-secret.py"
    outside.write_text("def should_not_be_scanned(): pass")
    try:
        (tmp_path / "linked.py").symlink_to(outside)
    except OSError as exc:
        import pytest

        pytest.skip(f"Symlinks unavailable: {exc}")

    result = scan(tmp_path)

    assert result["files"] == []


def test_framework_detection_ignores_prose_and_reads_real_dependencies(tmp_path):
    (tmp_path / "package.json").write_text(
        '{"dependencies":{"next":"14","react":"18"},"devDependencies":{"tailwindcss":"3"}}'
    )
    (tmp_path / "util.ts").write_text(
        'const note = "an expression, not the express framework; reactive too";\n'
    )

    frameworks = scan(tmp_path)["frameworks"]

    assert {"Next.js", "React", "Tailwind CSS", "Node.js"} <= set(frameworks)
    assert "Express" not in frameworks


def test_framework_detection_uses_real_imports(tmp_path):
    (tmp_path / "server.js").write_text("const express = require('express');\n")
    (tmp_path / "api.py").write_text("from fastapi import FastAPI\n")
    (tmp_path / "notes.py").write_text("# flask is mentioned only in this comment\n")

    frameworks = scan(tmp_path)["frameworks"]

    assert "Express" in frameworks and "FastAPI" in frameworks
    assert "Flask" not in frameworks


def test_python_relative_imports_climb_the_right_number_of_levels(tmp_path):
    package = tmp_path / "pkg" / "sub"
    package.mkdir(parents=True)
    (tmp_path / "pkg" / "__init__.py").write_text("")
    (tmp_path / "pkg" / "util.py").write_text("def helper(): ...\n")
    (package / "__init__.py").write_text("")
    (package / "sibling.py").write_text("X = 1\n")
    (package / "mod.py").write_text(
        "from ..util import helper\nfrom .sibling import X\n"
    )

    graph = {
        (edge["source"], edge["target"]): edge["resolved"]
        for edge in scan(tmp_path)["dependency_graph"]["edges"]
    }

    assert graph[("pkg/sub/mod.py", "..util")] == "pkg/util.py"
    assert graph[("pkg/sub/mod.py", ".sibling")] == "pkg/sub/sibling.py"


def test_python_relative_import_above_project_root_does_not_crash(tmp_path):
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "x.py").write_text("from ..config import VALUE\n")
    (tmp_path / "agents" / "y.py").write_text("from ...far import VALUE\n")

    edges = scan(tmp_path)["dependency_graph"]["edges"]

    assert all(edge["resolved"] is None for edge in edges)
    assert {edge["resolution"] for edge in edges} == {"unresolved"}


def test_scanner_handles_arbitrary_python_source(tmp_path):
    from app.scanner import scan
    from hypothesis import given, settings
    from hypothesis import strategies as st

    @settings(max_examples=40, deadline=None)
    @given(st.text(max_size=500))
    def check(source):
        (tmp_path / "generated.py").write_text(source, encoding="utf-8")
        result = scan(tmp_path)
        assert isinstance(result, dict)
        assert isinstance(result.get("files"), list)

    check()



def test_scanner_applies_prefixes_from_included_fastapi_routers(tmp_path):
    from app.scanner import scan

    (tmp_path / "routers").mkdir()
    (tmp_path / "routers" / "users.py").write_text(
        'from fastapi import APIRouter\n'
        'users = APIRouter(prefix="/v1/users")\n'
        '@users.get("/{user_id}")\n'
        'def get_user(user_id: int): return {"id": user_id}\n',
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text(
        'from fastapi import FastAPI\n'
        'from routers.users import users\n'
        'app = FastAPI()\n'
        'app.include_router(users)\n',
        encoding="utf-8",
    )

    snapshot = scan(tmp_path)

    assert [(route["method"], route["path"]) for route in snapshot["endpoints"]] == [
        ("GET", "/v1/users/{user_id}")
    ]
