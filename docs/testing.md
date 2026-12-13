# Tests et contrôles

Depuis la racine du dépôt :

```powershell
python -m ruff check backend/app backend/tests
python -m pytest backend/tests -q
Set-Location frontend
npm ci
npm test
npm run build
```

La suite backend couvre l'import ZIP, le scanner et les langages Tree-sitter prioritaires, le cache incrémental d'extraction, les routes FastAPI/Flask/Django/Express/Laravel détectées, la génération OpenAPI structurelle, les métriques de dashboard, les snapshots/restauration, la protection contre l'écrasement des éditions manuelles, les statuts d'écart et la CLI. Un parcours backend intégré couvre import, analyse, génération, comparaison, application, restauration et téléchargement. La suite frontend vérifie le dashboard réel, la navigation et la liste des projets, l'import, le suivi d'analyse, l'aperçu/restauration, l'application contrôlée d'un document et la mise à jour du statut d'un écart via API.

La CI GitHub Actions répète `ruff check .`, mypy, pytest avec couverture, Vitest, TypeScript et le build frontend. Elle lance aussi `eval.py`, construit et installe le paquet, vérifie la CLI sur la fixture et construit les deux images Docker. Le seuil est 95 %; la mesure locale actuelle est 83,59 %, donc cette étape échoue encore. Le test de lien symbolique est ignoré uniquement lorsque les permissions du système ne l'autorisent pas.


La mesure actuelle de la suite backend est 68 réussites et 1 test ignoré (`docs/traces/etape6_pytest_final.txt`). Les sorties par étape sont conservées dans `docs/traces/`. Pour l’évaluation : `python eval.py`; les métriques versionnées sont dans `metrics.json`.
