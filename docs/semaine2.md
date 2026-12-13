# Semaine 2 — évaluation avec dépôts réels

Le corpus réel est figé au commit `3a57acdb0835b6b4f695231914f713592b97f183`. Trois dépôts MIT sont utilisés : FastAPI, Express et React + TypeScript. Taille copiée : 49 857 octets, sous la limite de 10 Mo (`docs/traces/blocD_fetch.txt`). Les URL et SHA sont consignés dans `data/sample/SOURCES.md`.

## Résultat mesuré

`python eval.py` a vérifié 27/27 cas : 14 scans de sources, 9 contrats d'archives mesurés via l'API d'import et 4 tests de comparaison avant/après. Résultats dans `metrics.json` et `docs/traces/blocD_eval_after.txt`. Précision et rappel des routes : 1,0; symboles attendus : 1,0; frameworks attendus : 1,0; documents obligatoires : 1,0; réussite workflow : 1,0; score moyen du vérificateur : 100. Ces scores décrivent ce petit corpus.

### Attendu et trouvé sur les dépôts réels

| Dépôt | Attendu écrit avant mesure | Trouvé après correction |
|---|---|---|
| FastAPI | 14 routes HTTP avec préfixes de routeurs, 9 noms de handlers, FastAPI | 14 routes, 9/9 noms, FastAPI |
| Express | `GET /`, aucun symbole nommé, Express | `GET /`, 0/0, Express |
| React + TypeScript | aucune route HTTP, 4 symboles (`App`, `WrappedApp`, `Home`, `NotFound`), React et Vite | 0 route, 4/4 symboles, React et Vite |

La première mesure réelle a trouvé 9 routes non préfixées sur 14 attendues, car les préfixes `APIRouter` étaient ignorés. Le scanner propage maintenant le préfixe quand le routeur est inclus. Sorties avant/après : `docs/traces/blocD_avant_apres.txt`; test de non-régression : `test_scanner_applies_prefixes_from_included_fastapi_routers`.

Les neuf contrats d'archives ont été testés par requêtes API réelles dans `docs/traces/blocD_archives.txt`. Les quatre régressions utilisent de vraies mutations : ajout/suppression de route, renommage de fichier et modification de dépendance. Les comparaisons exactes sont assertées dans `test_real_before_after_regressions`; l'ajout de route vérifie aussi le signalement d'un endpoint absent des documents générés.

Une erreur de séquencement est conservée : le premier `pytest` après ajout des attentes a appelé `evaluate()` avant le commit séparé. La sortie précoce est `docs/traces/blocD_pytest.txt`; les attentes n'ont pas été modifiées après cette sortie. Le commit des attentes est référencé ci-dessus.
