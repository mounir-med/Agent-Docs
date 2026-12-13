# Rapport final — version 0.3.1 en vérification

## Résultats observés

| Indicateur | Résultat | Trace |
|---|---:|---|
| Tests backend | 75 réussis, 1 ignoré | `traces/blocG_pytest.txt` |
| Ruff | propre sur la racine | `traces/blocG_ruff.txt` |
| mypy | 23 fichiers, aucune erreur | `traces/blocG_mypy.txt` |
| Couverture workspace / clone frais | 83,59 % / 83,26 %, seuil 95 % non atteint | `traces/blocG_coverage.txt`, `traces/blocJ_coverage.txt` |
| Vitest | 15 tests réussis | `traces/blocG_vitest.txt` |
| TypeScript et build | `tsc --noEmit` et build réussis | `traces/blocG_tsc.txt`, `blocG_build.txt` |
| Évaluation | 27 cas mesurés sur 27; métriques régénérées depuis le clone frais | `traces/blocJ_eval.txt`, `metrics.json`, `semaine2.md` |
| Dépôts réels | 3 MIT, 49 857 octets copiés | `traces/blocD_fetch.txt`, `data/sample/SOURCES.md` |
| Docker E2E | HTTP 200; analyse, 9 documents, workflow score 100, 24 événements, ZIP de 11 fichiers | `traces/blocG_e2e.txt` |
| Ollama local | 8/8 réponses JSON valides; un workflow échoué, deux terminés | `traces/blocF_summary.json`, `semaine6.md` |

Les nombres parfaits de l'évaluation concernent ce corpus réduit et ses contrats, pas une validation générale du scanner. Les résultats par dépôt, écarts corrigés et ordre des commits sont décrits dans `docs/semaine2.md`.

## Qualité et limites

Ruff et mypy passent sans exclusion de module. Les tests backend et frontend passent. Le seuil de couverture configuré à 95 % échoue; la mesure du clone frais est 83,26 % et le seuil n'a pas été abaissé. Le statut GitHub Actions du commit courant n'a pas été vu. Docker Compose a réellement été démarré et le parcours complet est automatisé côté tests TestClient.

### Limites assumées

- La couverture du clone frais est à 83,26 %, 11,74 points sous le seuil de 95 %; les lignes non couvertes sont listées dans `traces/blocJ_coverage.txt`.
- La CI GitHub du commit final reste non vérifiée. Le code local n'a pas été poussé.
- Le corpus réel se limite à trois dépôts MIT et 49 857 octets. Les résultats ne mesurent pas la robustesse sur des dépôts variés ou volumineux.
- Le workflow FastAPI avec Ollama a échoué sans détail d'agent conservé. React s'est terminé avec trois alertes de vérification. La latence CPU est élevée (jusqu'à 103,61 s par réponse observée).
- La relecture manuelle de cinq explications a trouvé 5/5 phrases justifiées; ce petit échantillon ne garantit pas l'exactitude générale des réponses IA.
- L'application ne fournit pas d'authentification ni d'isolation multi-utilisateur. Elle ne doit pas être exposée publiquement telle quelle.
- `npm ci` a signalé 12 vulnérabilités (2 low, 4 moderate, 4 high, 2 critical); aucune correction automatique n'a été appliquée. L'arbre doit être examiné avant livraison.
- Le test de création de lien symbolique peut être ignoré si les permissions Windows ne l'autorisent pas.
- Une erreur de séquencement au bloc D a déclenché l'évaluation avant le commit séparé des attentes. La trace et l'explication sont conservées dans `traces/blocD_pytest.txt` et `semaine2.md`; aucune attente n'a été corrigée à partir de cette mesure précoce.

## Attribution

Les documents pédagogiques attribuent T1/T3 à Elhamss Med Mounir et T2/T4 à Salah Mouad. Les commits de la session portent l'auteur Git `med mounir`; cette information ne prouve pas une contribution personnelle aux tâches attribuées au membre B. Le tableau de preuves figure dans le README et `docs/semaine1/4-pipeline.md`.
