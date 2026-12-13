# Semaine 2 — jeu de test et évaluation

Le corpus `data/sample/` pèse 704 octets (`docs/traces/data_sample_size.txt`). Le jeu décrit 24 cas : 15 cas exécutables mesurés (dont le chemin volontairement absent qui représente le dépôt vide) et 9 contrats d’archives/limites à vérifier dans des tests dédiés. Aucun dépôt tiers n’est copié.

## Résultats observés

La première passe avant annotation complète des routes affichait une précision 0,714 et un rappel 1,0 (`docs/traces/etape2_eval.txt`). Après annotation des routes et symboles attendus, l’évaluation du clone final affiche précision et rappel 1,0, fraction des symboles attendus retrouvés 1,0, documents obligatoires présents 1,0, score moyen du Vérificateur 100/100 et taux de réussite du workflow 1,0 (`docs/traces/etape8_eval_enriched.txt`). La durée moyenne de scan dépend du cache de la machine; le clone final donne 6,779 ms (`docs/traces/final_eval.txt`).

La différence de précision entre les deux traces vient du jeu d’or enrichi : les versions précédentes des cas de fixture et de régression ne renseignaient pas toutes les routes, alors que le scanner les détectait. Ce n’est pas une amélioration de code du scanner. La fraction de symboles précédente était non mesurée; le jeu enrichi spécifie maintenant les symboles des cas Python.

Les quatre cas de régression réutilisent les mêmes dossiers avant/après; ils ne constituent pas encore des paires mutées. Les archives invalides, traversantes et chiffrées sont des contrats de tests API et ne sont pas incluses dans les temps d’analyse.

## Correction et limites

Aucun défaut du scanner n’a été corrigé à cette étape : après correction des attentes or, la précision et le rappel sont complets pour les cas exécutés. L’échantillon est petit et composé d’exemples synthétiques; les résultats ne prédisent pas la qualité sur de grands dépôts réels.
