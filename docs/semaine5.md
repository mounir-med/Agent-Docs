# Semaine 5 — conteneurs

Le build Compose a été exécuté avec `docker compose up -d --build --wait`; backend et frontend ont passé leurs healthchecks. Traces : `docs/traces/blocE_docker_up_final.txt` et `docs/traces/blocE_compose_config.txt`.

`GET /api/health` et `GET /` ont répondu 200. Le parcours réel a importé un ZIP, terminé l'analyse, généré neuf documents, exécuté le workflow (score 100, 24 événements de trace) et téléchargé une archive ZIP contenant 11 fichiers (`docs/traces/blocE_e2e.txt`). Le projet a survécu à `docker compose restart` avec une analyse terminée et neuf documents, puis a été supprimé par l'API (`docs/traces/blocE_volume_persisted.txt`, `blocE_cleanup.txt`).

`docker compose exec backend id` indique `uid=100(ada)`. Hadolint 2.12.0 a été exécuté depuis son image pour les deux Dockerfiles; aucune sortie ni erreur (`blocE_hadolint.txt`). L'inspection des images finales n'a trouvé aucun `.env`, contenu de `storage/` ni `node_modules` (`blocE_backend_image_contents.txt`, `blocE_frontend_image_contents.txt`). Un `.dockerignore` racine exclut désormais `.env*`, storage, dépendances et les données d'évaluation du contexte backend; le frontend a aussi une exclusion `.env.*`.

Le volume nommé est resté présent après `docker compose down` (`blocE_volume_retained.txt`).

Au bloc G, les images ont été reconstruites et les healthchecks repassés. Un second parcours E2E a confirmé le même flux complet, puis supprimé son projet par l'API interne au réseau Compose avant l'arrêt des conteneurs (`docs/traces/blocG_e2e.txt`, `blocG_cleanup.txt`, `blocG_docker_down.txt`). Le test `backend/tests/test_e2e.py` automatise ce flux côté TestClient sans service externe.
