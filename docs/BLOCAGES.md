# Blocages vérifiés

## Couverture

- Mesure initiale : 80,65 % au bloc C (68 réussis, 1 ignoré). Bloc G : 83,59 %. Clone frais au bloc J : 83,26 % (75 réussis, 1 ignoré), trace `docs/traces/blocJ_coverage.txt`.
- Le seuil demandé de 95 % est configuré; il échoue actuellement. La CI échouera tant que la couverture réelle n'aura pas progressé.
- Reprise : ajouter des tests de comportement pour les branches listées dans `docs/traces/blocC_coverage_initial.txt` et relancer `python -m pytest --cov=backend/app --cov-report=term --cov-fail-under=95 backend/tests -q`.

## Vérification intégrée

- Le parcours Docker complet passe au bloc G : backend/frontend sains, ZIP importé, analyse et neuf documents générés, workflow terminé avec score 100 et 24 événements, ZIP téléchargé avec 11 fichiers. Traces : `docs/traces/blocG_docker_up.txt` et `docs/traces/blocG_e2e.txt`.
- `python -m pytest backend/tests -q` : 75 réussis, 1 ignoré. Ruff, mypy, Vitest, TypeScript et build frontend passent. Traces sous `docs/traces/blocG_*.txt`.
- La vérification locale sans Docker est couverte par `backend/tests/test_e2e.py`; aucune API externe n'est requise.

## Dépendances frontend

`npm ci` a signalé 12 vulnérabilités dans l'arbre installé : 2 low, 4 moderate, 4 high et 2 critical (`docs/traces/blocG_npm_ci.txt`). Aucune mise à jour automatique n'a été appliquée; les versions doivent être examinées avant toute correction.

## Clone frais

- La CI de couverture échoue à 83,26 % pour un seuil de 95 %; l'écart n'a pas été masqué ni abaissé. Les lignes non couvertes sont dans `docs/traces/blocJ_coverage.txt`.
- Dans le clone frais, `pip install -r requirements-dev.txt` sur le Python global a échoué en essayant d'écraser `identify-cli.exe` (`blocJ_python_install.txt`). La reprise avec `python -m venv .venv`, installation des dépendances dans ce venv et `pip install -e .` a réussi (`blocJ_python_install_venv_retry.txt`, `blocJ_editable_install.txt`).
- La première installation dans le venv a été interrompue pendant qu'un processus pip global concurrent était arrêté; elle est conservée dans `blocJ_python_install_venv.txt`. La relance complète `blocJ_python_install_venv_retry.txt` a réussi.
- Compose nécessite un fichier `.env`; le premier `up` du clone frais a échoué car il n'existe pas dans Git. Après copie de `.env.example` vers `.env` dans le clone seulement, les deux services sont devenus healthy puis `down` a réussi (`blocJ_env_setup.txt`, `blocJ_docker_up_retry.txt`, `blocJ_docker_down.txt`).

## Évaluation

- Le test `test_eval` a exécuté une première mesure avant le commit séparé des attentes. La sortie et l'explication sont conservées dans `docs/traces/blocD_pytest.txt` et `docs/semaine2.md`; les attentes n'ont pas été changées à partir de cette sortie.
- L'évaluation finale vérifie 27/27 cas : 14 scans, 9 contrats d'import API et 4 régressions avant/après. Détails : `docs/traces/blocD_eval_after.txt`.

## Revue GitHub Actions

Vérifier que le dernier run GitHub Actions est vert ; coller ici l'URL du run. Le workflow local n'a pas été observé sur GitHub pour ce commit. Remote : `https://github.com/mounir-med/Agent-Docs.git`. Commande disponible après validation locale : `git push origin verification-finale` (non exécutée conformément à la consigne de session).

## LLM local — résultats et limites

- Ollama `qwen2.5:3b` a répondu sur les trois vrais dépôts. Résumé et latences : `docs/traces/blocF_summary.json`. Le workflow FastAPI a un statut `failed` sans détail d'agent dans la trace; le workflow React garde trois alertes du Vérificateur.
- Le premier essai avait importé le module Python `app` d'un autre dépôt. Ses sorties sont gardées sous `blocF_invalid_import_*.json` et exclues des chiffres. Le fallback vérifié utilise le port local inaccessible `127.0.0.1:1`; le service Ollama lui-même n'a pas été arrêté.
- Une seconde tentative de trace détaillée FastAPI a été interrompue avant la fin. Elle n'est pas comptée. Les réponses correctes précédentes sont conservées dans `llm_valid_fastapi.json`.
