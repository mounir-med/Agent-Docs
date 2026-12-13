# Descriptif du projet

**Projet :** AI Documentation Agent (ADA).
**Binôme :** Elhamss Med Mounir et Salah Mouad.

ADA analyse statiquement un dépôt logiciel importé en ZIP. Il produit une documentation technique fidèle aux éléments détectés : README, architecture Mermaid, fiches de modules, routes et OpenAPI. Le code importé n’est jamais exécuté.

## Public et parcours

Le public visé comprend les développeurs, étudiants et enseignants qui reprennent un dépôt inconnu. Le parcours va de l’import ZIP à l’analyse, puis à la génération documentaire et à la vérification du workflow multi-agents.

## Fonctionnalités

1. Import ZIP sécurisé et analyse statique des fichiers, symboles, routes et imports.
2. Génération déterministe de Markdown, Mermaid et OpenAPI.
3. Workflow avec Analyste, API, Classificateur, Documentaliste et Vérificateur.

## Choix techniques

FastAPI expose l’API; React et Vite fournissent l’interface; SQLite conserve les résultats; `ast` et Tree-sitter analysent le code sans l’exécuter. Ollama ou une API compatible peut enrichir les documents, mais reste facultatif.

## Limites

Le projet est local et mono-utilisateur. Le HTML, CSS, SCSS et SQL sont inventoriés sans analyse sémantique complète. Le comportement de classement reste à mesurer sur un jeu d’or.
