# Soutenance — démonstration en 5 minutes

## Préparation exacte (PowerShell, racine du dépôt)

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d --build --wait
Compress-Archive -Path backend/fixtures/demo_project/* -DestinationPath "$env:TEMP\ada-demo.zip" -Force
```

Ouvrir `http://localhost:8080`, importer `$env:TEMP\ada-demo.zip`, puis lancer l'analyse. Le parcours Docker a été exécuté au bloc G; traces `docs/traces/blocG_docker_up.txt` et `docs/traces/blocG_e2e.txt`.

## Déroulé minuté

| Temps | Écran ou commande | À montrer |
|---|---|---|
| 0:00–0:40 | Tableau de bord | Application locale et import du ZIP de démonstration. |
| 0:40–1:30 | Projet et analyse | Fichiers, symboles et routes détectées; le code source n'est pas exécuté. |
| 1:30–2:10 | Documents | README, architecture Mermaid, API et OpenAPI. |
| 2:10–3:00 | Workflow multi-agents | Résultat, score de vérification et événements de trace. Le parcours E2E a obtenu 100 et 24 événements. |
| 3:00–3:40 | CLI et évaluation | `python eval.py`, puis ouvrir `metrics.json` et `docs/semaine2.md`. |
| 3:40–4:20 | Docker et sécurité | `docker compose exec backend id`, puis montrer l'absence d'authentification et les garanties d'import ZIP. |
| 4:20–5:00 | Qualité et limites | Montrer `docs/traces/blocG_pytest.txt`, `blocG_coverage.txt` et `docs/BLOCAGES.md`. |

Arrêt : `docker compose down`.

## Ce qu'il ne faut pas prétendre

- La CI GitHub du commit courant est verte : elle n'a pas été observée.
- Ne pas dire que la couverture dépasse la cible : elle est de 83,26 % dans le clone frais, sous le seuil de 95 %.
- Tous les workflows LLM réussissent : FastAPI a échoué et React a signalé trois alertes.
- Le ratio de relecture 5/5 décrit toutes les réponses IA : il porte seulement sur cinq explications relues.
- Le corpus réel est représentatif : trois petits dépôts totalisant 49 857 octets ne le sont pas.
- L'application a une authentification ou convient à un déploiement public : elle n'en a pas.
- Le statut CI GitHub a été consulté ou un push a été effectué : ni l'un ni l'autre n'a été fait pour cette vérification.
