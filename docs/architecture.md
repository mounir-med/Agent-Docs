# Architecture

```mermaid
flowchart LR
  Browser[React + Vite] -->|Axios /api| API[FastAPI]
  CLI[CLI ada] --> Scanner
  API --> SQLite[(SQLite / SQLAlchemy)]
  API --> Scanner[Scanner AST + Tree-sitter + SHA-256]
  API --> MA[Orchestrateur multi-agents]
  MA --> Analyste --> APIAgent[Agent API] --> Classifier[Classificateur] --> Doc[Documentaliste] --> Verify[Vérificateur]
  Scanner --> Generator[Générateurs Markdown / Mermaid / OpenAPI]
  API -. configuration facultative .-> LLM[Ollama ou endpoint compatible]
```

L'import ZIP est extrait dans `storage/projects/<uuid>`. L'analyse n'exécute aucun contenu importé. Les résultats, snapshots, documents et états de tâche sont conservés dans SQLite; les documents sont écrits dans `storage/generated_docs/<uuid>`. Le workflow multi-agents utilise cinq agents spécialisés, dans l'ordre représenté ci-dessus.
