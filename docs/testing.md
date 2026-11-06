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

La CI GitHub Actions répète Ruff, les tests backend/frontend et le build, puis génère la documentation de la fixture, la compare à la source et valide les liens ainsi qu'OpenAPI. Le test de création de lien symbolique est ignoré lorsque les permissions du système ne l'autorisent pas.
