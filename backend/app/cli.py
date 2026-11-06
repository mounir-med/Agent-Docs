"""Command line interface for deterministic project documentation."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .scanner import scan


def _parser():
    parser = argparse.ArgumentParser(
        prog="ada", description="Agent de documentation automatique"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    scan_cmd = commands.add_parser("scan", help="Inventorier et analyser un projet")
    scan_cmd.add_argument("project", type=Path)
    scan_cmd.add_argument(
        "--json", action="store_true", help="Afficher tous les résultats JSON"
    )

    generate_cmd = commands.add_parser(
        "generate", help="Générer la documentation déterministe"
    )
    generate_cmd.add_argument("project", type=Path)
    generate_cmd.add_argument(
        "--output", type=Path, required=True, help="Dossier de sortie dédié"
    )
    generate_cmd.add_argument(
        "--force",
        action="store_true",
        help="Mettre à jour les fichiers générés déjà présents",
    )

    check_cmd = commands.add_parser(
        "check", help="Vérifier fraîcheur, liens et OpenAPI"
    )
    check_cmd.add_argument("project", type=Path)
    check_cmd.add_argument(
        "--docs", type=Path, required=True, help="Dossier de documentation à vérifier"
    )

    watch_cmd = commands.add_parser(
        "watch", help="Surveiller le projet et régénérer après une période calme"
    )
    watch_cmd.add_argument("project", type=Path)
    watch_cmd.add_argument(
        "--output", type=Path, required=True, help="Dossier de sortie dédié"
    )
    watch_cmd.add_argument("--interval", type=float, default=1.0)
    watch_cmd.add_argument("--debounce", type=float, default=2.0)

    agents_cmd = commands.add_parser(
        "agents", help="Exécuter le workflow multi-agents et afficher sa trace"
    )
    agents_cmd.add_argument("project", type=Path)
    agents_cmd.add_argument(
        "--output", type=Path, help="Écrire les documents produits dans ce dossier"
    )
    agents_cmd.add_argument("--force", action="store_true")
    agents_cmd.add_argument(
        "--json", action="store_true", help="Afficher le rapport complet en JSON"
    )

    export_cmd = commands.add_parser(
        "export", help="Exporter un dossier documentaire en ZIP"
    )
    export_cmd.add_argument("--docs", type=Path, required=True)
    export_cmd.add_argument("--output", type=Path, required=True)
    return parser


def _project_path(value: Path) -> Path:
    root = value.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Le chemin du projet n'est pas un dossier lisible : {value}")
    return root


def _scan_project(
    root: Path,
    output: Path | None = None,
    previous_snapshot: dict | None = None,
) -> dict:
    exclusions: tuple[str, ...] = ()
    if output is not None:
        resolved_output = output.expanduser().resolve()
        if resolved_output == root:
            raise ValueError(
                "Le dossier de sortie doit être distinct du dossier source"
            )
        try:
            exclusions = (resolved_output.relative_to(root).as_posix(),)
        except ValueError:
            pass
    return scan(root, exclude_paths=exclusions, previous_snapshot=previous_snapshot)


def _documents(result: dict, name: str) -> dict[str, str]:
    # Imported lazily to keep `ada scan` independent of API startup work.
    from .main import make_docs

    return make_docs(result, name)


def _write_documents(output: Path, documents: dict[str, str], force: bool) -> int:
    destination = output.expanduser().resolve()
    if destination.exists() and not destination.is_dir():
        raise ValueError(f"Le dossier de sortie est un fichier : {destination}")
    existing = [
        destination / relative
        for relative in documents
        if (destination / relative).exists()
    ]
    if existing and not force:
        raise FileExistsError(
            f"Des documents existent déjà dans {destination}; utilisez --force pour les actualiser."
        )
    destination.mkdir(parents=True, exist_ok=True)
    written = 0
    for relative, content in documents.items():
        target = (destination / relative).resolve()
        if destination not in target.parents:
            raise ValueError(
                f"Chemin documentaire hors du dossier de sortie : {relative}"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
        written += 1
    return written


def _fingerprint(root: Path, ignored_output: Path | None = None) -> tuple:
    ignore = None
    if ignored_output:
        try:
            ignore = ignored_output.resolve().relative_to(root).as_posix()
        except ValueError:
            pass
    result = _scan_project(root, ignored_output)
    return tuple(
        (item["path"], item["sha256"])
        for item in result["files"]
        if not ignore
        or not (item["path"] == ignore or item["path"].startswith(ignore + "/"))
    )


def _check_documents(docs: Path, documents: dict[str, str]) -> list[str]:
    issues = []
    docs = docs.resolve()
    for relative, expected in documents.items():
        actual_path = docs / relative
        try:
            actual_path = actual_path.resolve(strict=True)
        except FileNotFoundError:
            issues.append(f"Document manquant : {relative}")
            continue
        if docs not in actual_path.parents or not actual_path.is_file():
            issues.append(f"Chemin documentaire invalide : {relative}")
            continue
        actual = actual_path.read_text(encoding="utf-8")
        if actual != expected:
            issues.append(f"Document obsolète ou modifié : {relative}")

        for target in re.findall(r"\]\(([^)]+)\)", actual):
            parsed = urlsplit(target)
            if parsed.scheme or target.startswith("#"):
                continue
            linked = (actual_path.parent / unquote(parsed.path)).resolve()
            if docs not in linked.parents and linked != docs:
                issues.append(f"Lien hors de la documentation : {relative} → {target}")
            elif parsed.path and not linked.exists():
                issues.append(f"Lien cassé : {relative} → {target}")

    openapi_path = docs / "openapi.yaml"
    if openapi_path.exists():
        try:
            import yaml

            from .main import _validate_openapi

            _validate_openapi(openapi_path.read_text(encoding="utf-8"))
            yaml.safe_load(openapi_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001 - display actionable validation result
            issues.append(f"OpenAPI invalide : {type(exc).__name__}: {exc}")
    return issues


def _run_watch(root: Path, output: Path, interval: float, debounce: float) -> int:
    if interval <= 0 or debounce < 0:
        raise ValueError(
            "--interval doit être positif et --debounce ne peut pas être négatif"
        )
    previous_result = _scan_project(root, output)
    previous = tuple(
        (item["path"], item["sha256"]) for item in previous_result["files"]
    )
    changed_at = None
    print(f"Surveillance active : {root} (Ctrl+C pour arrêter)", flush=True)
    try:
        while True:
            time.sleep(interval)
            current = _fingerprint(root, output)
            if current != previous:
                previous = current
                changed_at = time.monotonic()
            if changed_at is not None and time.monotonic() - changed_at >= debounce:
                result = _scan_project(root, output, previous_result)
                count = _write_documents(
                    output, _documents(result, root.name), force=True
                )
                print(f"Documentation actualisée : {count} fichier(s)", flush=True)
                previous_result = result
                changed_at = None
    except KeyboardInterrupt:
        print("Surveillance arrêtée.", flush=True)
        return 0


def _run_agents(root: Path, output: Path | None, force: bool, as_json: bool) -> int:
    from .multiagent import run_workflow
    from .multiagent.orchestrator import format_summary

    exclusions: tuple[str, ...] = ()
    if output is not None:
        resolved = output.expanduser().resolve()
        if resolved == root:
            raise ValueError(
                "Le dossier de sortie doit être distinct du dossier source"
            )
        try:
            exclusions = (resolved.relative_to(root).as_posix(),)
        except ValueError:
            pass
    report, state = run_workflow(root, root.name, exclude_paths=exclusions)
    if as_json:
        print(json.dumps(report.model_dump(), ensure_ascii=False, indent=2))
    else:
        print(f"Workflow multi-agents : {report.status} ({report.duration_ms} ms)")
        for agent in report.agents:
            detail = agent.error or format_summary(agent.summary, 3)
            print(
                f"  [{agent.status:7}] {agent.title} (essais : {agent.attempts}) {detail}"
            )
        verification = report.verification
        if verification:
            print(
                f"Vérification : {verification['score']} % "
                f"({verification['error_count']} erreur(s), "
                f"{verification['warning_count']} avertissement(s))"
            )
        for warning in report.warnings:
            print(f"AVERTISSEMENT: {warning}", file=sys.stderr)
    if output is not None and state.documents:
        count = _write_documents(output, state.documents, force)
        print(f"{count} document(s) écrit(s) dans {output.expanduser().resolve()}")
    if report.status == "failed":
        return 1
    if report.verification and not report.verification["passed"]:
        return 1
    return 0


def run(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "scan":
            root = _project_path(args.project)
            result = _scan_project(root)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(
                    f"{root.name}: {len(result['files'])} fichiers, {len(result['symbols'])} symboles, {len(result['endpoints'])} endpoints"
                )
                if result["warnings"]:
                    print("Avertissements :")
                    for warning in result["warnings"]:
                        print(f"- {warning}")
            return 0
        if args.command == "generate":
            root = _project_path(args.project)
            count = _write_documents(
                args.output,
                _documents(_scan_project(root, args.output), root.name),
                args.force,
            )
            print(
                f"{count} document(s) généré(s) dans {args.output.expanduser().resolve()}"
            )
            return 0
        if args.command == "check":
            root = _project_path(args.project)
            issues = _check_documents(
                args.docs, _documents(_scan_project(root, args.docs), root.name)
            )
            if issues:
                for issue in issues:
                    print(f"ERREUR: {issue}", file=sys.stderr)
                return 1
            print("Documentation à jour; liens et OpenAPI valides.")
            return 0
        if args.command == "agents":
            return _run_agents(
                _project_path(args.project), args.output, args.force, args.json
            )
        if args.command == "watch":
            return _run_watch(
                _project_path(args.project), args.output, args.interval, args.debounce
            )
        if args.command == "export":
            docs = args.docs.expanduser().resolve()
            if not docs.is_dir():
                raise ValueError(f"Dossier documentaire introuvable : {docs}")
            output = args.output.expanduser().resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(
                output, "w", compression=zipfile.ZIP_DEFLATED
            ) as archive:
                for file in sorted(docs.rglob("*")):
                    if file.is_symlink():
                        continue
                    if file.is_file():
                        if file.resolve() == output:
                            continue
                        archive.write(file, file.relative_to(docs).as_posix())
            print(f"Documentation exportée dans {output}")
            return 0
    except (OSError, ValueError) as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        return 2
    return 2


def main():
    raise SystemExit(run())


if __name__ == "__main__":
    main()
