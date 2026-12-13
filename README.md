# AI Documentation Agent

[![CI](https://github.com/mounir-med/Agent-Docs/actions/workflows/ci.yml/badge.svg)](https://github.com/mounir-med/Agent-Docs/actions/workflows/ci.yml)

Application locale d'**inventaire et de documentation technique par analyse statique**. Vous importez une archive ZIP de code source, l'application l'analyse sans jamais exécuter son contenu, puis génère une documentation Markdown / Mermaid / OpenAPI et détecte les écarts entre deux analyses.

Le mode **déterministe** (par défaut) fonctionne sans aucun service externe. Ollama ou une API compatible OpenAI peuvent être activés côté serveur pour ajouter des explications complémentaires, toujours signalées comme « générées par IA ».

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Lancement et arrêt](#lancement-et-arrêt)
- [Utilisation de l'interface](#utilisation-de-linterface)
- [CLI `ada`](#cli-ada)
- [Workflow multi-agents](#workflow-multi-agents)
- [API REST](#api-rest)
- [Configuration](#configuration)
- [Fournisseurs IA](#fournisseurs-ia)
- [Analyse et sécurité](#analyse-et-sécurité)
- [Tests et CI](#tests-et-ci)
- [Limites connues](#limites-connues)
- [Documentation complémentaire](#documentation-complémentaire)

## Fonctionnalités

- **Import ZIP sécurisé** : refus des traversées de chemin, des fichiers spéciaux et des archives chiffrées.
- **Analyse statique multi-langage** : AST Python natif, Tree-sitter pour JavaScript, TypeScript, PHP, Java, C#, Go, Rust et Ruby.
- **Détection de routes** FastAPI, Flask, Django, Express et Laravel, avec génération d'une spécification **OpenAPI** validée.
- **Graphe d'imports** internes, références non résolues et détection de **cycles**.
- **Détection de frameworks** fondée sur les dépendances déclarées et les imports réels.
- **Classification du projet et des fichiers** : type d’application et rôle de chaque fichier, avec indices et confiance; l’IA est facultative.
- **Génération documentaire** : README, architecture (Mermaid), modules, API, dépendances, configuration, rapport d'analyse.
- **Snapshots et restauration** de chaque génération.
- **Comparaison de deux analyses** avec diagnostic des documents obsolètes et statuts de suivi des écarts.
- **File d'analyses persistante** (SQLite) avec pool de workers et reprise après redémarrage.
- **Analyse incrémentale** : les extractions des fichiers inchangés sont réutilisées.
- **Workflow multi-agents** : orchestrateur + 5 agents spécialisés, avec classification IA optionnelle et traçage complet.
- **CLI `ada`** : `scan`, `generate`, `check`, `export`, `watch`, `agents`.
- **Interface React** : tableau de bord, projets, import, suivi d'analyse, aperçu/restauration, page multi-agents, mode sombre.

## Architecture

```mermaid
flowchart LR
  Browser[React + Vite] -->|Axios /api| API[FastAPI]
  CLI[CLI ada] --> Scanner
  API --> SQLite[(SQLite / SQLAlchemy)]
  API --> Scanner[Scanner : AST + Tree-sitter + SHA-256]
  API --> MA[Workflow multi-agents]
  MA --> Scanner
  Scanner --> Generator[Générateurs Markdown / Mermaid / OpenAPI]
  API -. configuration serveur .-> LLM[Ollama ou API compatible OpenAI]
```

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py            # API FastAPI, file d'analyses, génération des documents
│   │   ├── scanner.py         # Analyse statique (AST, Tree-sitter, routes, imports)
│   │   ├── cli.py             # Commande `ada`
│   │   ├── config.py          # Variables d'environnement validées
│   │   ├── models.py          # Modèles SQLAlchemy
│   │   ├── agents/            # Fournisseurs LLM (Ollama, cloud) et prompts
│   │   └── multiagent/        # Orchestrateur, agents, état partagé, traçage, routes
│   ├── fixtures/demo_project/ # Projet d'exemple pour les tests
│   └── tests/                 # Tests pytest
├── frontend/                  # React 18 + Vite + Tailwind + Vitest
├── docs/                      # Documentation du projet
├── start.ps1 / start.bat      # Lancement Windows (backend + frontend)
├── stop.ps1 / stop.bat        # Arrêt Windows
└── pyproject.toml             # Paquet Python et commande `ada`
```

Les archives importées sont extraites dans `storage/projects/<uuid>` ; les documents générés sont écrits dans `storage/generated_docs/<uuid>`. **Le dépôt importé n'est jamais modifié.**

## Prérequis

- Python 3.11 ou supérieur
- Node.js 20 ou supérieur, avec npm
- Windows 10/11 pour les scripts `start`/`stop` fournis. Le backend, le frontend et la CLI sont du code portable ; sous Linux ou macOS, lancez simplement les commandes manuelles (voir ci-dessous).

## Installation

À la racine du projet.

**PowerShell (Windows) :**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
Set-Location frontend
npm ci
Set-Location ..
```

**Bash (Linux / macOS) :**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m pip install -e .
cp .env.example .env
cd frontend && npm ci && cd ..
```

> `python -m pip install -e .` installe la commande `ada`. Le fichier `.env` est lu **à la racine du projet**.

## Lancement et arrêt

### Méthode automatique (Windows)

```powershell
.\start.ps1      # PowerShell
start.bat        # CMD
```

Chaque script ouvre deux fenêtres : le backend (port 8000) et le frontend (port 5173). Pour arrêter : `.\stop.ps1` / `stop.bat`, ou fermez les fenêtres.

> ⚠️ `stop.bat` termine **tous** les processus `python.exe` et `node.exe` de la session. Fermez plutôt les fenêtres si d'autres programmes Python ou Node tournent.

### Méthode manuelle

Terminal 1, depuis la racine :

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

(Linux/macOS : `python -m uvicorn app.main:app --app-dir backend --reload --port 8000`)

Terminal 2 :

```powershell
Set-Location frontend
npm run dev
```

| Service | URL |
|---|---|
| Application | http://localhost:5173 |
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |

Arrêt manuel : `Ctrl+C` dans chaque terminal.

> Le serveur de développement Vite écoute sur `0.0.0.0` (`npm run dev` utilise `--host 0.0.0.0`) : il est donc joignable depuis le réseau local. L'application n'a pas d'authentification, n'utilisez pas ce mode sur un réseau non fiable.

## Utilisation de l'interface

1. Démarrez le backend et le frontend.
2. **Import** (`/upload`) : déposez une archive ZIP (50 Mio, 5 000 fichiers et 2 Mio par fichier par défaut).
3. **Analyse** : lancez-la depuis la page du projet ; l'état d'avancement est suivi en direct.
4. **Génération** : produisez puis consultez README, architecture Mermaid, modules, API et OpenAPI.
5. **Comparaison** des deux analyses les plus récentes, avec suivi du statut de chaque écart (`nouveau`, `à examiner`, `accepté`, `corrigé`, `ignoré`, `résolu`).
6. **Application / restauration / téléchargement** : appliquez des documents choisis aux fichiers gérés, restaurez une génération antérieure ou téléchargez l'archive documentaire.
7. **Workflow multi-agents** (`/projects/:id/agents`) : exécution, classification du projet et des fichiers, trace et rapport de vérification.

Pages : tableau de bord `/`, projets `/projects`, détail `/projects/:id`, import `/upload`, paramètres `/settings` (lecture seule : état du backend et fournisseur IA).

Documents produits par la génération déterministe : `README.md`, `docs/architecture.md`, `docs/api.md`, `docs/dependencies.md`, `docs/configuration.md`, `docs/analysis-report.md`, `docs/modules.md`, `modules/<fichier>.md` (un par module avec symboles), `docs/installation.md` (si un manifeste est détecté) et `openapi.yaml` (si des endpoints sont détectés).

## CLI `ada`

Disponible après `python -m pip install -e .`.

| Commande | Rôle |
|---|---|
| `ada scan <projet> [--json]` | Inventorie et analyse un projet |
| `ada generate <projet> --output <dossier> [--force]` | Génère la documentation déterministe |
| `ada check <projet> --docs <dossier>` | Vérifie fraîcheur, liens relatifs et OpenAPI (code 1 en cas d'écart) |
| `ada export --docs <dossier> --output <fichier.zip>` | Exporte un dossier documentaire en ZIP |
| `ada watch <projet> --output <dossier> [--interval 1] [--debounce 2]` | Régénère après une période calme |
| `ada agents <projet> [--output <dossier>] [--force] [--json]` | Exécute le workflow multi-agents |

```powershell
ada scan .
ada generate . --output .\ada-docs
ada check . --docs .\ada-docs
ada export --docs .\ada-docs --output .\ada-docs.zip
ada watch . --output .\ada-docs --interval 1 --debounce 2
ada agents . --output .\ada-agents-docs
```

- Le dossier de sortie doit être distinct du dossier source.
- `generate` refuse d'écraser des fichiers existants sans `--force`.
- `watch` s'arrête avec `Ctrl+C` et ignore son propre dossier de sortie s'il est dans le projet.
- Codes de sortie : `0` succès, `1` échec de vérification ou du workflow, `2` erreur d'utilisation ou d'entrée/sortie.

## Workflow multi-agents

Un **orchestrateur** coordonne cinq agents avec état partagé, nouvelles tentatives, isolation des échecs et trace de chaque échange :

| Agent | Rôle | Bloquant |
|---|---|---|
| Analyste | Inventaire, symboles, imports, cycles | oui |
| API | Endpoints, paramètres, OpenAPI | non |
| Classificateur | Type du projet et rôle des fichiers | non |
| Documentaliste | Génère les documents ; enrichissement IA optionnel | oui |
| Vérificateur | Contrôle cohérence et exactitude des documents | non |

Un agent non bloquant en échec rend le workflow `degraded` ; un agent bloquant l'arrête (`failed`). Les 20 dernières exécutions par projet sont conservées. Ce workflow **complète** le pipeline déterministe sans le remplacer.

Réglages : `ADA_AGENT_MAX_RETRIES` (0 à 5, défaut 2) et `ADA_AGENT_BACKOFF_SECONDS` (0 à 10, défaut 0,25). Détails et contrats : [docs/multi-agents.md](docs/multi-agents.md).

## API REST

Documentation interactive : http://localhost:8000/docs.

| Méthode | Route | Description |
|---|---|---|
| GET | `/api/health` | État du backend, fournisseur et mode |
| POST | `/api/projects/upload` | Import d'une archive ZIP |
| GET | `/api/projects` | Liste des projets |
| GET | `/api/dashboard` | Métriques du tableau de bord |
| GET / DELETE | `/api/projects/{id}` | Détail / suppression d'un projet |
| POST | `/api/projects/{id}/analyze` | Met une analyse en file (202) |
| GET | `/api/analyses/{id}` | État d'une analyse |
| GET | `/api/projects/{id}/structure` | Structure analysée |
| POST | `/api/projects/{id}/generate` | Génère la documentation |
| GET | `/api/projects/{id}/documentation[/{doc_id}]` | Liste / contenu des documents |
| GET | `/api/projects/{id}/issues` | Problèmes documentaires |
| GET | `/api/projects/{id}/history` | Historique des générations |
| GET | `/api/projects/{id}/generations/{gen_id}` | Aperçu d'une génération |
| POST | `/api/projects/{id}/generations/{gen_id}/restore` | Restaure un snapshot |
| POST | `/api/projects/{id}/compare` | Compare les deux dernières analyses |
| PATCH | `/api/projects/{id}/changes/{change_id}` | Met à jour le statut d'un écart |
| POST | `/api/projects/{id}/apply` | Applique des documents choisis |
| GET | `/api/projects/{id}/download` | Télécharge l'archive documentaire |
| GET | `/api/agents/pipeline` | Description de l'orchestrateur et des agents |
| POST | `/api/projects/{id}/agents/run` | Exécute le workflow multi-agents |
| GET | `/api/projects/{id}/agents/runs[/{run_id}]` | Historique / détail d'une exécution |

## Configuration

Copiez `.env.example` vers `.env` à la racine. Toutes les valeurs numériques sont validées au démarrage.

| Variable | Défaut | Description |
|---|---|---|
| `ADA_STORAGE` | `./storage` | Dossier des projets, documents et base |
| `ADA_DATABASE_URL` | `sqlite:///./storage/agent.db` | Base SQLAlchemy |
| `ADA_MAX_UPLOAD_BYTES` | `52428800` | Taille max d'un ZIP (1 Kio à 1 Gio) |
| `ADA_MAX_FILES` | `5000` | Fichiers max par archive (1 à 100 000) |
| `ADA_MAX_CONCURRENT_ANALYSES` | `2` | Workers d'analyse (1 à 32) |
| `ADA_MAX_QUEUED_ANALYSES` | `8` | Analyses en attente (1 à 10 000) |
| `ADA_CORS_ORIGINS` | `http://localhost:5173` | Origines autorisées, séparées par des virgules |
| `ADA_LLM_PROVIDER` | `none` | `none`, `ollama` ou `cloud` |
| `OLLAMA_URL` / `OLLAMA_MODEL` | `http://localhost:11434` / `llama3.1` | Réglages Ollama |
| `LLM_API_URL` / `LLM_API_KEY` / `LLM_MODEL` | vide | API compatible OpenAI |
| `ADA_LLM_TIMEOUT_SECONDS` | `180` | Délai d'appel LLM (1 à 300) |
| `ADA_LLM_MAX_RETRIES` | `2` | Relances LLM (0 à 3 ; réseau, 429, 5xx) |
| `ADA_LLM_MAX_CONTEXT_CHARS` | `20000` | Contexte envoyé au LLM (1 000 à 100 000) |
| `ADA_AGENT_MAX_RETRIES` | `2` | Relances des agents (0 à 5) |
| `ADA_AGENT_BACKOFF_SECONDS` | `0.25` | Attente initiale entre relances (0 à 10) |
| `ADA_AGENT_TIMEOUT_SECONDS` | `180` | Délai maximal par agent (0,1 à 600 s) |
| `ADA_CLASSIFIER_MIN_CONFIDENCE` | `0.65` | Seuil de confiance; sous ce seuil, règles statiques conservées |

## Fournisseurs IA

Par défaut `ADA_LLM_PROVIDER=none` : aucune dépendance externe.

- **Ollama** : `ADA_LLM_PROVIDER=ollama`, `OLLAMA_URL`, `OLLAMA_MODEL`.
- **API compatible OpenAI** : `ADA_LLM_PROVIDER=cloud`, `LLM_API_URL` (URL complète de l'endpoint chat), `LLM_API_KEY`, `LLM_MODEL`.

Les clés restent côté serveur et ne sont jamais renvoyées au frontend. Le LLM reçoit uniquement des faits extraits (symboles, signatures, chemins et métadonnées), traités comme données non fiables, et répond en JSON. Une réponse mal formée ou un fournisseur indisponible déclenche le repli déterministe et un avertissement. Le workflow multi-agents enrichit au plus 15 modules et classe jusqu’à 30 fichiers par IA; les autres fichiers gardent leur classification statique.

## Analyse et sécurité

- **Langages** : Python via `ast` ; JavaScript, TypeScript, PHP, Java, C#, Go, Rust et Ruby via Tree-sitter quand la grammaire et la syntaxe sont disponibles, avec repli et limites signalés. HTML, CSS, SCSS et SQL sont seulement inventoriés.
- **Limite Tree-sitter** : 128 Kio par fichier (protection contre des crashs natifs sur des bundles tiers).
- **Ignorés** : liens symboliques, secrets (`.env`, clés, `credentials`…), caches usuels, `node_modules`, `.venv`, `dist`, `build`, fichiers de plus de 2 Mio, bundles JavaScript minifiés.
- **Routes** : AST Python (FastAPI, Flask, URL Django), motifs ciblés pour JavaScript et PHP. Les schémas de requête/réponse et codes HTTP restent inconnus tant que le code ne les établit pas ; une route Django sans méthode déductible est signalée dans l'extension OpenAPI au lieu d'être inventée.
- **OpenAPI** : contrôle structurel, et validation par `openapi-spec-validator` quand il est installé.
- **Import ZIP** : traversées, types spéciaux et archives chiffrées refusés. Le code importé n'est jamais exécuté.

### Contrainte de dépendance Tree-sitter

`tree-sitter` est volontairement limité à `>=0.23,<0.26` : la version 0.26.0 associée à `tree-sitter-language-pack` 0.13 provoque un plantage natif (segfault). Ne relâchez pas cette contrainte sans retester l'analyse d'un projet multi-langage.

## Docker Compose

```powershell
Copy-Item .env.example .env
docker compose config
docker compose up -d --build --wait
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest http://localhost:8080/
docker compose down
```

Les données persistent dans le volume Docker `ada_storage`. Le service frontend est exposé au port 8080 par défaut (`FRONTEND_PORT` peut le modifier).

## Évaluation, tests et CI

```powershell
python eval.py
python -m ruff check .
python -m mypy backend/app
python -m pytest --cov=backend/app --cov-report=term --cov-fail-under=95 backend/tests -q
npm test --prefix frontend
npm exec --prefix frontend -- tsc --noEmit
npm run build --prefix frontend
```

`metrics.json` conserve les mesures d’évaluation (27 cas vérifiés sur 27; détails et limites dans `docs/semaine2.md`). Les traces brutes sont dans `docs/traces/`. La CI contrôle backend, frontend, paquet installable et images Docker; elle exige 95 % de couverture. Dernière mesure locale : 83,59 %, donc le contrôle de couverture échoue encore (`docs/traces/blocG_coverage.txt`). Le statut CI GitHub de ce commit n’a pas été vérifié.

Dernière validation : backend 75 réussis, 1 ignoré; frontend 15 tests Vitest, TypeScript et build réussis. Docker Compose a réussi son healthcheck et le parcours E2E complet; traces `docs/traces/blocG_*.txt`. Le LLM local a produit huit réponses JSON valides sur huit, mais le workflow FastAPI a échoué et le workflow React a signalé trois alertes (`docs/semaine6.md`).

## Limites connues

- Pas d'authentification, d'isolation entre utilisateurs ni de migrations de base : usage **local, mono-utilisateur et de confiance** uniquement. Ne l'exposez pas publiquement.
- Exécutez l'application en **processus unique** : la file d'analyses réside dans SQLite.
- Une analyse interrompue repart du scan complet au redémarrage ; l'incrémental réutilise les extractions mais relit les fichiers pour recalculer leurs empreintes.
- Le workflow multi-agents est **synchrone** dans la requête HTTP; les appels d'agents ont un timeout configurable. Les essais Ollama réels sont lents et comprennent un échec FastAPI ainsi que trois alertes React.
- Le LLM est facultatif. Les mesures réelles, leurs limites et les tests de repli figurent dans `docs/semaine6.md`.
- La comparaison et le diagnostic d'obsolescence sont **heuristiques** ; la fraîcheur du tableau de bord se fonde sur les dates.
- Les snapshots créés avant l'introduction de la restauration ne sont pas restaurables.
- HTML, CSS, SCSS et SQL sont inventoriés sans extraction sémantique.

## Documentation complémentaire

- [État du projet](STATUS.md)
- [Architecture](docs/architecture.md)
- [Workflow multi-agents](docs/multi-agents.md)
- [Guide utilisateur](docs/user_guide.md)
- [Installation](docs/installation.md) · [Développement](docs/development.md) · [Tests](docs/testing.md) · [Déploiement](docs/deployment.md)

# AI Documentation Agent

Application locale d'**inventaire et de documentation technique par analyse statique**. Vous importez une archive ZIP de code source, l'application l'analyse sans jamais exécuter son contenu, puis génère une documentation Markdown / Mermaid / OpenAPI et détecte les écarts entre deux analyses.

Le mode **déterministe** (par défaut) fonctionne sans aucun service externe. Ollama ou une API compatible OpenAI peuvent être activés côté serveur pour ajouter des explications complémentaires, toujours signalées comme « générées par IA ».

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Lancement et arrêt](#lancement-et-arrêt)
- [Utilisation de l'interface](#utilisation-de-linterface)
- [CLI `ada`](#cli-ada)
- [Workflow multi-agents](#workflow-multi-agents)
- [API REST](#api-rest)
- [Configuration](#configuration)
- [Fournisseurs IA](#fournisseurs-ia)
- [Analyse et sécurité](#analyse-et-sécurité)
- [Tests et CI](#tests-et-ci)
- [Limites connues](#limites-connues)
- [Documentation complémentaire](#documentation-complémentaire)

## Fonctionnalités

- **Import ZIP sécurisé** : refus des traversées de chemin, des fichiers spéciaux et des archives chiffrées.
- **Analyse statique multi-langage** : AST Python natif, Tree-sitter pour JavaScript, TypeScript, PHP, Java, C#, Go, Rust et Ruby.
- **Détection de routes** FastAPI, Flask, Django, Express et Laravel, avec génération d'une spécification **OpenAPI** validée.
- **Graphe d'imports** internes, références non résolues et détection de **cycles**.
- **Détection de frameworks** fondée sur les dépendances déclarées et les imports réels.
- **Classification du projet et des fichiers** : type d’application et rôle de chaque fichier, avec indices et confiance; l’IA est facultative.
- **Génération documentaire** : README, architecture (Mermaid), modules, API, dépendances, configuration, rapport d'analyse.
- **Snapshots et restauration** de chaque génération.
- **Comparaison de deux analyses** avec diagnostic des documents obsolètes et statuts de suivi des écarts.
- **File d'analyses persistante** (SQLite) avec pool de workers et reprise après redémarrage.
- **Analyse incrémentale** : les extractions des fichiers inchangés sont réutilisées.
- **Workflow multi-agents** : orchestrateur + 5 agents spécialisés, avec classification IA optionnelle et traçage complet.
- **CLI `ada`** : `scan`, `generate`, `check`, `export`, `watch`, `agents`.
- **Interface React** : tableau de bord, projets, import, suivi d'analyse, aperçu/restauration, page multi-agents, mode sombre.

## Architecture

```mermaid
flowchart LR
  Browser[React + Vite] -->|Axios /api| API[FastAPI]
  CLI[CLI ada] --> Scanner
  API --> SQLite[(SQLite / SQLAlchemy)]
  API --> Scanner[Scanner : AST + Tree-sitter + SHA-256]
  API --> MA[Workflow multi-agents]
  MA --> Scanner
  Scanner --> Generator[Générateurs Markdown / Mermaid / OpenAPI]
  API -. configuration serveur .-> LLM[Ollama ou API compatible OpenAI]
```

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py            # API FastAPI, file d'analyses, génération des documents
│   │   ├── scanner.py         # Analyse statique (AST, Tree-sitter, routes, imports)
│   │   ├── cli.py             # Commande `ada`
│   │   ├── config.py          # Variables d'environnement validées
│   │   ├── models.py          # Modèles SQLAlchemy
│   │   ├── agents/            # Fournisseurs LLM (Ollama, cloud) et prompts
│   │   └── multiagent/        # Orchestrateur, agents, état partagé, traçage, routes
│   ├── fixtures/demo_project/ # Projet d'exemple pour les tests
│   └── tests/                 # Tests pytest
├── frontend/                  # React 18 + Vite + Tailwind + Vitest
├── docs/                      # Documentation du projet
├── start.ps1 / start.bat      # Lancement Windows (backend + frontend)
├── stop.ps1 / stop.bat        # Arrêt Windows
└── pyproject.toml             # Paquet Python et commande `ada`
```

Les archives importées sont extraites dans `storage/projects/<uuid>` ; les documents générés sont écrits dans `storage/generated_docs/<uuid>`. **Le dépôt importé n'est jamais modifié.**

## Prérequis

- Python 3.11 ou supérieur
- Node.js 20 ou supérieur, avec npm
- Windows 10/11 pour les scripts `start`/`stop` fournis. Le backend, le frontend et la CLI sont du code portable ; sous Linux ou macOS, lancez simplement les commandes manuelles (voir ci-dessous).

## Installation

À la racine du projet.

**PowerShell (Windows) :**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
Set-Location frontend
npm ci
Set-Location ..
```

**Bash (Linux / macOS) :**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m pip install -e .
cp .env.example .env
cd frontend && npm ci && cd ..
```

> `python -m pip install -e .` installe la commande `ada`. Le fichier `.env` est lu **à la racine du projet**.

## Lancement et arrêt

### Méthode automatique (Windows)

```powershell
.\start.ps1      # PowerShell
start.bat        # CMD
```

Chaque script ouvre deux fenêtres : le backend (port 8000) et le frontend (port 5173). Pour arrêter : `.\stop.ps1` / `stop.bat`, ou fermez les fenêtres.

> ⚠️ `stop.bat` termine **tous** les processus `python.exe` et `node.exe` de la session. Fermez plutôt les fenêtres si d'autres programmes Python ou Node tournent.

### Méthode manuelle

Terminal 1, depuis la racine :

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

(Linux/macOS : `python -m uvicorn app.main:app --app-dir backend --reload --port 8000`)

Terminal 2 :

```powershell
Set-Location frontend
npm run dev
```

| Service | URL |
|---|---|---|---|
| Application | http://localhost:5173 |
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |

Arrêt manuel : `Ctrl+C` dans chaque terminal.

> Le serveur de développement Vite écoute sur `0.0.0.0` (`npm run dev` utilise `--host 0.0.0.0`) : il est donc joignable depuis le réseau local. L'application n'a pas d'authentification, n'utilisez pas ce mode sur un réseau non fiable.

## Utilisation de l'interface

1. Démarrez le backend et le frontend.
2. **Import** (`/upload`) : déposez une archive ZIP (50 Mio, 5 000 fichiers et 2 Mio par fichier par défaut).
3. **Analyse** : lancez-la depuis la page du projet ; l'état d'avancement est suivi en direct.
4. **Génération** : produisez puis consultez README, architecture Mermaid, modules, API et OpenAPI.
5. **Comparaison** des deux analyses les plus récentes, avec suivi du statut de chaque écart (`nouveau`, `à examiner`, `accepté`, `corrigé`, `ignoré`, `résolu`).
6. **Application / restauration / téléchargement** : appliquez des documents choisis aux fichiers gérés, restaurez une génération antérieure ou téléchargez l'archive documentaire.
7. **Workflow multi-agents** (`/projects/:id/agents`) : exécution, classification du projet et des fichiers, trace et rapport de vérification.

Pages : tableau de bord `/`, projets `/projects`, détail `/projects/:id`, import `/upload`, paramètres `/settings` (lecture seule : état du backend et fournisseur IA).

Documents produits par la génération déterministe : `README.md`, `docs/architecture.md`, `docs/api.md`, `docs/dependencies.md`, `docs/configuration.md`, `docs/analysis-report.md`, `docs/modules.md`, `modules/<fichier>.md` (un par module avec symboles), `docs/installation.md` (si un manifeste est détecté) et `openapi.yaml` (si des endpoints sont détectés).

## CLI `ada`

Disponible après `python -m pip install -e .`.

| Commande | Rôle |
|---|---|
| `ada scan <projet> [--json]` | Inventorie et analyse un projet |
| `ada generate <projet> --output <dossier> [--force]` | Génère la documentation déterministe |
| `ada check <projet> --docs <dossier>` | Vérifie fraîcheur, liens relatifs et OpenAPI (code 1 en cas d'écart) |
| `ada export --docs <dossier> --output <fichier.zip>` | Exporte un dossier documentaire en ZIP |
| `ada watch <projet> --output <dossier> [--interval 1] [--debounce 2]` | Régénère après une période calme |
| `ada agents <projet> [--output <dossier>] [--force] [--json]` | Exécute le workflow multi-agents |

```powershell
ada scan .
ada generate . --output .\ada-docs
ada check . --docs .\ada-docs
ada export --docs .\ada-docs --output .\ada-docs.zip
ada watch . --output .\ada-docs --interval 1 --debounce 2
ada agents . --output .\ada-agents-docs
```

- Le dossier de sortie doit être distinct du dossier source.
- `generate` refuse d'écraser des fichiers existants sans `--force`.
- `watch` s'arrête avec `Ctrl+C` et ignore son propre dossier de sortie s'il est dans le projet.
- Codes de sortie : `0` succès, `1` échec de vérification ou du workflow, `2` erreur d'utilisation ou d'entrée/sortie.

## Workflow multi-agents

Un **orchestrateur** coordonne cinq agents avec état partagé, nouvelles tentatives, isolation des échecs et trace de chaque échange :

| Agent | Rôle | Bloquant |
|---|---|---|
| Analyste | Inventaire, symboles, imports, cycles | oui |
| API | Endpoints, paramètres, OpenAPI | non |
| Classificateur | Type du projet et rôle des fichiers | non |
| Documentaliste | Génère les documents ; enrichissement IA optionnel | oui |
| Vérificateur | Contrôle cohérence et exactitude des documents | non |

Un agent non bloquant en échec rend le workflow `degraded` ; un agent bloquant l'arrête (`failed`). Les 20 dernières exécutions par projet sont conservées. Ce workflow **complète** le pipeline déterministe sans le remplacer.

Réglages : `ADA_AGENT_MAX_RETRIES` (0 à 5, défaut 2) et `ADA_AGENT_BACKOFF_SECONDS` (0 à 10, défaut 0,25). Détails et contrats : [docs/multi-agents.md](docs/multi-agents.md).

## API REST

Documentation interactive : http://localhost:8000/docs.

| Méthode | Route | Description |
|---|---|---|
| GET | `/api/health` | État du backend, fournisseur et mode |
| POST | `/api/projects/upload` | Import d'une archive ZIP |
| GET | `/api/projects` | Liste des projets |
| GET | `/api/dashboard` | Métriques du tableau de bord |
| GET / DELETE | `/api/projects/{id}` | Détail / suppression d'un projet |
| POST | `/api/projects/{id}/analyze` | Met une analyse en file (202) |
| GET | `/api/analyses/{id}` | État d'une analyse |
| GET | `/api/projects/{id}/structure` | Structure analysée |
| POST | `/api/projects/{id}/generate` | Génère la documentation |
| GET | `/api/projects/{id}/documentation[/{doc_id}]` | Liste / contenu des documents |
| GET | `/api/projects/{id}/issues` | Problèmes documentaires |
| GET | `/api/projects/{id}/history` | Historique des générations |
| GET | `/api/projects/{id}/generations/{gen_id}` | Aperçu d'une génération |
| POST | `/api/projects/{id}/generations/{gen_id}/restore` | Restaure un snapshot |
| POST | `/api/projects/{id}/compare` | Compare les deux dernières analyses |
| PATCH | `/api/projects/{id}/changes/{change_id}` | Met à jour le statut d'un écart |
| POST | `/api/projects/{id}/apply` | Applique des documents choisis |
| GET | `/api/projects/{id}/download` | Télécharge l'archive documentaire |
| GET | `/api/agents/pipeline` | Description de l'orchestrateur et des agents |
| POST | `/api/projects/{id}/agents/run` | Exécute le workflow multi-agents |
| GET | `/api/projects/{id}/agents/runs[/{run_id}]` | Historique / détail d'une exécution |

## Configuration

Copiez `.env.example` vers `.env` à la racine. Toutes les valeurs numériques sont validées au démarrage.

| Variable | Défaut | Description |
|---|---|---|
| `ADA_STORAGE` | `./storage` | Dossier des projets, documents et base |
| `ADA_DATABASE_URL` | `sqlite:///./storage/agent.db` | Base SQLAlchemy |
| `ADA_MAX_UPLOAD_BYTES` | `52428800` | Taille max d'un ZIP (1 Kio à 1 Gio) |
| `ADA_MAX_FILES` | `5000` | Fichiers max par archive (1 à 100 000) |
| `ADA_MAX_CONCURRENT_ANALYSES` | `2` | Workers d'analyse (1 à 32) |
| `ADA_MAX_QUEUED_ANALYSES` | `8` | Analyses en attente (1 à 10 000) |
| `ADA_CORS_ORIGINS` | `http://localhost:5173` | Origines autorisées, séparées par des virgules |
| `ADA_LLM_PROVIDER` | `none` | `none`, `ollama` ou `cloud` |
| `OLLAMA_URL` / `OLLAMA_MODEL` | `http://localhost:11434` / `llama3.1` | Réglages Ollama |
| `LLM_API_URL` / `LLM_API_KEY` / `LLM_MODEL` | vide | API compatible OpenAI |
| `ADA_LLM_TIMEOUT_SECONDS` | `180` | Délai d'appel LLM (1 à 300) |
| `ADA_LLM_MAX_RETRIES` | `2` | Relances LLM (0 à 3 ; réseau, 429, 5xx) |
| `ADA_LLM_MAX_CONTEXT_CHARS` | `20000` | Contexte envoyé au LLM (1 000 à 100 000) |
| `ADA_AGENT_MAX_RETRIES` | `2` | Relances des agents (0 à 5) |
| `ADA_AGENT_BACKOFF_SECONDS` | `0.25` | Attente initiale entre relances (0 à 10) |
| `ADA_AGENT_TIMEOUT_SECONDS` | `180` | Délai maximal par agent (0,1 à 600 s) |
| `ADA_CLASSIFIER_MIN_CONFIDENCE` | `0.65` | Seuil de confiance; sous ce seuil, règles statiques conservées |

## Fournisseurs IA

Par défaut `ADA_LLM_PROVIDER=none` : aucune dépendance externe.

- **Ollama** : `ADA_LLM_PROVIDER=ollama`, `OLLAMA_URL`, `OLLAMA_MODEL`.
- **API compatible OpenAI** : `ADA_LLM_PROVIDER=cloud`, `LLM_API_URL` (URL complète de l'endpoint chat), `LLM_API_KEY`, `LLM_MODEL`.

Les clés restent côté serveur et ne sont jamais renvoyées au frontend. Le LLM reçoit uniquement des faits extraits (symboles, signatures, chemins et métadonnées), traités comme données non fiables, et répond en JSON. Une réponse mal formée ou un fournisseur indisponible déclenche le repli déterministe et un avertissement. Le workflow multi-agents enrichit au plus 15 modules et classe jusqu’à 30 fichiers par IA; les autres fichiers gardent leur classification statique.

## Analyse et sécurité

- **Langages** : Python via `ast` ; JavaScript, TypeScript, PHP, Java, C#, Go, Rust et Ruby via Tree-sitter quand la grammaire et la syntaxe sont disponibles, avec repli et limites signalés. HTML, CSS, SCSS et SQL sont seulement inventoriés.
- **Limite Tree-sitter** : 128 Kio par fichier (protection contre des crashs natifs sur des bundles tiers).
- **Ignorés** : liens symboliques, secrets (`.env`, clés, `credentials`…), caches usuels, `node_modules`, `.venv`, `dist`, `build`, fichiers de plus de 2 Mio, bundles JavaScript minifiés.
- **Routes** : AST Python (FastAPI, Flask, URL Django), motifs ciblés pour JavaScript et PHP. Les schémas de requête/réponse et codes HTTP restent inconnus tant que le code ne les établit pas ; une route Django sans méthode déductible est signalée dans l'extension OpenAPI au lieu d'être inventée.
- **OpenAPI** : contrôle structurel, et validation par `openapi-spec-validator` quand il est installé.
- **Import ZIP** : traversées, types spéciaux et archives chiffrées refusés. Le code importé n'est jamais exécuté.

### Contrainte de dépendance Tree-sitter

`tree-sitter` est volontairement limité à `>=0.23,<0.26` : la version 0.26.0 associée à `tree-sitter-language-pack` 0.13 provoque un plantage natif (segfault). Ne relâchez pas cette contrainte sans retester l'analyse d'un projet multi-langage.

## Docker Compose

```powershell
Copy-Item .env.example .env
docker compose config
docker compose up -d --build --wait
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest http://localhost:8080/
docker compose down
```

Les données persistent dans le volume Docker `ada_storage`. Le service frontend est exposé au port 8080 par défaut (`FRONTEND_PORT` peut le modifier).

## Évaluation, tests et CI

```powershell
python eval.py
python -m ruff check .
python -m mypy backend/app
python -m pytest --cov=backend/app --cov-report=term --cov-fail-under=95 backend/tests -q
npm test --prefix frontend
npm exec --prefix frontend -- tsc --noEmit
npm run build --prefix frontend
```

`metrics.json` conserve les mesures d’évaluation (27 cas vérifiés sur 27; détails et limites dans `docs/semaine2.md`). Les traces brutes sont dans `docs/traces/`. La CI contrôle backend, frontend, paquet installable et images Docker; elle exige 95 % de couverture. Dernière mesure locale : 83,59 %, donc le contrôle de couverture échoue encore (`docs/traces/blocG_coverage.txt`). Le statut CI GitHub de ce commit n’a pas été vérifié.

Dernière validation : backend 75 réussis, 1 ignoré; frontend 15 tests Vitest, TypeScript et build réussis. Docker Compose a réussi son healthcheck et le parcours E2E complet; traces `docs/traces/blocG_*.txt`. Le LLM local a produit huit réponses JSON valides sur huit, mais le workflow FastAPI a échoué et le workflow React a signalé trois alertes (`docs/semaine6.md`).

## Limites connues

- Pas d'authentification, d'isolation entre utilisateurs ni de migrations de base : usage **local, mono-utilisateur et de confiance** uniquement. Ne l'exposez pas publiquement.
- Exécutez l'application en **processus unique** : la file d'analyses réside dans SQLite.
- Une analyse interrompue repart du scan complet au redémarrage ; l'incrémental réutilise les extractions mais relit les fichiers pour recalculer leurs empreintes.
- Le workflow multi-agents est **synchrone** dans la requête HTTP; les appels d'agents ont un timeout configurable. Les essais Ollama réels sont lents et comprennent un échec FastAPI ainsi que trois alertes React.
- Le LLM est facultatif. Les mesures réelles, leurs limites et les tests de repli figurent dans `docs/semaine6.md`.
- La comparaison et le diagnostic d'obsolescence sont **heuristiques** ; la fraîcheur du tableau de bord se fonde sur les dates.
- Les snapshots créés avant l'introduction de la restauration ne sont pas restaurables.
- HTML, CSS, SCSS et SQL sont inventoriés sans extraction sémantique.

## Documentation complémentaire

- [État du projet](STATUS.md)
- [Architecture](docs/architecture.md)
- [Workflow multi-agents](docs/multi-agents.md)
- [Guide utilisateur](docs/user_guide.md)
- [Installation](docs/installation.md) · [Développement](docs/development.md) · [Tests](docs/testing.md) · [Déploiement](docs/deployment.md)


## Binôme et répartition des tâches T1 à T15

Le dossier pédagogique répartit cadrage et maquette à Elhamss Med Mounir, dataset et consolidation à Salah Mouad. Pour T5 à T15, l’auteur Git des commits de cette session est `med mounir`; cette attribution reflète les métadonnées du dépôt et ne mesure pas le temps passé.

| Tâche | Contenu réalisé | Responsable | Preuve |
|---|---|---|---|
| T1 | Cadrage et descriptif | Elhamss Med Mounir (répartition pédagogique) | `docs/semaine1/1-descriptif.md`; preuve de contribution à fournir par le membre A |
| T2 | Jeu de données et réponses attendues | Salah Mouad (répartition pédagogique) | `data/tests/cases.json`; preuve de contribution à fournir par le membre B |
| T3 | Maquette et architecture | Elhamss Med Mounir (répartition pédagogique) | `docs/semaine1/3-maquette.md`; preuve de contribution à fournir par le membre A |
| T4 | Pipeline et consolidation | Salah Mouad (répartition pédagogique) | `docs/semaine1/4-pipeline.md`; preuve de contribution à fournir par le membre B |
| T5 | Correction du workflow multi-agents | `med mounir` (auteur Git) | `backend/app/multiagent/`; commit `e895b9f` |
| T6 | Délais et gestion des erreurs LLM | `med mounir` (auteur Git) | `backend/app/config.py`, `docs/semaine6.md`; commit `19ef4a0` |
| T7 | Tests et robustesse backend | `med mounir` (auteur Git) | `backend/tests/`; commit `45a665a` |
| T8 | Évaluation et corpus réel | `med mounir` (auteur Git) | `data/sample/SOURCES.md`, `docs/semaine2.md`; commit `e895b9f` |
| T9 | Ruff et typage statique | `med mounir` (auteur Git) | `docs/traces/blocB_ruff.txt`, `blocB_mypy.txt`; commit `a6bc849` |
| T10 | CI | `med mounir` (auteur Git) | `.github/workflows/ci.yml`; commit `a6bc849` |
| T11 | Paquet et CLI installables | `med mounir` (auteur Git) | `docs/traces/ci_fix_wheel_install.txt`, `ci_fix_ada_help.txt` |
| T12 | Docker et parcours conteneurisé | `med mounir` (auteur Git) | `docs/traces/blocG_e2e.txt`; commit `45a665a` |
| T13 | Essais Ollama | `med mounir` (auteur Git) | `docs/traces/blocF_summary.json`; commit `19ef4a0` |
| T14 | Mesures et rapport | `med mounir` (auteur Git) | `docs/RAPPORT_FINAL.md`, `docs/traces/` |
| T15 | Préparation de la soutenance | `med mounir` (auteur Git) | `docs/SOUTENANCE.md`, `docs/PREPARATION_ORAL.md` |

Voir [docs/semaine1/4-pipeline.md](docs/semaine1/4-pipeline.md) et [docs/RAPPORT_FINAL.md](docs/RAPPORT_FINAL.md).
