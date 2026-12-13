# Dépôts réels figés pour l'évaluation

Les attentes de `reel-1` à `reel-3` ont été relevées manuellement dans le code et le README de chaque dépôt avant toute exécution de `eval.py` sur ces cas. SHA complets figés; licence MIT déclarée par l'API GitHub et fichier LICENSE inclus.

| Cas | URL | SHA | Licence | Taille du corpus copié |
|---|---|---|---|---:|
| reel-1 — FastAPI | https://github.com/0xTheProDev/fastapi-clean-example | `181bb46cf7f7e7cdb58844ba65020b1a4aadbdc3` | MIT | 37 974 octets |
| reel-2 — Express | https://github.com/render-examples/express-hello-world | `039c34770852fb07cef7f9f0f8534c5de408b207` | MIT | 4 286 octets |
| reel-3 — React + TypeScript | https://github.com/CodingGarden/react-ts-starter | `e268b83beeb99a6a761ef5ceb269dc2c1964753b` | MIT | 7 597 octets |

Total copié : 49 857 octets, mesuré par `scripts/fetch_samples.py` dans `docs/traces/blocD_fetch.txt`. Les répertoires `.git`, les dépendances installées, les fichiers `.env*` et les lockfiles ont été exclus.

La reprise reproductible est `python scripts/fetch_samples.py` (PowerShell ou shell compatible). Le script utilise ces mêmes SHA.

## Attentes manuelles pré-mesure

- `reel-1`: 14 opérations HTTP dans les routeurs `routers/v1/AuthorRouter.py` et `routers/v1/BookRouter.py`; neuf noms de handlers distincts. Framework attendu : FastAPI. Documents : README, architecture, API, modules, rapport d'analyse.
- `reel-2`: `GET /` dans `app.js`; aucun symbole nommé attendu. Framework attendu : Express. Mêmes cinq documents.
- `reel-3`: aucune route HTTP. Symboles principaux `App`, `WrappedApp`, `Home`, `NotFound`. Frameworks attendus : React et Vite. Mêmes cinq documents.

`data/tests/cases.json` a été mis à jour sans lancer le scanner ni `eval.py`. Le commit de ces attentes est référencé dans `docs/semaine2.md`.
