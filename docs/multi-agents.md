# Workflow multi-agents

Le workflow multi-agents **complète** le pipeline déterministe existant (`/generate`, `ada generate`) sans le remplacer : il produit ses propres documents, les fait contrôler par un agent dédié et ne modifie ni le dépôt importé ni `storage/generated_docs`. Si un agent échoue, l'application et le pipeline classique restent pleinement utilisables.

## Agents et responsabilités

| Agent | Responsabilité | Reçoit | Produit | Bloquant |
|---|---|---|---|---|
| Orchestrateur | Coordonne, distribue les tâches, relance les échecs transitoires, isole les erreurs, trace les échanges | — | rapport d'exécution | — |
| Analyste | Analyse le code source et son architecture (inventaire, symboles, imports, cycles) | dossier du projet | `snapshot` | oui |
| API | Identifie les endpoints, leurs paramètres et les modules dont dépend le fichier qui les définit; valide l'OpenAPI | `snapshot` | `api_report` | non |
| Classificateur | Estime le type du projet et le rôle de chaque fichier; IA optionnelle | `snapshot` | `classification` | non |
| Documentaliste | Génère README, architecture, modules, API, OpenAPI, classification et document API/dépendances; enrichissement IA optionnel | `snapshot`, `api_report`, `classification` (optionnels) | `documents` | oui |
| Vérificateur | Contrôle la cohérence et la précision des documents face à l'analyse | `snapshot`, `documents` | `verification` | non |

## Interface commune et état partagé

Chaque agent hérite de `Agent` (`backend/app/multiagent/base.py`) et déclare ce qu'il consomme (`consumes`, `optional_inputs`), ce qu'il produit (`produces`), s'il est bloquant (`critical`) et les erreurs qui méritent une nouvelle tentative (`retry_on`). Il lit et écrit uniquement dans `SharedState` (`state.py`) et renvoie un `Outcome` structuré. L'orchestrateur vérifie les trois contrats : entrées présentes avant le lancement, résultat de type `Outcome`, sorties annoncées réellement produites.

## Gestion des erreurs

- `RetryableAgentError`, `OSError` et `TimeoutError` déclenchent de nouvelles tentatives avec attente exponentielle (`ADA_AGENT_BACKOFF_SECONDS`, plafonnée à 5 s), jusqu'à `ADA_AGENT_MAX_RETRIES` relances (0 à 5, 2 par défaut).
- Toute autre exception échoue immédiatement, sans relance : un bogue déterministe ne se corrige pas en réessayant.
- Un agent non bloquant en échec dégrade le workflow (`degraded`) : les agents suivants s'exécutent quand leurs entrées existent.
- Un agent bloquant en échec arrête le workflow (`failed`) : les agents restants sont marqués `skipped`.
- Les sorties partielles d'un agent en échec sont effacées de l'état partagé.
- L'orchestrateur ne lève jamais d'exception à cause d'un agent : tout échec devient un `AgentResult` et un événement de trace.

## Traçage

Chaque exécution enregistre une trace ordonnée : `workflow_started`, `dispatch` (orchestrateur → agent), `agent_started`, `retry_scheduled`, `agent_succeeded` / `agent_failed` / `agent_skipped`, `handoff` (agent → agent, avec les données transmises) et `workflow_finished`. Les exécutions (statut, agents, trace, vérification, documents) sont conservées en base; les 20 dernières par projet sont gardées.

## Contrôles du Vérificateur

Documents obligatoires présents, liens relatifs valides, chaque endpoint détecté documenté, aucun endpoint inventé, références de fichiers sources réelles, fiche de module pour chaque module avec symboles, OpenAPI valide et cohérente, blocs de code fermés, contenu généré par IA signalé (avertissement, jamais une erreur). Le score est la part de contrôles réussis; le workflow est conforme s'il n'y a aucune erreur.

## Enrichissement IA (optionnel)

Avec `ADA_LLM_PROVIDER=ollama` ou `cloud`, le classificateur envoie au modèle les langages, frameworks, chemins et noms de symboles extraits (pas le contenu complet des fichiers). Il classe le projet et jusqu’à 30 fichiers, puis écrit `docs/classification.md` avec les indices, la confiance estimée et la source du classement. Les autres fichiers utilisent des règles statiques. Une confiance inférieure à `ADA_CLASSIFIER_MIN_CONFIDENCE` (0,65 par défaut) conserve la classe déterministe. Sans fournisseur, ou si la réponse IA est invalide, les règles statiques gardent le workflow utilisable. Le Documentaliste peut aussi ajouter une explication par module (15 modules au maximum), marquée « générée par IA — à valider ».

## Utilisation

```powershell
ada agents . --output .\ada-agents-docs      # exécute le workflow, écrit les documents
ada agents . --json                           # rapport complet (trace comprise)
```

Code de sortie : `1` si le workflow échoue ou si la vérification trouve une erreur, `0` sinon.

API :

- `GET /api/agents/pipeline` : description de l'orchestrateur et des agents.
- `POST /api/projects/{id}/agents/run` : exécute le workflow et enregistre l'exécution.
- `GET /api/projects/{id}/agents/runs` : historique résumé.
- `GET /api/projects/{id}/agents/runs/{run_id}` : détail (agents, trace, vérification, documents).

Interface : bouton « Workflow multi-agents » sur la page d'un projet.

## Limites

L'exécution est synchrone dans la requête HTTP : elle convient aux projets de taille courante, mais un très gros projet ou un fournisseur IA lent allongera la réponse. Les agents s'exécutent en séquence et chaque appel est limité par `ADA_AGENT_TIMEOUT_SECONDS` (180 s par défaut). Un appel déjà lancé ne peut pas être arrêté proprement; il travaille sur un état isolé et son résultat tardif est ignoré.
