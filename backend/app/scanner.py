import ast
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Literal, cast

from .schemas import AnalysisResult, Endpoint, Symbol

SKIP = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "vendor",
    ".venv",
    "venv",
    "__pycache__",
    ".next",
    "coverage",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".tox",
    ".idea",
    ".vscode",
}
SECRET = re.compile(
    r"(^|/)(\.env($|\.)|\.npmrc$|\.pypirc$|.*\.(pem|key|p12|pfx)$|id_rsa|credentials\.json|credentials$|secrets?($|\.))",
    re.IGNORECASE,
)
MAX_TREE_SITTER_BYTES = 128 * 1024
MAX_SCAN_FILES = 10_000
MAX_SCAN_DEPTH = 40
MAX_SCAN_DIRECTORIES = 20_000
EXT = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".php": "PHP",
    ".java": "Java",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".cs": "C#",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sql": "SQL",
}


def scan(
    root: Path,
    exclude_paths: tuple[str, ...] = (),
    previous_snapshot: dict | None = None,
) -> dict:
    root = root.resolve()
    files: list[dict[str, Any]] = []
    symbols: list[dict[str, Any]] = []
    endpoints: list[dict[str, Any]] = []
    languages: dict[str, int] = {}
    warnings: list[str] = []
    frameworks: set[str] = set()
    deps: set[str] = set()
    imports: list[dict[str, Any]] = []
    scripts: dict[str, Any] = {}
    entry: list[str] = []
    depth_limit_reported = False
    candidates: list[Path] = []
    visited_directories = 0
    stop_walk = False
    previous_files = {
        item["path"]: item
        for item in (previous_snapshot or {}).get("files", [])
        if isinstance(item, dict) and item.get("path")
    }
    cached_symbols: dict[str, list[dict[str, Any]]] = {}
    cached_endpoints: dict[str, list[dict[str, Any]]] = {}
    cached_imports: dict[str, list[dict[str, Any]]] = {}
    for symbol in (previous_snapshot or {}).get("symbols", []):
        cached_symbols.setdefault(symbol.get("source", {}).get("file"), []).append(
            symbol
        )
    for endpoint in (previous_snapshot or {}).get("endpoints", []):
        cached_endpoints.setdefault(endpoint.get("source", {}).get("file"), []).append(
            endpoint
        )
    for item in (previous_snapshot or {}).get("imports", []):
        cached_imports.setdefault(item.get("source"), []).append(item)
    reused_files = 0
    reanalyzed_files = 0
    for current, directory_names, file_names in os.walk(
        root, topdown=True, followlinks=False
    ):
        current_path = Path(current)
        relative_directory = current_path.relative_to(root).as_posix()
        depth = 0 if relative_directory == "." else len(Path(relative_directory).parts)
        visited_directories += 1
        if visited_directories > MAX_SCAN_DIRECTORIES:
            warnings.append(
                f"Limite d'inventaire atteinte : {MAX_SCAN_DIRECTORIES} répertoires visités au maximum."
            )
            break
        if depth >= MAX_SCAN_DEPTH:
            if (directory_names or file_names) and not depth_limit_reported:
                warnings.append(
                    f"Limite de profondeur atteinte : analyse plafonnée à {MAX_SCAN_DEPTH} niveaux."
                )
                depth_limit_reported = True
            directory_names[:] = []
            continue
        else:
            kept_directories = []
            for name in sorted(directory_names):
                directory = current_path / name
                relative = directory.relative_to(root).as_posix()
                if name in SKIP or directory.is_symlink():
                    continue
                if any(
                    relative == excluded or relative.startswith(excluded + "/")
                    for excluded in exclude_paths
                ):
                    continue
                kept_directories.append(name)
            directory_names[:] = kept_directories
        for name in sorted(file_names):
            path = current_path / name
            if path.is_symlink():
                continue
            rel = path.relative_to(root).as_posix()
            if any(
                rel == excluded or rel.startswith(excluded + "/")
                for excluded in exclude_paths
            ):
                continue
            if len(candidates) >= MAX_SCAN_FILES:
                warnings.append(
                    f"Limite d'inventaire atteinte : {MAX_SCAN_FILES} fichiers analysés au maximum."
                )
                stop_walk = True
                break
            candidates.append(path)
        if stop_walk:
            break

    for path in candidates:
        rel = path.relative_to(root).as_posix()
        if SECRET.search(rel):
            warnings.append(f"Fichier sensible ignoré : {rel}")
            continue
        try:
            size = path.stat().st_size
            if size > 2 * 1024 * 1024:
                warnings.append(f"Fichier volumineux ignoré : {rel}")
                continue
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            item = {
                "path": rel,
                "size": size,
                "sha256": digest,
                "language": EXT.get(path.suffix.lower()),
                "readable": True,
            }
            files.append(item)
            if path.suffix.lower() in EXT:
                languages[EXT[path.suffix.lower()]] = (
                    languages.get(EXT[path.suffix.lower()], 0) + 1
                )
            text = data.decode("utf-8", errors="replace")
            if path.name in {
                "index.html",
                "main.py",
                "app.py",
                "index.js",
                "index.ts",
                "server.js",
                "main.ts",
            }:
                entry.append(rel)
            _detect_frameworks(rel, text, frameworks, deps, warnings)
            if path.name == "package.json":
                try:
                    manifest = json.loads(text)
                    scripts.update(
                        {
                            str(name): value
                            for name, value in manifest.get("scripts", {}).items()
                            if isinstance(value, str)
                        }
                    )
                except (json.JSONDecodeError, AttributeError, TypeError):
                    pass  # _detect_frameworks records the manifest warning.
            previous_file = previous_files.get(rel)
            if previous_file and previous_file.get("sha256") == digest:
                symbols.extend(cached_symbols.get(rel, []))
                endpoints.extend(cached_endpoints.get(rel, []))
                imports.extend(cached_imports.get(rel, []))
                warnings.extend(
                    warning
                    for warning in (previous_snapshot or {}).get("warnings", [])
                    if warning.startswith(
                        (
                            f"{rel}:",
                            f"Syntaxe Python non analysée dans {rel} ",
                        )
                    )
                )
                reused_files += 1
                continue
            reanalyzed_files += 1
            if path.suffix == ".py":
                _python(rel, text, symbols, endpoints, deps, imports, warnings)
            elif path.suffix.lower() in {".js", ".jsx", ".ts", ".tsx", ".php"}:
                if _is_ignored_js_bundle(path.name, text):
                    warnings.append(
                        f"{rel}: bundle JavaScript minifié ou distribution Bootstrap ignoré "
                        "pour l'extraction des symboles afin d'éviter une documentation trompeuse."
                    )
                else:
                    _js_like(rel, text, symbols, endpoints, warnings, imports)
            elif path.suffix.lower() in {
                ".java",
                ".cs",
                ".go",
                ".rs",
                ".rb",
            } and not _tree_sitter_symbols(rel, text, symbols):
                warnings.append(
                    f"{rel}: inventaire du fichier effectué, mais l'extraction des symboles "
                    "n'est pas disponible (grammaire absente, syntaxe non reconnue ou limite de taille)."
                )
        except OSError as exc:
            warnings.append(f"Erreur de lecture {rel}: {exc}")
    for item in imports:
        if item.get("kind") == "python_import":
            dependency = item.get("target", "").lstrip(".").split(".", 1)[0]
            if dependency:
                deps.add(dependency)
    current_paths = {item["path"] for item in files}
    incremental = {
        "enabled": previous_snapshot is not None,
        "reused_files": reused_files,
        "reanalyzed_files": reanalyzed_files,
        "removed_files": len(set(previous_files) - current_paths),
    }
    dependency_graph = _resolve_dependencies(files, imports)
    _apply_fastapi_router_prefixes(root, files, endpoints)
    return AnalysisResult(
        languages=languages,
        frameworks=sorted(frameworks),
        dependencies=sorted(deps),
        entry_points=entry,
        files=files,
        symbols=cast(list[Symbol], symbols),
        endpoints=cast(list[Endpoint], endpoints),
        imports=imports,
        dependency_graph=dependency_graph,
        scripts=scripts,
        warnings=warnings,
        incremental=incremental,
    ).model_dump()


def _apply_fastapi_router_prefixes(
    root: Path, files: list[dict[str, Any]], endpoints: list[dict[str, Any]]
) -> None:
    """Apply APIRouter prefixes to endpoints from routers included by the app."""
    routers: dict[str, tuple[str, str]] = {}
    included: set[str] = set()
    for item in files:
        if not item.get("path", "").endswith(".py"):
            continue
        source_path = str(item["path"])
        try:
            tree = ast.parse((root / source_path).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name) and node.func.id == "APIRouter":
                variable = next(
                    (
                        target.id
                        for statement in tree.body
                        if isinstance(statement, ast.Assign)
                        and isinstance(statement.value, ast.Call)
                        and statement.value is node
                        for target in statement.targets
                        if isinstance(target, ast.Name)
                    ),
                    None,
                )
                prefix = next(
                    (
                        keyword.value.value
                        for keyword in node.keywords
                        if keyword.arg == "prefix"
                        and isinstance(keyword.value, ast.Constant)
                        and isinstance(keyword.value.value, str)
                    ),
                    "",
                )
                if variable and prefix:
                    routers[variable] = (source_path, prefix)
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "include_router"
                and node.args
                and isinstance(node.args[0], ast.Name)
            ):
                included.add(node.args[0].id)

    prefixes_by_file = {
        source: prefix
        for name, (source, prefix) in routers.items()
        if name in included
    }
    for endpoint in endpoints:
        endpoint_source = endpoint.get("source", {}).get("file")
        applied_prefix = prefixes_by_file.get(endpoint_source)
        if applied_prefix:
            endpoint["path"] = (
                f"{applied_prefix.rstrip('/')}/{endpoint['path'].lstrip('/')}"
            )


def _resolve_dependencies(files, imports):
    """Resolve static import references against inventoried source files."""
    known = {item["path"] for item in files}
    edges = []
    adjacency: dict[str, set[str]] = {}
    for item in imports:
        source, target = item.get("source", ""), item.get("target", "")
        resolved = None
        if item.get("kind") == "python_import":
            normalized = target.lstrip(".").replace(".", "/")
            if target.startswith("."):
                # One leading dot is the current package; each extra dot climbs
                # one directory. Climbing above the project root cannot resolve.
                parts = Path(source).parent.parts
                climb = len(target) - len(target.lstrip(".")) - 1
                if climb > len(parts):
                    normalized = None
                else:
                    base = Path(*parts[: len(parts) - climb])
                    normalized = (base / normalized).as_posix().strip(".")
            if normalized is None:
                candidates = []
            else:
                candidates = [normalized + ".py", normalized + "/__init__.py"]
            if not target.startswith("."):
                module_name = target.replace(".", "/")
                candidates += [module_name + ".py", module_name + "/__init__.py"]
            resolved = next(
                (candidate for candidate in candidates if candidate in known), None
            )
        elif target.startswith("."):
            base = (Path(source).parent / target).as_posix()
            candidates = [
                base,
                *(base + suffix for suffix in (".js", ".jsx", ".ts", ".tsx", ".php")),
                *(
                    base + "/index" + suffix
                    for suffix in (".js", ".jsx", ".ts", ".tsx")
                ),
            ]
            resolved = next(
                (candidate for candidate in candidates if candidate in known), None
            )
        resolution = (
            "internal"
            if resolved
            else ("external" if not target.startswith(".") else "unresolved")
        )
        edges.append(
            {
                "source": source,
                "target": target,
                "resolved": resolved,
                "resolution": resolution,
                "confidence": item.get("confidence", "medium"),
            }
        )
        if resolved:
            adjacency.setdefault(source, set()).add(resolved)

    cycles = []
    visited = set()
    for start in sorted(adjacency):
        if start in visited:
            continue
        active = {start: 0}
        path = [start]
        stack = [(start, iter(sorted(adjacency.get(start, ()))))]
        while stack:
            node, neighbors = stack[-1]
            try:
                neighbor = next(neighbors)
            except StopIteration:
                stack.pop()
                active.pop(node, None)
                path.pop()
                visited.add(node)
                continue
            if neighbor in active:
                cycle = path[active[neighbor] :] + [neighbor]
                body = cycle[:-1]
                first = min(range(len(body)), key=lambda index: body[index])
                canonical = tuple(body[first:] + body[:first] + [body[first]])
                if canonical not in cycles:
                    cycles.append(canonical)
            elif neighbor not in visited:
                active[neighbor] = len(path)
                path.append(neighbor)
                stack.append((neighbor, iter(sorted(adjacency.get(neighbor, ())))))
    return {"edges": edges, "cycles": [list(cycle) for cycle in cycles]}


def _is_ignored_js_bundle(filename: str, text: str) -> bool:
    """Detect minified files and Bootstrap distributions, not application modules."""
    if re.fullmatch(
        r"bootstrap(?:\.bundle|\.esm)?(?:\.min)?\.js", filename, re.IGNORECASE
    ):
        return True
    if re.search(r"(?:^|[.-])min(?:ified)?(?:\.|$)", filename, re.IGNORECASE):
        return True
    lines = text.splitlines()
    return (
        len(text) >= 20_000
        and len(lines) <= 20
        and max(map(len, lines), default=0) >= 2_000
    )


_FRAMEWORKS_BY_PACKAGE = {
    # Python
    "fastapi": "FastAPI",
    "flask": "Flask",
    "django": "Django",
    # JavaScript / TypeScript
    "next": "Next.js",
    "nuxt": "Nuxt",
    "react": "React",
    "vue": "Vue",
    "svelte": "Svelte",
    "@angular/core": "Angular",
    "express": "Express",
    "fastify": "Fastify",
    "@nestjs/core": "NestJS",
    "tailwindcss": "Tailwind CSS",
    "vite": "Vite",
    # PHP
    "laravel/framework": "Laravel",
    "symfony/framework-bundle": "Symfony",
}
_JS_IMPORT = re.compile(
    r"""(?:\bfrom\s*|\brequire\s*\(\s*|\bimport\s*\(?\s*)['"]([^'"]+)['"]"""
)
_PY_IMPORT = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_][\w]*)", re.MULTILINE)
_CODE_SUFFIXES_JS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte")


def _normalize_package(raw: str) -> str:
    """Keep the package name only: no version, extras or environment marker."""
    match = re.match(r"\s*([A-Za-z0-9_.@/-]+)", raw)
    return match.group(1).lower().replace("_", "-") if match else ""


def _js_package_root(target: str) -> str:
    if target.startswith((".", "/")):
        return ""
    parts = target.split("/")
    return "/".join(parts[:2]) if target.startswith("@") else parts[0]


def _frameworks_from_packages(names) -> set[str]:
    found = set()
    for name in names:
        framework = _FRAMEWORKS_BY_PACKAGE.get(_normalize_package(name))
        if framework:
            found.add(framework)
    return found


def _detect_frameworks(rel, text, frameworks, deps, warnings):
    """Detect frameworks from declared dependencies and real import statements.

    Free-text matching is deliberately avoided: words such as "expression" or
    "reactive" in prose or comments must not be reported as frameworks.
    """
    if rel.endswith("package.json"):
        frameworks.add("Node.js")
    if rel.endswith(
        ("requirements.txt", "pyproject.toml", "package.json", "composer.json")
    ):
        try:
            names: set[str] = set()
            if rel.endswith("package.json"):
                manifest = json.loads(text)
                for key in ("dependencies", "devDependencies"):
                    names.update((manifest.get(key) or {}).keys())
            elif rel.endswith("requirements.txt"):
                names.update(
                    _normalize_package(x.split(";")[0])
                    for x in text.splitlines()
                    if x.strip() and not x.lstrip().startswith(("#", "-"))
                )
            elif rel.endswith("composer.json"):
                names.update((json.loads(text).get("require") or {}).keys())
            elif "[project]" in text:
                block = text.split("[project]", 1)[1].split("\n[", 1)[0]
                m = re.search(r"dependencies\s*=\s*\[(.*?)\]", block, re.DOTALL)
                if m:
                    names.update(re.findall(r"['\"]([^'\"]+)['\"]", m.group(1)))
            names.discard("")
            deps.update(names)
            frameworks.update(_frameworks_from_packages(names))
        except (
            json.JSONDecodeError,
            UnicodeDecodeError,
            KeyError,
            TypeError,
            AttributeError,
        ):
            warnings.append(f"Configuration de dépendances illisible : {rel}")
    elif rel.endswith(".py"):
        frameworks.update(_frameworks_from_packages(_PY_IMPORT.findall(text)))
    elif rel.endswith(_CODE_SUFFIXES_JS):
        roots = {_js_package_root(t) for t in _JS_IMPORT.findall(text)}
        frameworks.update(_frameworks_from_packages(roots - {""}))
    elif rel.endswith(".php") and "Illuminate\\" in text:
        frameworks.add("Laravel")


def _python(rel, text, symbols, endpoints, deps, imports, warnings):
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        warnings.append(
            f"Syntaxe Python non analysée dans {rel} à la ligne {exc.lineno or '?'}"
        )
        return
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    django_route_names: set[str] = set()
    for import_node in ast.walk(tree):
        if isinstance(import_node, ast.ImportFrom) and import_node.module in {
            "django.urls",
            "django.conf.urls",
        }:
            django_route_names.update(
                alias.asname or alias.name
                for alias in import_node.names
                if alias.name in {"path", "re_path", "url"}
            )
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            params = [
                arg.arg
                for arg in (
                    list(node.args.posonlyargs)
                    + list(node.args.args)
                    + list(node.args.kwonlyargs)
                )
            ]
            if node.args.vararg:
                params.append(node.args.vararg.arg)
            if node.args.kwarg:
                params.append(node.args.kwarg.arg)
            signature = _python_signature(node)
            symbols.append(
                {
                    "name": node.name,
                    "kind": "method"
                    if isinstance(parents.get(node), ast.ClassDef)
                    else "function",
                    "signature": signature,
                    "docstring": ast.get_docstring(node) or "",
                    "source": {"file": rel, "line": node.lineno},
                    "confidence": "high",
                }
            )
            for deco in node.decorator_list:
                if (
                    isinstance(deco, ast.Call)
                    and isinstance(deco.func, ast.Attribute)
                    and deco.func.attr
                    in {"get", "post", "put", "delete", "patch", "options", "head"}
                ):
                    path = (
                        ast.literal_eval(deco.args[0])
                        if deco.args
                        and isinstance(deco.args[0], ast.Constant)
                        and isinstance(deco.args[0].value, str)
                        else ""
                    )
                    if path:
                        metadata = _endpoint_metadata(node, path, deco)
                        endpoints.append(
                            {
                                "method": deco.func.attr.upper(),
                                "path": path,
                                "handler": node.name,
                                "source": {"file": rel, "line": node.lineno},
                                "parameters": params,
                                **metadata,
                                "confidence": "high",
                            }
                        )
                elif (
                    isinstance(deco, ast.Call)
                    and isinstance(deco.func, ast.Attribute)
                    and deco.func.attr == "route"
                ):
                    path = (
                        ast.literal_eval(deco.args[0])
                        if deco.args
                        and isinstance(deco.args[0], ast.Constant)
                        and isinstance(deco.args[0].value, str)
                        else ""
                    )
                    methods = ["GET"]
                    for kw in deco.keywords:
                        if kw.arg == "methods" and isinstance(
                            kw.value, (ast.List, ast.Tuple)
                        ):
                            methods = [
                                e.value.upper()
                                for e in kw.value.elts
                                if isinstance(e, ast.Constant)
                                and isinstance(e.value, str)
                            ]
                    for method in methods:
                        if path:
                            metadata = _endpoint_metadata(node, path, deco)
                            endpoints.append(
                                {
                                    "method": method,
                                    "path": path,
                                    "handler": node.name,
                                    "source": {"file": rel, "line": node.lineno},
                                    "parameters": params,
                                    **metadata,
                                    "confidence": "high",
                                }
                            )
        elif isinstance(node, ast.ClassDef):
            symbols.append(
                {
                    "name": node.name,
                    "kind": "class",
                    "signature": node.name,
                    "docstring": ast.get_docstring(node) or "",
                    "source": {"file": rel, "line": node.lineno},
                    "confidence": "high",
                }
            )
        elif isinstance(node, ast.Import):
            deps.update(alias.name.split(".")[0] for alias in node.names)
            imports.extend(
                {
                    "source": rel,
                    "target": alias.name,
                    "kind": "python_import",
                    "confidence": "high",
                }
                for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                deps.add(node.module.split(".")[0])
            imports.append(
                {
                    "source": rel,
                    "target": "." * node.level + (node.module or ""),
                    "kind": "python_import",
                    "confidence": "high",
                }
            )
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in django_route_names
            and len(node.args) >= 2
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            continue
        endpoints.append(
            {
                "method": "ANY",
                "path": node.args[0].value,
                "handler": ast.unparse(node.args[1]),
                "source": {"file": rel, "line": node.lineno},
                "parameters": [],
                "confidence": "medium",
            }
        )
        warnings.append(
            f"{rel}:{node.lineno}: route Django détectée; les méthodes HTTP de la vue ne sont pas déductibles statiquement."
        )


def _python_signature(node):
    args = node.args
    pos = list(args.posonlyargs) + list(args.args)
    defaults = [None] * (len(pos) - len(args.defaults)) + list(args.defaults)
    parts = []
    for arg, default in zip(pos, defaults):
        value = arg.arg + (f": {ast.unparse(arg.annotation)}" if arg.annotation else "")
        if default is not None:
            value += f" = {ast.unparse(default)}"
        parts.append(value)
    if args.vararg:
        parts.append(
            "*"
            + args.vararg.arg
            + (
                f": {ast.unparse(args.vararg.annotation)}"
                if args.vararg.annotation
                else ""
            )
        )
    elif args.kwonlyargs:
        parts.append("*")
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        value = arg.arg + (f": {ast.unparse(arg.annotation)}" if arg.annotation else "")
        if default is not None:
            value += f" = {ast.unparse(default)}"
        parts.append(value)
    if args.kwarg:
        parts.append("**" + args.kwarg.arg)
    signature = f"{node.name}({', '.join(parts)})"
    if node.returns:
        signature += f" -> {ast.unparse(node.returns)}"
    return signature


def _endpoint_metadata(node, route_path, decorator):
    """Extract conservative FastAPI-style parameter and response hints from AST."""
    path_names = set(re.findall(r"\{([^{}]+)\}", route_path))
    positional = list(node.args.posonlyargs) + list(node.args.args)
    defaults = [None] * (len(positional) - len(node.args.defaults)) + list(
        node.args.defaults
    )
    arguments = list(zip(positional, defaults)) + list(
        zip(node.args.kwonlyargs, node.args.kw_defaults)
    )
    parameter_details = []
    request_body = None
    primitive_types = {
        "str": {"type": "string"},
        "int": {"type": "integer"},
        "float": {"type": "number"},
        "bool": {"type": "boolean"},
        "bytes": {"type": "string", "format": "binary"},
    }

    def primitive_schema(annotation):
        simplified = annotation.replace("typing.", "").strip()
        if simplified.startswith("Optional[") and simplified.endswith("]"):
            simplified = simplified[len("Optional[") : -1].strip()
        simplified = simplified.split("|", 1)[0].strip()
        return primitive_types.get(simplified, {})

    for argument, default in arguments:
        if argument.arg in {"self", "cls", "request", "response"}:
            continue
        annotation = ast.unparse(argument.annotation) if argument.annotation else ""
        default_name = ""
        required_default = False
        if isinstance(default, ast.Call):
            default_name = (
                default.func.id
                if isinstance(default.func, ast.Name)
                else default.func.attr
                if isinstance(default.func, ast.Attribute)
                else ""
            )
            required_default = any(
                isinstance(item, ast.Constant)
                and item.value is Ellipsis
                or isinstance(item, ast.Name)
                and item.id == "Ellipsis"
                for item in default.args
            )
        if default_name == "Depends":
            continue
        location = (
            "path"
            if argument.arg in path_names
            else {"Path": "path", "Query": "query", "Header": "header"}.get(
                default_name
            )
        )
        if location is None and primitive_schema(annotation):
            location = "query"
        if (
            location is None
            and not annotation
            and default_name not in {"Body", "Depends"}
        ):
            location = "query"
        if location:
            if location == "path":
                required = True
            else:
                required = default is None or required_default
            schema = primitive_schema(annotation)
            parameter_details.append(
                {
                    "name": argument.arg,
                    "in": location,
                    "required": required,
                    "schema": schema,
                    "description": f"Type extrait de l'annotation {annotation}."
                    if schema
                    else "Type partiel ou non déductible statiquement.",
                }
            )
            continue
        if default_name == "Body" or (
            annotation and not primitive_schema(annotation) and default_name != "Header"
        ):
            request_body = {
                "required": default is None or required_default,
                "schema": primitive_schema(annotation),
                "description": f"Corps de requête détecté pour le paramètre {argument.arg}; le schéma complet n'est pas reconstruit.",
            }

    status_code = None
    for keyword in decorator.keywords:
        if (
            keyword.arg == "status_code"
            and isinstance(keyword.value, ast.Constant)
            and isinstance(keyword.value.value, int)
        ):
            status_code = keyword.value.value
    response_model = None
    for keyword in decorator.keywords:
        if keyword.arg == "response_model":
            response_model = ast.unparse(keyword.value)
    if response_model is None and node.returns:
        return_annotation = ast.unparse(node.returns)
        if return_annotation in primitive_types:
            response_model = return_annotation
    return {
        "parameter_details": parameter_details,
        "request_body": request_body,
        "response_model": response_model,
        "declared_status_code": status_code,
    }


def _js_like(rel, text, symbols, endpoints, warnings, imports):
    parsed = _tree_sitter_symbols(rel, text, symbols)
    if not parsed:
        size = len(text.encode("utf-8"))
        reason = (
            f"fichier de {size} octets au-delà de la limite Tree-sitter"
            if size > MAX_TREE_SITTER_BYTES
            else "Tree-sitter indisponible ou syntaxe rejetée"
        )
        warnings.append(
            f"{rel}: {reason}; extraction JS/TS/PHP limitée à des motifs textuels."
        )
        for m in re.finditer(
            r"(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>",
            text,
        ):
            name = m.group(1) or m.group(3)
            args = m.group(2) or m.group(4) or ""
            symbols.append(
                {
                    "name": name,
                    "kind": "function",
                    "signature": f"{name}({args.strip()})",
                    "docstring": "",
                    "source": {"file": rel, "line": text.count("\n", 0, m.start()) + 1},
                    "confidence": "medium",
                }
            )
    for match in re.finditer(
        r"\bfrom\s*['\"]([^'\"]+)['\"]|\bimport\s*['\"]([^'\"]+)['\"]|\b(?:require|import)\s*\(\s*['\"]([^'\"]+)['\"]",
        text,
    ):
        target = next(group for group in match.groups() if group is not None)
        imports.append(
            {
                "source": rel,
                "target": target,
                "kind": "javascript_import_reference",
                "confidence": "medium",
            }
        )
    for m in re.finditer(
        r"(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*['\"]([^'\"]+)",
        text,
        re.IGNORECASE,
    ):
        endpoints.append(
            {
                "method": m.group(1).upper(),
                "path": m.group(2),
                "handler": "unresolved",
                "source": {"file": rel, "line": text.count("\n", 0, m.start()) + 1},
                "parameters": [],
                "confidence": "medium",
            }
        )
    for m in re.finditer(
        r"Route::(get|post|put|delete|patch)\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*(?:\[\s*([A-Za-z_]\w*)::class\s*,\s*['\"](\w+)['\"]\s*\]|([A-Za-z_]\w*)::class)",
        text,
        re.IGNORECASE,
    ):
        handler = (
            f"{m.group(3)}::{m.group(4)}"
            if m.group(3)
            else (m.group(5) or "unresolved")
        )
        endpoints.append(
            {
                "method": m.group(1).upper(),
                "path": m.group(2),
                "handler": handler,
                "source": {"file": rel, "line": text.count("\n", 0, m.start()) + 1},
                "parameters": [],
                "confidence": "medium",
            }
        )


def _tree_sitter_symbols(rel, text, symbols):
    # Keep native parsers away from unusually large third-party bundles. Some
    # grammar/runtime combinations can terminate the process on these inputs;
    # the caller already has a text-based fallback for symbol and route hints.
    if len(text.encode("utf-8")) > MAX_TREE_SITTER_BYTES:
        return False
    try:
        from tree_sitter_language_pack import get_parser

        language = cast(
            Literal[
                "javascript",
                "typescript",
                "tsx",
                "php",
                "java",
                "csharp",
                "go",
                "rust",
                "ruby",
            ],
            {
            ".js": "javascript",
            ".jsx": "javascript",
            ".ts": "typescript",
            ".tsx": "tsx",
            ".php": "php",
            ".java": "java",
            ".cs": "csharp",
            ".go": "go",
            ".rs": "rust",
            ".rb": "ruby",
            }[Path(rel).suffix.lower()],
        )
        root = get_parser(language).parse(text.encode("utf-8")).root_node
        if root.has_error:
            return False
        types = {
            "function_declaration": "function",
            "function_definition": "function",
            "function_item": "function",
            "method_definition": "method",
            "method_declaration": "method",
            "method": "method",
            "singleton_method": "method",
            "class_declaration": "class",
            "class_definition": "class",
            "struct_item": "struct",
            "trait_item": "interface",
            "interface_declaration": "interface",
            "enum_item": "enum",
            "enum_declaration": "enum",
            "module": "module",
            "class": "class",
        }
        stack = [root]
        while stack:
            node = stack.pop()
            kind = types.get(node.type)
            if kind:
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = text[name_node.start_byte : name_node.end_byte]
                    params = (
                        node.child_by_field_name("parameters")
                        or node.child_by_field_name("parameter_list")
                        or node.child_by_field_name("method_parameters")
                    )
                    signature = name + (
                        text[params.start_byte : params.end_byte] if params else ""
                    )
                    ret = (
                        node.child_by_field_name("return_type")
                        or node.child_by_field_name("returns")
                        or node.child_by_field_name("result")
                    )
                    if ret:
                        signature += " -> " + text[ret.start_byte : ret.end_byte]
                    symbols.append(
                        {
                            "name": name,
                            "kind": kind,
                            "signature": signature,
                            "docstring": "",
                            "source": {"file": rel, "line": node.start_point.row + 1},
                            "confidence": "high",
                        }
                    )
            if node.type == "type_spec":
                type_node = node.child_by_field_name("type")
                name_node = node.child_by_field_name("name")
                if (
                    type_node
                    and name_node
                    and type_node.type in {"struct_type", "interface_type"}
                ):
                    symbols.append(
                        {
                            "name": text[name_node.start_byte : name_node.end_byte],
                            "kind": "interface"
                            if type_node.type == "interface_type"
                            else "struct",
                            "signature": text[node.start_byte : node.end_byte].strip(),
                            "docstring": "",
                            "source": {"file": rel, "line": node.start_point.row + 1},
                            "confidence": "high",
                        }
                    )
            stack.extend(reversed(node.children))
        return True
    except (ImportError, KeyError, RuntimeError, ValueError, AttributeError, TypeError):
        return False
