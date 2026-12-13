# État du projet

Application locale d'inventaire et de documentation technique par analyse statique.

## Mesure de départ

- Backend : la commande initiale a rapporté 8 échecs, 50 succès et 1 test ignoré. Les échecs concernaient les attentes obsolètes du workflow à quatre agents et un index de résultat LLM incorrect. Voir `docs/traces/etape0_pytest.txt`.
- Ruff : propre à l’état initial (`docs/traces/etape0_ruff.txt`).
- Frontend : 15 tests Vitest réussis (`docs/traces/etape0_npm_test.txt`) et build réussi (`docs/traces/etape0_build.txt`).

## Fonctionnalités

Scanner multi-langage, API FastAPI, interface React, CLI `ada`, génération déterministe et orchestrateur avec cinq agents : Analyste, API, Classificateur, Documentaliste et Vérificateur.

## Limites mesurées ou à lever

Le workflow est synchrone. La mesure de départ a révélé huit attentes de tests obsolètes. La couverture et les mesures du jeu d’or seront consignées après exécution réelle. Le test contre Ollama sera rapporté selon la disponibilité effective du service.
