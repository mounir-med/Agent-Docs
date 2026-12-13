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
