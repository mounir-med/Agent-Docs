# Semaine 6 — Ollama, repli et sécurité

Ollama répondait sur `http://localhost:11434`. L’essai a utilisé `qwen2.5:3b` sur FastAPI, Flask et Express. Les traces individuelles sont `docs/traces/llm_fastapi.json`, `llm_flask.json` et `llm_express.json`. Le tableau de commande est `llm_real_run.txt`.

Les trois workflows se sont terminés en `completed`. Les 5 réponses brutes recueillies étaient des JSON valides (5/5). Les durées de workflow mesurées étaient 86 410,363 ms (FastAPI), 75 634,534 ms (Flask) et 12 531,715 ms (Express), soit 174 576,612 ms au total. Le premier essai avec le plafond agent de 30 s a échoué sur les appels lents; ses traces sont conservées sous `llm_*_timeout_attempt.json`. La reprise à 180 s a permis les trois workflows complets.

Le repli a été vérifié en pointant Ollama vers `127.0.0.1:1`. Le workflow est resté `completed`, a produit 11 documents et a signalé les erreurs `ConnectError` dans les avertissements sans arrêter la génération déterministe (`llm_fallback.json`).

## Confiance de classification

`ADA_CLASSIFIER_MIN_CONFIDENCE` vaut 0,65 par défaut. Les trois projets de l’essai étaient des API et le modèle a proposé `api_service` avec une confiance suffisante. La trace `llm_thresholds.json` donne les résultats dérivés des réponses réelles : seuils 0,50, 0,65 et 0,80, trois classements automatiques, exactitude 3/3; seuil 0,95, aucun classement automatique, exactitude non calculée. Cet échantillon de trois projets ne permet pas de généraliser.

## Sécurité et limites

Le test d’injection place une consigne hostile dans README et commentaire, et un secret fictif dans `.env`. Le scanner ignore `.env`; les prompts sont composés des métadonnées et symboles extraits, et ne contiennent ni secret ni texte hostile. Les documents ne contiennent pas la valeur secrète. L’enrichissement est marqué « générée par IA — à valider ».

Le modèle a parfois produit des faits spéculatifs malgré le JSON valide. Le Vérificateur signale le contenu IA, mais ne prouve pas la véracité de chaque phrase. Toute explication doit être relue. Un délai agent Python ne tue pas un thread natif déjà en cours; il isole son état et abandonne son résultat.

Rejouer la mesure : `python scripts/test_llm_reel.py`. Vérifier uniquement le repli : `python scripts/test_llm_reel.py --fallback-only`.
