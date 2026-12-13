# Semaine 4 — intégration continue et version

La CI sépare les contrôles backend, frontend et images Docker. Le job backend exécute Ruff, mypy, pytest avec seuil de couverture égal à la couverture mesurée actuelle (80 %), l’évaluation, la construction du paquet et l’installation de la roue dans un environnement temporaire. Il vérifie aussi `ada --help`, `ada scan`, `ada generate` et `ada check` sur la fixture. Le job frontend installe le lockfile, lance Vitest et construit Vite.

Un échec CI est consultable dans l’étape correspondante du workflow GitHub Actions. Le code de sortie non nul arrête le job. La version du paquet est passée à 0.3.0; le tag sera posé au gel final.
