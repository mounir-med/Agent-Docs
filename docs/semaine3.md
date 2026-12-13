# Semaine 3 — robustesse et qualité

`ADA_AGENT_TIMEOUT_SECONDS` borne chaque appel d’agent. Un agent lent reçoit une copie isolée de l’état; à échéance, l’orchestrateur marque `agent_timed_out` et abandonne le résultat. Un thread Python déjà lancé ne peut pas être tué proprement; il termine en daemon sur son état isolé. Le test `test_slow_agent_times_out_and_marks_workflow` couvre les statuts critique et optionnel. Le test HTTP vérifie qu’un détail d’exception interne n’est pas renvoyé au client.

Hypothesis couvre les chemins ZIP traversants et le scanner sur du texte Python arbitraire. Les tests historiques couvrent déjà les liens symboliques et les archives invalides.

## Couverture et typage

La mesure de couverture initiale est conservée dans `docs/traces/etape3_coverage.txt` : **80 %** total, sous le seuil visé de 95 %. Les modules `main.py` (68 %), `cli.py` (72 %) et certains fournisseurs LLM ont des branches non exercées. Ce résultat est réel; le seuil n’est pas atteint.

`mypy` a révélé des annotations manquantes et des types SQLAlchemy/Tree-sitter ambigus dans le code historique. Les erreurs des modules `main`, `scanner` et `multiagent.agents` sont temporairement ignorées dans la configuration afin de maintenir un point de départ reproductible; cette configuration ne démontre pas leur correction. L’orchestrateur ajouté est vérifié. Voir la trace mypy et la configuration.
