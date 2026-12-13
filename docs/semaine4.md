# Semaine 4 — intégration continue et version

La CI sépare les contrôles backend, frontend et images Docker. Le job backend exécute Ruff, mypy, pytest avec seuil de couverture 95 %, évaluation, construction du paquet et installation de la roue hors dépôt. Il vérifie aussi `ada --help`, `ada scan`, `ada generate` et `ada check` sur la fixture. Le job frontend installe le lockfile, lance Vitest, TypeScript et Vite. Le build Docker est défini pour les deux images. La dernière mesure locale de couverture est 83,59 % et ne satisfait pas le seuil; voir `docs/traces/blocG_coverage.txt`.

Le statut du workflow GitHub pour le commit courant n'a pas été vérifié. Le remote est configuré; la commande de push est consignée dans `docs/BLOCAGES.md`, mais n'a pas été exécutée. La version et l'étiquette finale sont traitées au bloc J.
