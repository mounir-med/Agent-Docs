# Architecture

```mermaid
flowchart LR
  Browser[React + Nginx] -->|/api| API[FastAPI]
  CLI[CLI ada] --> Scanner
  API --> DB[(SQLite + volume storage)]
  API --> Scanner[Scanner AST + Tree-sitter]
  API --> Orch[Orchestrateur]
  Orch --> Analyste --> ApiAgent[API] --> Classifier[Classificateur] --> Doc[Documentaliste] --> Verifier[Vérificateur]
  Scanner --> Generator[Markdown / Mermaid / OpenAPI]
  Doc -. optionnel .-> LLM[Ollama ou API compatible]
```

Les archives importées sont extraites sous `storage/projects/<uuid>` et ne sont jamais exécutées. Les documents générés sont écrits sous `storage/generated_docs/<uuid>`. En Docker, le volume `ada_storage` persiste les données SQLite et fichiers. Le frontend Nginx relaie `/api` au backend et prend en charge le routage SPA.
