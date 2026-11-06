"""The four specialised agents. The orchestrator is a separate component."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from ..agents.orchestrator import get_provider
from ..agents.prompts import module_prompt
from ..config import LLM_PROVIDER
from ..scanner import scan
from .base import Agent, AgentError, Outcome

HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD", "TRACE"}
MAX_LLM_MODULES = 15
ENDPOINT_REFERENCE = re.compile(r"`([A-Z]+) (/[^`\s]*)`")
SOURCE_REFERENCE = re.compile(r"\(([^()\s:]+\.[A-Za-z0-9]+):(\d+)\)")
API_DOCUMENTS = ("docs/api.md", "docs/api-dependencies.md")
REQUIRED_DOCUMENTS = (
    "README.md",
    "docs/architecture.md",
    "docs/api.md",
    "docs/modules.md",
    "docs/analysis-report.md",
)


# --------------------------------------------------------------------------
class AnalystAgent(Agent):
    name = "analyst"
    title = "Agent Analyste"
    responsibility = (
        "Analyse le code source et son architecture : inventaire, symboles, "
        "imports, cycles de dépendances."
    )
    produces = ("snapshot",)

    def run(self, state) -> Outcome:
        root = Path(state.root) if state.root else None
        if root is None or not root.is_dir():
            raise AgentError("Dossier du projet introuvable")
        snapshot = scan(
            root,
            exclude_paths=state.exclude_paths,
            previous_snapshot=state.previous_snapshot,
        )
        if not snapshot.get("files"):
            raise AgentError("Aucun fichier analysable dans le projet")
        state.snapshot = snapshot
        graph = snapshot.get("dependency_graph", {})
        edges = graph.get("edges", [])
        warnings = list(snapshot.get("warnings", []))[:10]
        return Outcome(
            summary={
                "files": len(snapshot["files"]),
                "symbols": len(snapshot.get("symbols", [])),
                "imports": len(snapshot.get("imports", [])),
                "endpoints": len(snapshot.get("endpoints", [])),
                "languages": snapshot.get("languages", {}),
                "frameworks": snapshot.get("frameworks", []),
                "cycles": len(graph.get("cycles", [])),
                "unresolved_imports": sum(
                    1 for edge in edges if edge.get("resolution") == "unresolved"
                ),
                "incremental": bool(snapshot.get("incremental", {}).get("enabled")),
            },
            warnings=warnings,
        )


# --------------------------------------------------------------------------
class ApiAgent(Agent):
    name = "api"
    title = "Agent API"
    responsibility = (
        "Identifie les endpoints, leurs paramètres et les modules dont "
        "dépend le fichier qui les définit."
    )
    consumes = ("snapshot",)
    produces = ("api_report",)
    critical = False

    def run(self, state) -> Outcome:
        snapshot = state.snapshot
        edges = snapshot.get("dependency_graph", {}).get("edges", [])
        internal: dict[str, set[str]] = {}
        external: dict[str, set[str]] = {}
        for edge in edges:
            source = edge.get("source", "")
            if edge.get("resolved"):
                internal.setdefault(source, set()).add(edge["resolved"])
            elif edge.get("resolution") == "external":
                external.setdefault(source, set()).add(edge.get("target", ""))

        endpoints = []
        for item in snapshot.get("endpoints", []):
            file = item["source"]["file"]
            endpoints.append(
                {
                    "method": item["method"],
                    "path": item["path"],
                    "handler": item["handler"],
                    "file": file,
                    "line": item["source"].get("line"),
                    "parameters": list(item.get("parameters", [])),
                    "confidence": item.get("confidence", "high"),
                    "depends_on": sorted(internal.get(file, ())),
                    "external_dependencies": sorted(external.get(file, ()))[:15],
                }
            )
        counts = Counter((e["method"], e["path"]) for e in endpoints)
        conflicts = [
            f"{method} {path} est défini {count} fois"
            for (method, path), count in sorted(counts.items())
            if count > 1
        ]
        warnings = [f"Conflit d'endpoint : {conflict}" for conflict in conflicts]
        unusual = sorted({e["method"] for e in endpoints} - HTTP_METHODS)
        if unusual:
            warnings.append(
                "Méthode HTTP non déductible pour certains endpoints : "
                + ", ".join(unusual)
            )

        openapi = {"generated": False, "valid": None, "error": None}
        if endpoints:
            from ..main import _validate_openapi, openapi_yaml

            openapi["generated"] = True
            try:
                _validate_openapi(openapi_yaml(snapshot, state.project_name))
                openapi["valid"] = True
            except Exception as exc:  # noqa: BLE001 - reported, not fatal
                openapi["valid"] = False
                openapi["error"] = f"{type(exc).__name__}: {exc}"[:300]
                warnings.append("La spécification OpenAPI produite est invalide")

        state.api_report = {
            "endpoint_count": len(endpoints),
            "by_method": dict(Counter(e["method"] for e in endpoints)),
            "by_file": dict(Counter(e["file"] for e in endpoints)),
            "frameworks": list(snapshot.get("frameworks", [])),
            "endpoints": endpoints,
            "conflicts": conflicts,
            "openapi": openapi,
        }
        return Outcome(
            summary={
                "endpoints": len(endpoints),
                "by_method": state.api_report["by_method"],
                "conflicts": len(conflicts),
                "openapi_valid": openapi["valid"],
            },
            warnings=warnings,
        )


# --------------------------------------------------------------------------
def render_api_dependencies(report: dict) -> str:
    methods = ", ".join(f"{m}: {n}" for m, n in sorted(report["by_method"].items()))
    lines = [
        "# API et dépendances par endpoint",
        "",
        (
            "Document produit par l'agent API à partir de l'analyse statique. Les "
            "dépendances sont des imports relevés dans le fichier qui définit la "
            "route; ils ne prouvent pas un appel à l'exécution. Voir aussi "
            "[la liste des routes](api.md)."
        ),
        "",
        "## Synthèse",
        "",
        f"- {report['endpoint_count']} endpoint(s) ({methods})",
    ]
    if report["frameworks"]:
        lines.append("- Frameworks : " + ", ".join(report["frameworks"]))
    openapi = report["openapi"]
    if openapi["generated"]:
        lines.append(
            "- Spécification OpenAPI : "
            + (
                "valide"
                if openapi["valid"]
                else "invalide (voir le rapport de vérification)"
            )
        )
    lines += ["", "## Endpoints", ""]
    for e in report["endpoints"]:
        lines.append(f"### `{e['method']} {e['path']}`")
        lines.append("")
        lines.append(f"- Handler : `{e['handler']}` ({e['file']}:{e['line']})")
        if e["parameters"]:
            lines.append(
                "- Paramètres : " + ", ".join(f"`{p}`" for p in e["parameters"])
            )
        lines.append(
            "- Modules locaux importés : "
            + (", ".join(f"`{d}`" for d in e["depends_on"]) or "aucun détecté")
        )
        if e["external_dependencies"]:
            lines.append(
                "- Dépendances externes : "
                + ", ".join(f"`{d}`" for d in e["external_dependencies"])
            )
        lines.append(f"- Confiance : {e['confidence']}")
        lines.append("")
    if report["conflicts"]:
        lines += ["## Conflits détectés", ""]
        lines += [f"- {c}" for c in report["conflicts"]] + [""]
    return "\n".join(lines).rstrip() + "\n"


def enrich_with_llm(documents: dict[str, str], snapshot: dict) -> tuple[int, list[str]]:
    """Optionally add reviewed-by-human AI explanations; never raises."""
    warnings: list[str] = []
    try:
        provider = get_provider()
    except Exception as exc:  # noqa: BLE001 - provider misconfiguration
        return 0, [f"Fournisseur IA indisponible ({type(exc).__name__})."]
    if provider is None:
        return 0, []
    modules: dict[str, list] = {}
    for symbol in snapshot.get("symbols", []):
        modules.setdefault(symbol["source"]["file"], []).append(symbol)
    enriched = 0
    for source, symbols in list(modules.items())[:MAX_LLM_MODULES]:
        path = f"modules/{source}.md"
        if path not in documents:
            continue
        try:
            payload = json.loads(provider.complete(module_prompt(source, symbols)))
            description = payload.get("description")
            if not isinstance(description, str) or not description.strip():
                raise ValueError("description invalide")
            if len(description) > 1200:
                raise ValueError("description trop longue")
        except Exception as exc:  # noqa: BLE001 - AI failure keeps deterministic docs
            warnings.append(
                f"Explication IA indisponible pour {source} ({type(exc).__name__})."
            )
            continue
        block = (
            "\n## Explication générée par IA — à valider\n\n"
            + description.strip()
            + "\n"
        )
        facts = payload.get("facts")
        if isinstance(facts, list) and facts:
            block += (
                "\nFaits déduits des symboles fournis :\n"
                + "\n".join(f"- {str(x)[:300]}" for x in facts[:8])
                + "\n"
            )
        documents[path] += block
        enriched += 1
    if len(modules) > MAX_LLM_MODULES:
        warnings.append(
            f"{len(modules) - MAX_LLM_MODULES} module(s) non enrichi(s) par IA (limite de {MAX_LLM_MODULES})."
        )
    return enriched, warnings


class DocumentalistAgent(Agent):
    name = "documentalist"
    title = "Agent Documentaliste"
    responsibility = (
        "Génère la documentation technique : README, architecture, modules, "
        "API, OpenAPI et document API/dépendances."
    )
    consumes = ("snapshot",)
    optional_inputs = ("api_report",)
    produces = ("documents",)

    def run(self, state) -> Outcome:
        from ..main import make_docs

        documents = make_docs(state.snapshot, state.project_name)
        warnings: list[str] = []
        report = state.api_report
        if report and report["endpoint_count"]:
            documents["docs/api-dependencies.md"] = render_api_dependencies(report)
            documents["README.md"] = documents["README.md"].replace(
                "- [API](docs/api.md)\n",
                "- [API](docs/api.md)\n- [API et dépendances par endpoint](docs/api-dependencies.md)\n",
                1,
            )
        elif state.api_report is None:
            warnings.append(
                "Agent API indisponible : le document API/dépendances n'a pas été produit."
            )
        enriched, llm_warnings = enrich_with_llm(documents, state.snapshot)
        warnings += llm_warnings
        state.documents = documents
        return Outcome(
            summary={
                "documents": len(documents),
                "ai_enriched_modules": enriched,
                "provider": LLM_PROVIDER if enriched else "deterministic",
            },
            warnings=warnings,
        )


# --------------------------------------------------------------------------
class VerifierAgent(Agent):
    name = "verifier"
    title = "Agent Vérificateur"
    responsibility = (
        "Contrôle la cohérence et la précision des documents face à l'analyse : "
        "complétude, absence d'invention, liens, OpenAPI."
    )
    consumes = ("snapshot", "documents")
    produces = ("verification",)
    critical = False

    @staticmethod
    def _check(checks, check_id, title, severity, problems, ok_message):
        checks.append(
            {
                "id": check_id,
                "title": title,
                "status": "fail" if problems else "pass",
                "severity": severity,
                "message": ok_message
                if not problems
                else f"{len(problems)} problème(s)",
                "details": problems[:20],
            }
        )

    def run(self, state) -> Outcome:
        from ..main import _missing_document_links, _validate_openapi

        snapshot, documents = state.snapshot, state.documents
        endpoints = {(e["method"], e["path"]) for e in snapshot.get("endpoints", [])}
        known_files = {f["path"] for f in snapshot.get("files", [])}
        checks: list[dict] = []
        add = self._check

        add(
            checks,
            "required_documents",
            "Documents obligatoires présents",
            "error",
            [f"Absent : {p}" for p in REQUIRED_DOCUMENTS if p not in documents],
            "README, architecture, API, modules et rapport sont présents",
        )
        add(
            checks,
            "links",
            "Liens relatifs valides",
            "error",
            _missing_document_links(documents),
            "Tous les liens relatifs pointent vers un document généré",
        )
        documented = set()
        referenced_files = set()
        for path in API_DOCUMENTS:
            content = documents.get(path, "")
            documented |= {(m, p) for m, p in ENDPOINT_REFERENCE.findall(content)}
            referenced_files |= {f for f, _ in SOURCE_REFERENCE.findall(content)}
        api_text = documents.get("docs/api.md", "")
        add(
            checks,
            "api_completeness",
            "Chaque endpoint détecté est documenté",
            "error",
            [
                f"Non documenté : {m} {p}"
                for m, p in sorted(endpoints)
                if f"`{m} {p}`" not in api_text
            ],
            "Tous les endpoints détectés figurent dans docs/api.md",
        )
        add(
            checks,
            "api_no_invention",
            "Aucun endpoint inventé",
            "error",
            [
                f"Absent de l'analyse : {m} {p}"
                for m, p in sorted(documented - endpoints)
            ],
            "Chaque endpoint documenté existe dans l'analyse",
        )
        add(
            checks,
            "source_references",
            "Références de fichiers sources réelles",
            "error",
            [f"Fichier inconnu : {f}" for f in sorted(referenced_files - known_files)],
            "Chaque fichier cité existe dans l'inventaire",
        )
        modules_with_symbols = {
            s["source"]["file"] for s in snapshot.get("symbols", [])
        }
        add(
            checks,
            "module_coverage",
            "Chaque module avec symboles a sa fiche",
            "error",
            [
                f"Fiche manquante : modules/{f}.md"
                for f in sorted(modules_with_symbols)
                if f"modules/{f}.md" not in documents
            ],
            "Toutes les fiches de modules attendues sont générées",
        )
        openapi_problems = []
        if "openapi.yaml" in documents:
            try:
                _validate_openapi(documents["openapi.yaml"])
            except Exception as exc:  # noqa: BLE001 - reported as a finding
                openapi_problems.append(f"{type(exc).__name__}: {exc}"[:300])
            if not endpoints:
                openapi_problems.append(
                    "OpenAPI présent alors qu'aucun endpoint n'est détecté"
                )
        elif endpoints:
            openapi_problems.append(
                "openapi.yaml absent alors que des endpoints existent"
            )
        add(
            checks,
            "openapi",
            "Spécification OpenAPI cohérente",
            "error",
            openapi_problems,
            "OpenAPI valide et cohérente avec les endpoints",
        )
        add(
            checks,
            "code_fences",
            "Blocs de code fermés",
            "error",
            [
                f"Bloc non fermé : {path}"
                for path, content in sorted(documents.items())
                if path.endswith(".md")
                and sum(
                    1
                    for line in content.splitlines()
                    if line.lstrip().startswith("```")
                )
                % 2
            ],
            "Tous les blocs de code et diagrammes sont fermés",
        )
        ai_docs = [p for p, c in sorted(documents.items()) if "générée par IA" in c]
        add(
            checks,
            "ai_content_review",
            "Contenu généré par IA identifié",
            "warning",
            [f"À valider par un humain : {p}" for p in ai_docs],
            "Aucun contenu généré par IA à valider",
        )

        errors = [
            c for c in checks if c["status"] == "fail" and c["severity"] == "error"
        ]
        warnings_found = [
            c for c in checks if c["status"] == "fail" and c["severity"] == "warning"
        ]
        passed = [c for c in checks if c["status"] == "pass"]
        state.verification = {
            "passed": not errors,
            "score": round(100 * len(passed) / len(checks)),
            "total": len(checks),
            "passed_count": len(passed),
            "error_count": len(errors),
            "warning_count": len(warnings_found),
            "checks": checks,
        }
        return Outcome(
            summary={
                "passed": state.verification["passed"],
                "score": state.verification["score"],
                "errors": len(errors),
                "warnings": len(warnings_found),
            },
            warnings=[
                f"{c['title']} : {c['message']}" for c in errors + warnings_found
            ],
        )
