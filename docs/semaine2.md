# Semaine 2 — jeu de test et évaluation

Le corpus `data/sample/` pèse 704 octets (`docs/traces/data_sample_size.txt`). Le jeu contient 24 cas déclarés. 15 cas exécutables ont été analysés par `eval.py`, dont le chemin volontairement absent du dépôt vide qui vérifie l’échec contrôlé; les cas d’archives sont des contrats de test et ne sont pas comptés comme mesures du scanner.

## Résultats observés

Les mesures brutes sont dans `docs/traces/etape2_eval.txt` et les détails machine dans `metrics.json`. La précision des routes vaut 0.714, le rappel 1.000, le score moyen du Vérificateur 100.0/100, le temps moyen d’analyse 4.465 ms et le taux de succès des workflows 1.000. La fraction de symboles est non calculée : aucun symbole attendu n’a encore été renseigné dans le jeu.

La précision est inférieure au rappel parce que le scanner trouve des routes supplémentaires dans les cas synthétiques et de régression dont les attentes restent volontairement minimales. Les quatre cas de régression réutilisent les mêmes dossiers avant/après; ils ne constituent pas encore des paires mutées. Les cas d’archive invalide et de traversée décrivent des contrats à vérifier par tests API dédiés et ne sont pas inclus dans l’évaluation de temps.

## Correction et limites

Aucun défaut du scanner n’a été corrigé à cette étape : la mesure ne désigne pas encore un faux positif isolé avec une preuve suffisante. Le prochain enrichissement utile est de préciser les routes attendues pour chaque cas et de rendre les mutations de régression exécutables.
