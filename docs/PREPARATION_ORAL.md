# Préparation orale du binôme

## Tâches à pouvoir expliquer

### Elhamss Med Mounir — membre A

- T1, cadrage fonctionnel : présenter le besoin et les limites du produit. Preuve écrite disponible : `docs/semaine1/1-descriptif.md`; preuve personnelle à apporter à l'oral.
- T3, maquette et architecture : expliquer les composants et leur flux. Preuve écrite : `docs/semaine1/3-maquette.md`; preuve personnelle à apporter à l'oral.
- Les travaux T5–T15 documentés par les commits de la session peuvent être présentés par l'auteur Git `med mounir`, en particulier l'évaluation, les corrections Ruff/mypy, Docker et Ollama. Les commits identifiés figurent dans `README.md`.

### Salah Mouad — membre B

- T2, jeu d'évaluation : expliquer la construction des réponses attendues et les cas synthétiques. Le fichier `data/tests/cases.json` existe, mais l'attribution personnelle n'est pas attestée par l'historique Git; le membre B doit fournir une preuve de son travail.
- T4, pipeline et consolidation : décrire la contribution personnelle et présenter une preuve vérifiable. La répartition pédagogique est consignée dans `docs/semaine1/4-pipeline.md`, mais ne prouve pas à elle seule une contribution au code.
- Ne pas revendiquer T5–T15 au nom du membre B sans preuve supplémentaire.

## Dix questions probables du jury

1. **L'application exécute-t-elle le code importé ?** Non. Elle extrait et analyse des fichiers sans lancer leur contenu; l'archive passe par les contrôles de sécurité.
2. **Le LLM est-il nécessaire ?** Non. Le mode déterministe produit les documents sans service externe. Le fournisseur IA est facultatif et ses erreurs doivent rester visibles.
3. **Le scanner est-il fiable sur tous les dépôts ?** Ce n'est pas établi. L'évaluation couvre 27 cas, dont trois très petits dépôts réels et des contrats d'archives; elle ne garantit pas une généralisation.
4. **Pourquoi une précision parfaite sur les routes ?** Les métriques sont mesurées sur un petit corpus annoté manuellement. Les détails attendus/trouvés et la correction de préfixes FastAPI sont dans `docs/semaine2.md` et `docs/traces/blocD_avant_apres.txt`.
5. **Les attentes ont-elles été établies avant la mesure ?** Oui, commit `3a57acdb0835b6b4f695231914f713592b97f183`, séparé de la mesure finale. Une première commande de test a néanmoins déclenché l'évaluateur trop tôt; cet incident est documenté et les attentes n'ont pas été ajustées après cette sortie.
6. **Que couvrent les quatre régressions ?** Des mutations réelles : ajout/suppression de route, renommage de fichier et changement de dépendance. Les assertions sont dans `test_real_before_after_regressions`.
7. **Pourquoi la CI peut-elle échouer alors que les tests passent ?** La couverture est de 83,26 % dans le clone frais, sous le seuil volontairement conservé à 95 %. Le run GitHub du commit courant n'a pas été vérifié.
8. **Docker a-t-il réellement été exécuté ?** Oui. Le bloc G confirme les healthchecks et le parcours E2E complet : 9 documents, score 100, 24 événements, archive de 11 fichiers (`docs/traces/blocG_e2e.txt`).
9. **Qu'a montré Ollama sur CPU ?** 8 réponses JSON sur 8 étaient valides; FastAPI a échoué, Express et React ont terminé, React avec trois alertes. La réponse la plus longue a pris 103,61 s (`docs/semaine6.md`).
10. **L'application peut-elle être exposée publiquement ?** Pas en l'état : il n'y a pas d'authentification ni d'isolation multi-utilisateur. Le corpus réel et la relecture IA restent limités.
