# Architecture

```mermaid
flowchart LR
  Browser[React + Vite] -->|Axios /api| API[FastAPI]
  API --> SQLite[(SQLite / SQLAlchemy)]
  API --> Scanner[Scanner + AST + empreintes SHA-256]
  Scanner --> Generator[Générateurs Markdown / Mermaid / OpenAPI]
  API -. configuration .-> LLM[Ollama ou endpoint compatible]
```

L'import ZIP est extrait dans `storage/projects/<uuid>`. L'analyse n'exécute aucun contenu importé. Les résultats, snapshots, documents et états de tâche sont conservés dans SQLite; les documents sont écrits dans `storage/generated_docs/<uuid>`.
