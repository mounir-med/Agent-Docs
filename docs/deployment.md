# Déploiement

Le dépôt fournit un backend FastAPI local et un frontend Vite. Pour un déploiement, compiler le frontend avec `npm run build`, servir `frontend/dist` via un serveur statique configuré pour le routage SPA, puis exposer le backend ASGI avec Uvicorn derrière un proxy TLS.

Définir `ADA_STORAGE` et `ADA_DATABASE_URL` vers des volumes persistants et protégés. Configurer `ADA_CORS_ORIGINS` avec les origines exactes du frontend. Les fournisseurs externes se configurent côté serveur via `.env` ou les variables de l'environnement d'exécution.

Les limites de ressources sont validées au démarrage : `ADA_MAX_UPLOAD_BYTES` accepte 1 Kio à 1 Gio, `ADA_MAX_FILES` 1 à 100 000 fichiers, `ADA_MAX_CONCURRENT_ANALYSES` 1 à 32 workers et `ADA_MAX_QUEUED_ANALYSES` 1 à 10 000 tâches. Les analyses résident dans SQLite; exécutez l'application en processus unique tant que la file n'est pas externalisée vers un broker/worker partagé.

Cette application n'inclut pas encore d'authentification multi-utilisateur ni d'isolation des projets entre utilisateurs. Elle est conçue comme un outil local/de confiance; ne l'exposez pas publiquement sans ajouter ces contrôles et une politique de sauvegarde adaptée.
