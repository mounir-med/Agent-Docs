# Soutenance — démonstration en 5 minutes

## Préparation

Dans deux terminaux PowerShell depuis la racine :

```powershell
# Terminal 1
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000

# Terminal 2
Set-Location frontend
npm run dev
```

Ouvrir `http://localhost:5173`. Utiliser un ZIP de démonstration construit depuis `backend/fixtures/demo_project`; l’importer dans l’interface.

## Déroulé minuté

| Temps | Écran ou commande | À montrer |
|---|---|---|
| 0:00–0:40 | Tableau de bord | Présenter l’application locale et ouvrir le projet de démonstration. |
| 0:40–1:30 | Projet et analyse | Montrer fichiers, symboles et route détectée. Expliquer que le code importé n’est jamais exécuté. |
| 1:30–2:10 | Documents | Ouvrir README, architecture Mermaid, API et OpenAPI. |
| 2:10–3:00 | Workflow multi-agents | Lancer le workflow; montrer Analyste, API, Classificateur, Documentaliste, Vérificateur et trace. |
| 3:00–3:40 | CLI et évaluation | Depuis un terminal : `ada scan backend/fixtures/demo_project`, puis `python eval.py`. Ouvrir `metrics.json`. |
| 3:40–4:20 | Sécurité et LLM | Montrer le `.env` ignoré, le seuil de confiance et `docs/traces/llm_fallback.json`; rappeler la relecture des passages IA. |
| 4:20–5:00 | Qualité et déploiement | Montrer `docs/traces/final_pytest_cov.txt`, CI et Compose. Signaler clairement que les conteneurs ne sont pas lancés sans Docker Engine actif. |

## Questions probables

- **Le LLM est-il requis ?** Non. Le mode déterministe fonctionne sans fournisseur; les erreurs de fournisseur conservent les documents et ajoutent un avertissement.
- **Les consignes dans le dépôt sont-elles exécutées ?** Non. Le scanner extrait des métadonnées; README et commentaires sont traités comme données non fiables.
- **Les textes IA sont-ils garantis exacts ?** Non. Le JSON est contrôlé, le contenu est marqué « générée par IA — à valider » et doit être relu.
- **Pourquoi 80 % de couverture ?** C’est la mesure obtenue. Elle atteint le seuil CI actuel, mais reste sous l’objectif initial de 95 %. Les branches manquantes sont listées dans la trace de couverture.
- **Pourquoi Docker n’est-il pas démontré ici ?** Le client existe, mais le pipe du démon Docker Desktop était absent pendant cette session. Compose a passé la validation de configuration.
- **Qui a réalisé chaque tâche ?** Le pipeline pédagogique donne la répartition initiale. Les commits de la session portent l’auteur Git `med mounir`; ces métadonnées n’établissent pas le temps de contribution individuel.
