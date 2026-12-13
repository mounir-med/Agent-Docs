# État du projet — version de travail 0.3.0

Application locale d'inventaire et de documentation technique par analyse statique.

## Dernières validations disponibles

- Backend : 68 tests réussis, 1 ignoré (`docs/traces/etape6_pytest_final.txt`).
- Ruff : propre (`docs/traces/etape6_ruff.txt`).
- mypy : commande réussie; les erreurs historiques de `app.main`, `app.scanner` et `app.multiagent.agents` sont temporairement ignorées dans la configuration.
- Couverture : 80,37 % (`docs/traces/etape3_coverage_final.txt`), sous la cible de 95 %.
- Frontend : 15 tests Vitest et build réussis à l’étape 0 (`docs/traces/etape0_npm_test.txt`, `etape0_build.txt`).
- Évaluation : 24 cas déclarés, 15 cas mesurés; précision/rappel routes 1,0, fraction des symboles attendus 1,0, documents requis 1,0, score Vérificateur moyen 100/100 et taux workflow 1,0 (`docs/traces/final_eval.txt`).
- Ollama : trois workflows terminés, cinq réponses JSON valides sur cinq; repli déterministe confirmé (`docs/semaine6.md`).
- Docker : `docker compose config` valide; exécution conteneur bloquée par le démon Docker absent.

## Fonctionnalités

Scanner multi-langage, import ZIP sécurisé, API FastAPI, CLI `ada`, interface React, génération déterministe, workflow orchestré avec Analyste, API, Classificateur, Documentaliste et Vérificateur. La configuration par défaut n’appelle aucun LLM.

## Limites à garder visibles

La couverture n’atteint pas 95 %. Le typage mypy de trois modules historiques reste ignoré. Les cas de régression réutilisent les mêmes dossiers avant/après sans mutation; plusieurs contrats d’archive sont seulement déclaratifs. Le modèle a généré des affirmations spéculatives; les explications doivent être relues. Docker n’a pas été exécuté. L’application ne fournit ni authentification ni isolation multi-utilisateur.
