# Changements et fichiers retirés

- `dossier-lancement-semaine-1.md` était un doublon contradictoire avec le dossier nominatif. Son contenu de planification non attribué a été remplacé par quatre livrables consolidés dans `docs/semaine1/`.
- `Dossier_de_lancement_semaine_1.md` a été remplacé par les quatre fichiers consolidés de `docs/semaine1/`.
- `Fiche de révision.docx` était déjà absent de l'arbre de travail à l'ouverture de la session (suppression non indexée visible dans `git status`). La demande de l'étape 1 confirme son retrait; Git enregistre la suppression.
- Pendant la première tentative d'évaluation des archives, un import Python depuis un autre dépôt a créé `claimidoc.db` dans la racine du workspace (53 248 octets confirmés). Le fichier a été retiré.
- Les fichiers d'échantillons `.env.test` et lockfiles téléchargés au bloc D ont été retirés du corpus; ils ne sont pas nécessaires au scan et les fichiers `.env*` et lockfiles sont maintenant exclus automatiquement.
- Les anciens `llm_fastapi.json` et `llm_express.json`, écrasés par un essai ayant chargé un module `app` homonyme d'un autre dépôt, ont été copiés vers `docs/traces/blocF_invalid_import_*.json`, puis restaurés depuis Git. Le premier résultat fallback est conservé dans `docs/traces/blocF_fallback_first_attempt.json`.
- Le README contenait deux copies complètes du même document. La seconde copie redondante a été retirée; le tableau T1–T15 a été conservé à la fin de l'unique README.

Les blocs G à J n'ont supprimé aucun fichier du dépôt.

- La correction des checks backend ajoute des tests ciblés sur les erreurs API, la restauration documentaire, les fournisseurs LLM, le scanner et les agents multi-agents. Les résultats finaux sont conservés dans `docs/traces/ci_coverage_final.txt`, `docs/traces/ci_fix_ruff.txt` et `docs/traces/ci_fix_mypy.txt`.
