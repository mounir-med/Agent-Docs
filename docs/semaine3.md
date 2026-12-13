# Semaine 3 — robustesse et qualité

`ADA_AGENT_TIMEOUT_SECONDS` borne chaque appel d’agent. Un agent lent reçoit une copie isolée de l’état; à échéance, l’orchestrateur marque `agent_timed_out` et abandonne le résultat. Un thread Python déjà lancé ne peut pas être tué proprement; il termine en daemon sur son état isolé. Le test `test_slow_agent_times_out_and_marks_workflow` couvre les statuts critique et optionnel. Le test HTTP vérifie qu’un détail d’exception interne n’est pas renvoyé au client.

Hypothesis couvre les chemins ZIP traversants et le scanner sur du texte Python arbitraire. Les tests historiques couvrent déjà les liens symboliques et les archives invalides.

## Couverture et typage

La mesure de départ est conservée dans `docs/traces/etape3_coverage.txt`. Après les tests E2E du bloc G, la mesure est **83,59 %** (`docs/traces/blocG_coverage.txt`), toujours sous le seuil configuré de 95 %. `main.py` et `cli.py` gardent des branches non exercées; la sortie par module donne les lignes exactes. Le contrôle CI échoue honnêtement à ce seuil.

`mypy` a révélé des annotations manquantes et des types SQLAlchemy/Tree-sitter ambigus dans le code historique. Les corrections sont faites sans `ignore_errors` de module; `python -m mypy backend/app` passe sur 23 fichiers (`docs/traces/blocG_mypy.txt`).
