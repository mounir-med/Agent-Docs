# Blocages vérifiés

## Couverture

- Mesure exécutée : 80,65 % au bloc C (68 réussis, 1 ignoré). Trace : `docs/traces/blocC_coverage_95.txt`.
- Le seuil demandé de 95 % est configuré; il échoue actuellement. La CI échouera tant que la couverture réelle n'aura pas progressé.
- Reprise : ajouter des tests de comportement pour les branches listées dans `docs/traces/blocC_coverage_initial.txt` et relancer `python -m pytest --cov=backend/app --cov-report=term --cov-fail-under=95 backend/tests -q`.

## Évaluation

- Le test `test_eval` a exécuté une première mesure avant le commit séparé des attentes. La sortie et l'explication sont conservées dans `docs/traces/blocD_pytest.txt` et `docs/semaine2.md`; les attentes n'ont pas été changées à partir de cette sortie.
- L'évaluation finale vérifie 27/27 cas : 14 scans, 9 contrats d'import API et 4 régressions avant/après. Détails : `docs/traces/blocD_eval_after.txt`.

## Revue GitHub Actions

Vérifier que le dernier run GitHub Actions est vert ; coller ici l'URL du run.
