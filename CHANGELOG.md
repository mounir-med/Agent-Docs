# Journal des modifications

## 0.3.1 — validation locale

- Mesure reproductible sur trois petits dépôts MIT et neuf contrats d'archives; corrections FastAPI et tests avant/après.
- Ruff sur toute la racine et mypy sans exclusions de modules.
- Test E2E automatisé sans service externe et parcours Docker exécuté.
- Délai LLM local recommandé à 180 s; limites et échecs réels documentés.
- CI maintient le seuil de couverture à 95 %; le clone frais mesure 83,26 %, donc la validation CI complète n'est pas acquise.
- Le commit et le tag sont locaux; aucun push ni statut GitHub vert n'est affirmé.

## 0.3.0 — version antérieure

- Alignement du workflow sur les cinq agents et ajout de délais par agent.
- Ajout d’un corpus synthétique, d’un script d’évaluation et de traces mesurées.
- Ajout de l’outillage de qualité, de CI et de conteneurisation.
- Déclaration des dépendances runtime du paquet pour permettre une installation autonome de la roue.
- Correction du job CI : installer le paquet avant l’évaluation et rendre `eval.py` autonome du chemin d’installation.

## 0.2.0

- Première version documentée du scanner, de la CLI, de l’API et de l’interface React.
