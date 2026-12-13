# Maquette et architecture

```mermaid
flowchart LR
  U[Utilisateur] --> UI[React / Vite]
  UI --> API[FastAPI]
  API --> ZIP[Validation et extraction ZIP]
  ZIP --> SCAN[Scanner statique]
  SCAN --> DB[(SQLite)]
  API --> ORCH[Orchestrateur]
  ORCH --> A[Analyste] --> B[API] --> C[Classificateur] --> D[Documentaliste] --> E[Vérificateur]
  D -. enrichissement facultatif .-> LLM[Ollama]
  UI --> DOC[Consultation des documents]
```

Les écrans existants couvrent le tableau de bord, les projets, l’analyse, les documents et le workflow multi-agents. Les images de maquette ne sont pas présentes dans le dépôt.
