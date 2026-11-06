# AI Documentation Agent

Application locale d'inventaire et de documentation technique par analyse statique. Les archives sont traitées sans exécution du code importé. Le mode déterministe fonctionne sans service externe; Ollama et une API compatible OpenAI sont disponibles en configuration serveur pour des explications complémentaires.

## Prérequis

- Windows 10/11, Python 3.11+ et Node.js 20+.
- npm doit être disponible dans le terminal.

## Installation PowerShell

À la racine du projet :

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
Set-Location frontend
npm install
Set-Location ..
```

## Lancement

### Méthode automatique (recommandée)

**PowerShell :**
```powershell
.\start.ps1
```

**CMD :**
```cmd
start.bat
```

### Méthode manuelle

Dans un terminal PowerShell, depuis la racine :

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

Dans un second terminal :

```powershell
Set-Location frontend
npm run dev
```

Ouvrez http://localhost:5173. Swagger : http://localhost:8000/docs.

## Arrêt

**PowerShell :**
```powershell
.\stop.ps1
```

**CMD :**
```cmd
stop.bat
```

**Manuel :** Appuyez sur `Ctrl+C` dans chaque terminal.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
Set-Location frontend
npm test
npm run build
```

## CLI

Après installation avec `python -m pip install -e .`, la commande `ada` expose le scanner et la génération déterministe. Les documents sont écrits dans un dossier de sortie dédié; `generate` refuse de remplacer les fichiers existants sans `--force`.

```powershell
ada scan .
ada generate . --output .\ada-docs
ada check . --docs .\ada-docs
ada export --docs .\ada-docs --output .\ada-docs.zip
ada watch . --output .\ada-docs --interval 1 --debounce 2
ada agents . --output .\ada-agents-docs
```

La surveillance est interrompue avec Ctrl+C et ignore son propre dossier de sortie lorsque celui-ci se trouve dans le projet.

## Workflow multi-agents

Un orchestrateur coordonne quatre agents spécialisés (Analyste, API, Documentaliste, Vérificateur) avec état partagé, nouvelles tentatives, isolation des échecs et trace de chaque échange. Il complète le pipeline déterministe, qui reste disponible. Lancez-le depuis le bouton « Workflow multi-agents » d'un projet ou avec `ada agents`. Détails, contrats et limites : [docs/multi-agents.md](docs/multi-agents.md). Réglages : `ADA_AGENT_MAX_RETRIES` (0 à 5) et `ADA_AGENT_BACKOFF_SECONDS` (0 à 10).

## Développement et CI

Voir [STATUS.md](STATUS.md) pour l'état du projet, [le guide de développement](docs/development.md), [les commandes de test](docs/testing.md) et [les notes de déploiement](docs/deployment.md). Le workflow `.github/workflows/ci.yml` valide le backend, le frontend et la fraîcheur des documents de la fixture.

## Fournisseurs IA

Par défaut `ADA_LLM_PROVIDER=none`, et la génération déterministe fonctionne sans service externe. Pour Ollama, définissez `ADA_LLM_PROVIDER=ollama`, `OLLAMA_URL` et `OLLAMA_MODEL`. Pour une API chat compatible OpenAI, définissez `ADA_LLM_PROVIDER=cloud`, `LLM_API_URL` (URL complète de l'endpoint chat), `LLM_API_KEY` et `LLM_MODEL`. Les clés restent côté serveur. Lorsqu'un fournisseur est configuré, le backend lui demande des explications JSON limitées aux faits extraits, ajoute les textes retenus aux modules, et indique le fournisseur; les réponses mal formées ou indisponibles déclenchent le fallback déterministe et un avertissement.

Les délais et retries sont configurés par `ADA_LLM_TIMEOUT_SECONDS` (1 à 300 secondes), `ADA_LLM_MAX_RETRIES` (0 à 3, uniquement pour erreurs réseau/429/5xx) et `ADA_LLM_MAX_CONTEXT_CHARS` (1 000 à 100 000 caractères).

## Analyse et sécurité

Python est analysé avec `ast`; JavaScript, TypeScript, PHP, Java, C#, Go, Rust et Ruby utilisent Tree-sitter lorsque leur grammaire et leur syntaxe sont disponibles, avec des limites signalées. Pour protéger le processus contre certains crashes natifs rencontrés sur des bundles tiers, Tree-sitter est limité à 128 Kio par fichier; les fichiers plus grands utilisent le repli adapté au langage. HTML, CSS, SCSS et SQL sont inventoriés par langage, sans extraction sémantique. Les liens symboliques, secrets, caches usuels, fichiers de plus de 2 Mio et répertoires de dépendances compilées sont ignorés. L'import ZIP refuse les traversées, les types de fichiers spéciaux et les archives chiffrées; le code importé n'est jamais exécuté.

Les routes sont repérées par AST Python (FastAPI/Flask et URL Django), et motifs ciblés JavaScript/PHP. Les paramètres de chemin sont publiés dans OpenAPI comme chaînes obligatoires; les schémas de requête/réponse et les codes HTTP restent inconnus tant que le code ne les établit pas. Une route Django dont la méthode n'est pas déductible est signalée dans l'extension OpenAPI et n'est pas convertie en opération inventée. Les fichiers OpenAPI sont contrôlés structurellement et validés par `openapi-spec-validator` quand cette dépendance est installée.

## Dépendances Tree-sitter

`tree-sitter` est volontairement limité à `>=0.23,<0.26` : la version 0.26.0 associée à `tree-sitter-language-pack` 0.13 provoque un plantage natif (segfault) du processus lors de l'analyse. Ne relâchez pas cette contrainte sans retester l'analyse d'un projet multi-langage.

## Limites actuelles

La comparaison couvre les empreintes de fichiers, symboles/signatures, routes et paramètres détectés; elle ne détecte pas tous les changements sémantiques et le diagnostic de documents obsolètes reste heuristique. Les analyses sont conservées dans SQLite et consommées par un pool de workers lié au cycle de vie du backend; les jobs interrompus reviennent en file au redémarrage et leur scan recommence depuis le début. L'analyse incrémentale réutilise les extractions de fichiers inchangés, mais recalcule leurs empreintes en relisant leur contenu. La génération, l'application et la restauration restent dans `storage/generated_docs/<id>` et ne modifient jamais le dépôt importé. Les snapshots créés après cette version sont restaurables; les anciennes générations sans snapshot ne le sont pas. Les paramètres fournisseur sont configurés via `.env`; les clés ne sont jamais renvoyées au frontend. Les intégrations LLM réelles dépendent de la disponibilité réseau et n'ont pas été testées dans cette session. Le tableau de bord montre l'état des traitements et une estimation de fraîcheur fondée sur les dates, pas une comparaison sémantique complète.

Le frontend utilise React avec Tailwind configuré et des styles complémentaires. Mermaid est chargé à la demande; son moteur produit un chunk important à la compilation. Le build peut afficher un avertissement de taille de chunk supérieur à 500 Ko.
