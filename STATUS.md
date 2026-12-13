# État du projet — version 0.3.1 en vérification finale

Application locale d'inventaire et de documentation technique par analyse statique.

## Dernières validations locales

- Backend : 75 tests réussis, 1 ignoré (`docs/traces/blocG_pytest.txt`).
- Ruff : propre (`docs/traces/blocG_ruff.txt`).
- mypy : 23 fichiers vérifiés sans erreur (`docs/traces/blocG_mypy.txt`).
- Couverture du clone frais : 83,26 %, sous le seuil CI de 95 %; le contrôle échoue (`docs/traces/blocJ_coverage.txt`). Le workspace mesurait 83,59 % au bloc G.
- Frontend : 15 tests Vitest, `npx tsc --noEmit` et build Vite réussis (`docs/traces/blocG_vitest.txt`, `blocG_tsc.txt`, `blocG_build.txt`).
- Évaluation : 27 cas mesurés sur 27; `metrics.json` provient du clone frais (`docs/traces/blocJ_eval.txt`), détails et erreurs avant/après dans `docs/semaine2.md`.
- Docker : healthchecks backend/frontend et parcours E2E terminés; score de vérification 100, 24 événements de trace et téléchargement de 11 fichiers (`docs/traces/blocG_e2e.txt`).
- Ollama : 8/8 réponses JSON valides; workflow FastAPI `failed`, Express et React `completed`; React a 3 alertes (`docs/semaine6.md`).

## Limites à garder visibles

La couverture reste sous 95 %. Le statut GitHub Actions de ce commit n'a pas été observé et le commit n'a pas été poussé. Le LLM CPU est lent et ses workflows ne sont pas tous concluants. Le corpus réel est limité à trois petits dépôts totalisant 49 857 octets. L'application ne fournit pas d'authentification ni d'isolation multi-utilisateur.
