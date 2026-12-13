# Semaine 6 — LLM local et limites

Le modèle réellement utilisé est `qwen2.5:3b` via Ollama local sur CPU. Les traces source sont `llm_valid_fastapi.json`, `llm_valid_express.json` et `llm_react-ts.json`; les valeurs agrégées sont dans `blocF_summary.json`.

Huit réponses sur huit étaient du JSON valide. La latence moyenne d'une réponse était 58,84 s; la plus longue était 103,61 s. Les workflows ont duré 216,92 s pour FastAPI (statut `failed`), 64,30 s pour Express (`completed`) et 209,61 s pour React (`completed`). Le workflow React a signalé trois problèmes de contenu IA. La trace FastAPI n'a pas conservé le détail de l'agent responsable du statut `failed`; ce résultat reste ouvert et n'est pas présenté comme un succès.

Le délai recommandé pour un LLM local lent est 180 s pour `ADA_AGENT_TIMEOUT_SECONDS` et `ADA_LLM_TIMEOUT_SECONDS`. Les valeurs par défaut du code, de `.env.example` et du README sont réglées à 180 s. Le fichier `.env` local de ce poste surcharge `ADA_LLM_TIMEOUT_SECONDS` à 90 s; les mesures réelles ont explicitement exporté les deux valeurs à 180 s. Le test `test_llm_failure_keeps_the_deterministic_documents` vérifie qu'un `TimeoutError` produit un avertissement et garde les documents déterministes. Le test de défauts vérifie les valeurs par défaut. En cas de fournisseur inaccessible, le workflow produit les documents et affiche les erreurs de connexion (`blocF_fallback.txt`). Cet essai a simulé une adresse locale inaccessible (`127.0.0.1:1`); le processus Ollama n'a pas été arrêté.

## Relecture manuelle de cinq explications

Cinq phrases de description ont été relues contre les symboles du prompt ou les sources indiquées par la réponse. Les noms de classes, méthodes et fichiers sont présents dans les sources conservées dans `blocF_manual_review_sources.txt`.

| Module | Phrase examinée | Justification dans le code | Résultat |
|---|---|---|---|
| `test_AuthorRepository.py` | Les tests unitaires exercent le repository des auteurs. | `TestAuthorRepository`, `setUp`, `test_create/delete/get/list/update`. | Justifiée |
| `test_BookRepository.py` | La section décrit un groupe de méthodes de test d'un repository. | `TestBookRepository`, cinq méthodes `test_*`, patch de `Book`. | Justifiée |
| `src/App.tsx` | Les fonctions TypeScript extraites sont décrites. | `App()` et `WrappedApp()` sont déclarées dans le fichier. | Justifiée |
| `src/pages/Home.tsx` | La fonction `Home` est déclarée dans le fichier de page. | `function Home()` est ligne 1. | Justifiée |
| `src/pages/NotFound.tsx` | Le symbole `NotFound` est une fonction dans le dossier pages. | `function NotFound()` est ligne 3. | Justifiée |

Ratio observé sur ces cinq descriptions : 5/5. Il s'agit d'un échantillon; le statut `failed` FastAPI et les trois problèmes de vérification React montrent que ce ratio ne caractérise pas toutes les réponses.

Le test d'injection couvre un README, un commentaire, le nom de fichier et le nom de symbole. Il confirme le nombre de routes, l'API déterministe et OpenAPI inchangés, l'absence de secret `.env` dans les prompts/documents et le rappel que les métadonnées ne sont pas fiables. Les pages de modules et l'inventaire peuvent naturellement refléter un nouveau fichier/symbole.

Le premier essai de script, avant l'ajout du chemin `backend` à `sys.path`, chargeait un module `app` homonyme d'un autre dépôt; ses anciens fichiers `llm_fastapi.json` et `llm_express.json` sont conservés mais exclus des mesures. Un essai détaillé FastAPI a été interrompu et n'est pas compté (`blocF_fastapi_detail.txt`).
