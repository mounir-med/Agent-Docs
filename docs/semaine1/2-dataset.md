# Dataset

Le corpus de travail est constitué de la fixture interne `backend/fixtures/demo_project` et de mini-projets synthétiques écrits pour l’évaluation. Aucun dépôt tiers n’est inclus.

Les exemples synthétiques couvrent FastAPI, Flask, Django, Express et Laravel, ainsi que les imports relatifs et les erreurs d’archive. Les secrets sont des chaînes fictives. Les archives traversantes et invalides ne sont utilisées qu’en entrée de test et ne sont pas extraites.

Les réponses attendues figurent dans `data/tests/cases.json`. Les mesures doivent être recalculées avec `python eval.py`; les résultats de cette session sont dans `docs/traces/`.
