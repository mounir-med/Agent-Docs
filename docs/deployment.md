# Déploiement

## Docker Compose

Copiez `.env.example` vers `.env`, puis, depuis PowerShell :

```powershell
Copy-Item .env.example .env
docker compose config
docker compose up -d --build --wait
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest http://localhost:8080/
docker compose down
```

Le backend écoute dans son conteneur sur le port 8000 sous un utilisateur non-root. Nginx sert le frontend sur le port 8080 et relaie `/api`. Compose n’active le frontend qu’après l’état sain du backend. Le volume `ada_storage` garde la base SQLite, les projets importés et les documents générés après suppression des conteneurs.

## Déploiement sans Docker

Compiler le frontend (`npm run build`), servir `frontend/dist` avec routage SPA et exposer FastAPI derrière un proxy TLS. Définir `ADA_STORAGE`, `ADA_DATABASE_URL` et `ADA_CORS_ORIGINS` pour l’environnement d’exécution. Utiliser un processus backend unique tant que la file reste dans SQLite.

L’application n’inclut pas l’authentification multi-utilisateur. Ne l’exposez pas publiquement sans ajouter cette protection et une politique de sauvegarde. Le démarrage Docker n’a pas pu être exécuté pendant cette session, car le démon Docker Desktop n’était pas démarré; voir `docs/BLOCAGES.md`.
