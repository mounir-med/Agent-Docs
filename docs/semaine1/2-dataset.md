# Dataset

Le corpus comprend la fixture interne `backend/fixtures/demo_project`, des mini-projets synthétiques et trois petits dépôts publics sous licence MIT. Les sources, révisions figées et tailles sont dans `data/sample/SOURCES.md`.

Les exemples synthétiques couvrent FastAPI, Flask, Django, Express et Laravel, ainsi que les imports relatifs et les erreurs d’archive. Les secrets sont des chaînes fictives. Les archives traversantes et invalides ne sont utilisées qu’en entrée de test et ne sont pas extraites.

Les réponses attendues figurent dans `data/tests/cases.json`. Les mesures observées sont dans `docs/traces/blocD_eval_after.txt`; le corpus réel copié fait 49 857 octets et reste très petit.
