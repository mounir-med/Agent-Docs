# Blocages et commandes de reprise

## Docker Engine indisponible

`docker --version` répond, mais le démon Docker Desktop n’est pas joignable. La trace `docs/traces/docker_up.txt` indique `open //./pipe/docker_engine: The system cannot find the file specified.` La configuration compose a été vérifiée séparément. Les images, les healthchecks HTTP et le cycle up/down n’ont donc pas pu être exécutés.

Après démarrage de Docker Desktop, depuis la racine PowerShell :

```powershell
docker compose config
docker compose up -d --build --wait
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest http://localhost:8080/
docker compose down
```

Hadolint : NON EXÉCUTÉ, commande absente de l’environnement.

## Bloc C — couverture

- Mesure exécutée : 80,65 % (python -m pytest --cov=backend/app --cov-report=term --cov-fail-under=95 backend/tests -q), 68 réussis, 1 ignoré. Trace : docs/traces/blocC_coverage_95.txt.
- Le seuil demandé de 95 % est configuré. Il échoue actuellement; la CI échouera donc tant que la couverture réelle n'aura pas progressé.
- Reprise : ajouter des tests de comportement pour les branches manquantes listées dans docs/traces/blocC_coverage_initial.txt, puis relancer la commande de couverture.

## Bloc D — ordre de mesure

- Le `pytest` obligatoire a exécuté `evaluate()` via `backend/tests/test_eval.py` avant le commit séparé des attentes. Ce résultat précoce est conservé dans `docs/traces/blocD_pytest.txt`. Les attentes n'ont pas été réécrites après cette mesure. Le commit de préparation est `3a57acdb0835b6b4f695231914f713592b97f183`; les mesures explicites post-commit sont dans `docs/traces/blocD_eval.txt`.
### Bloc D — évaluation

- L'évaluation source donne 18 cas; les 9 contrats d'archives sont mesurés séparément par `scripts/evaluate_archive_contracts.py`, appelé depuis `eval.py`. La somme est `cases_measured = 27`, soit le total manifesté. Les 4 cas de régression sont exécutés par tests API avant/après.
- Une première mesure a été déclenchée par `pytest` avant le commit séparé des attentes, via le test `test_eval`. Les attentes n'ont pas été modifiées après cette sortie; le fait est détaillé dans `docs/semaine2.md` et `docs/traces/blocD_pytest.txt`.

- État final du bloc D : `eval.py` vérifie 27/27 cas en combinant 14 scans, 9 imports API et 4 tests de régression. Les mesures antérieures et l'erreur de séquencement restent conservées dans les traces.
