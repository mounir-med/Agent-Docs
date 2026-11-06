# État du projet

Application locale d'inventaire et de documentation technique par analyse statique.

## Vérifié (dernière validation)

- Résolution des imports Python relatifs corrigée (niveaux `..`, import au-delà de la racine sans plantage).
- Détection de frameworks fondée sur les dépendances déclarées et les vrais imports (Next.js, React, Tailwind, Express, FastAPI…), sans correspondance de texte libre.
- Backend : `ruff check` sans erreur, 59 tests pytest réussis.
- Frontend : 15 tests Vitest réussis, `npm run build` réussi.
- CLI `ada` : `scan`, `generate`, `check`, `export` exécutés sur la fixture.
- API : parcours import ZIP → analyse → génération → documents → comparaison → téléchargement exécuté de bout en bout.
- Interface vérifiée dans un navigateur réel (Chromium) : tableau de bord, projet, workflow multi-agents (succès et échec critique), mobile et mode sombre, sans erreur console.

## Fonctionnalités

Analyse statique multi-langage (AST Python, Tree-sitter), routes et OpenAPI, graphe d'imports et cycles, génération Markdown/Mermaid/OpenAPI, snapshots et restauration, détection d'écarts documentaires, analyses en file persistante, CLI, CI GitHub Actions, interface React, workflow multi-agents (orchestrateur + 4 agents, voir `docs/multi-agents.md`).

## Limites connues

- Le workflow multi-agents est synchrone et sans délai maximal par agent.
- Les fournisseurs LLM (Ollama, API compatible OpenAI) n'ont pas été testés contre un service réel; le mode déterministe est le mode de référence.
- Pas d'authentification ni de migrations de base (usage local mono-utilisateur).
- HTML/CSS/SCSS/SQL sont inventoriés sans extraction sémantique.
- La comparaison et le diagnostic d'obsolescence restent heuristiques.
- Le chunk Mermaid du frontend est volumineux (chargé à la demande).
