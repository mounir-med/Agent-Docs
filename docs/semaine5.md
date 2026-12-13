# Semaine 5 — conteneurs

Le backend utilise une construction multi-étapes `python:3.12-slim` et démarre sous un utilisateur non-root. Son volume `/app/storage` conserve SQLite, projets et documents entre les redémarrages. Nginx sert le build Vite, transmet `/api` au backend et renvoie les routes inconnues vers `index.html` pour le routage SPA. Compose attend la santé du backend avant le frontend.

Pour rejouer sous PowerShell :

```powershell
Copy-Item .env.example .env
docker compose config
docker compose up -d --build --wait
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest http://localhost:8080/
docker compose down
```

Les résultats de cette session sont dans `docs/traces/docker_*.txt`.
