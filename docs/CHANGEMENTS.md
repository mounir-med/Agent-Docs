# Changements et fichiers retirés

- `dossier-lancement-semaine-1.md` était un doublon contradictoire avec le dossier nominatif. Son contenu de planification non attribué a été remplacé par quatre livrables consolidés dans `docs/semaine1/`.
- `Dossier_de_lancement_semaine_1.md` a été remplacé par les quatre fichiers consolidés de `docs/semaine1/`.
- `Fiche de révision.docx` était déjà absent de l’arbre de travail à l’ouverture de la session (suppression non indexée visible dans `git status`). La demande de l’étape 1 confirme son retrait; le fichier est enregistré comme supprimé dans Git.

- Corpus de l'étape D : les seuls .env.test et lockfiles téléchargés ont été retirés du répertoire d'échantillons par scripts/fetch_samples.py; ils ne sont pas nécessaires pour scanner le code et peuvent contenir des valeurs de test. Les fichiers .env* et lockfiles sont désormais exclus automatiquement.

- Suppression de claimidoc.db créé accidentellement dans la racine lors d'un import Python depuis un autre dépôt pendant la première tentative d'évaluation des archives. Fichier confirmé dans la racine du workspace (53248 octets).

- Préservation des traces llm_fastapi.json et llm_express.json écrasées par le premier essai LLM qui importait un module pp homonyme : copies étiquetées locF_invalid_import_*.json; versions suivies restaurées depuis HEAD. Le fallback du même essai est copié dans locF_fallback_first_attempt.json avant restauration.
