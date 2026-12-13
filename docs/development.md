# Développement

## Préparation

Installer Python 3.11+, Node.js 20+ et npm. Depuis la racine, créer un environnement virtuel puis installer les dépendances et la commande CLI :

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m pip install -e .
Set-Location frontend
npm ci
```

Copier `.env.example` vers `.env` avant de lancer le backend si une configuration locale est nécessaire. Les clés externes restent dans les variables d'environnement et ne sont jamais transmises au navigateur.

## Lancer en développement

À la racine, dans deux terminaux :

```powershell
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

```powershell
Set-Location frontend
npm run dev
```

Le frontend utilise `/api` et Vite relaie les requêtes au backend. L'API et sa documentation interactive sont exposées sur `http://localhost:8000`.

## CLI

`ada scan`, `ada generate`, `ada check`, `ada watch` et `ada export` fonctionnent sans service LLM. `generate` et `watch` exigent un dossier `--output` explicite. La génération refuse de remplacer des documents existants sans `--force`.

## Données

Les archives importées, résultats SQLite et documents générés sont placés sous `storage/` par défaut. `ADA_STORAGE` permet de rediriger ce répertoire. Les répertoires documentaires sont séparés des sources importées.

## File d'analyses

Les analyses sont persistées dans SQLite puis consommées par un pool asyncio dont la taille suit `ADA_MAX_CONCURRENT_ANALYSES`. Au redémarrage, les tâches en attente ou en cours sont remises en attente; une analyse interrompue repart du scan complet. Les snapshots précédents permettent cependant de réutiliser les extractions syntaxiques des fichiers dont l'empreinte n'a pas changé.


## Commandes de développement

Les cibles Make sont `setup`, `test`, `lint`, `eval` et `docker-up`. Équivalents PowerShell depuis la racine :

```powershell
python -m pip install -r requirements-dev.txt
python -m pip install -e .
npm ci --prefix frontend
python -m pytest backend/tests -q
npm test --prefix frontend
python -m ruff check backend/app backend/tests
python -m mypy backend/app
python eval.py
docker compose up -d --build --wait
```
