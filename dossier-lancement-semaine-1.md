# Dossier de lancement — semaine 1

**Projet :** AI Documentation Agent — documentation technique automatique de dépôts de code  
**Version de travail :** 11 novembre 2026  
**Équipe :** [noms des membres à renseigner] — répartition provisoire en équipe de 4  

> Les consignes du modèle joint demandent une répartition individuelle, un échantillon dans le dépôt et la création d'issues GitHub. Les noms, le lien du dépôt distant et la licence du dépôt n'étant pas établis par les documents disponibles, les champs correspondants restent explicitement à confirmer par l'équipe avant remise.

## Répartition

| Livrable | Rédacteur | Relecteur | Fichier dans le dépôt |
| --- | --- | --- | --- |
| 1. Descriptif | Membre A — [nom à confirmer] | Membre B — [nom à confirmer] | `docs/semaine1/1-descriptif.md` |
| 2. Dataset | Membre B — [nom à confirmer] | Membre C — [nom à confirmer] | `docs/semaine1/2-dataset.md` + `data/sample/` |
| 3. Maquette | Membre C — [nom à confirmer] | Membre D — [nom à confirmer] | `docs/semaine1/3-maquette.md` + `docs/semaine1/img/` |
| 4. Pipeline (consolidation) | Membre D — [nom à confirmer] | Membre A — [nom à confirmer] | `docs/semaine1/4-pipeline.md` |

Chaque membre ajoute lui-même ses tâches au pipeline. Les PR sont relues et approuvées par le relecteur indiqué avant fusion.

## Livrable 1 — descriptif du projet

**Rédacteur :** Membre A — [nom à confirmer] · **Relecteur :** Membre B — [nom à confirmer]

### 1.1 Contexte et problème

Les développeurs et mainteneurs doivent comprendre rapidement un dépôt logiciel et maintenir sa documentation en phase avec le code. Cette tâche est souvent faite à la main : inventaire des modules, lecture des routes, rédaction de README et schémas, puis vérification après chaque changement. Elle prend du temps et laisse des informations obsolètes ou incomplètes.

### 1.2 Objectif

Permettre à un développeur d'importer un dépôt et d'obtenir localement une documentation technique structurée, vérifiable et actualisable sans exécuter le code importé.

### 1.3 Utilisateurs et scénario principal

Le public cible est le développeur, l'étudiant ou le mainteneur qui reprend un dépôt existant. Il ouvre l'application locale, importe une archive ZIP du projet, lance l'analyse, consulte l'inventaire et les résultats, génère les documents (README, architecture, modules et API), puis compare une analyse ultérieure pour repérer les écarts documentaires et télécharger les résultats.

### 1.4 Fonctionnalités du MVP (équipe de 4)

| N° | Fonctionnalité | Résultat visible | Priorité |
| --- | --- | --- | --- |
| F1 | Importer et analyser un projet ZIP sans exécuter son contenu | Projet créé, état d'analyse, langages, fichiers, symboles et routes détectés | Indispensable |
| F2 | Générer une documentation technique structurée | README, modules, architecture Mermaid et spécification OpenAPI consultables/téléchargeables | Indispensable |
| F3 | Contrôler l'évolution du projet et des documents | Comparaison de deux analyses, avertissements d'obsolescence et historique/restauration des documents gérés | Souhaitable |
| F4 | Produire et vérifier une documentation par workflow multi-agents | Rapport d'exécution, étapes des agents, documents générés et résultat de vérification | Souhaitable |
| F5 | Utiliser l'interface web locale et suivre les traitements | Tableau de bord des projets et états d'analyse/génération, avec accès aux documents | Indispensable |

### 1.5 Services et composants techniques

| Composant | Rôle | Technologie | Justification |
| --- | --- | --- | --- |
| Analyse déterministe | Extraction de faits depuis le code | Python AST, Tree-sitter, empreintes SHA-256 | Analyse reproductible sans transmettre le dépôt à un service externe. |
| LLM (optionnel) | Explications complémentaires par module | Ollama local ou API compatible OpenAI, désactivé par défaut | Ajoute des explications tout en conservant le mode autonome déterministe. |
| Stockage | Projets, analyses, états et documents | SQLite, SQLAlchemy, fichiers Markdown/Mermaid/OpenAPI | Installation locale simple et stockage adapté au prototype. |
| Outils appelés par l'agent | Scanner, générateurs, vérificateur, orchestration | Modules Python internes et CLI `ada` | Réutilise le même pipeline pour l'interface, l'API et la ligne de commande. |
| API | Import, analyse, génération et consultation | FastAPI | API locale typée et documentée automatiquement. |
| Interface | Parcours utilisateur | React, Vite, Tailwind, Axios | Interface web locale séparée du backend. |
| Conteneur et CI | Reproductibilité et contrôle des changements | Docker prévu; GitHub Actions | Standardise l'exécution et automatise les vérifications du dépôt. |

### 1.6 Hors périmètre

Authentification et usage multi-utilisateur; exécution des fichiers importés; exhaustivité sémantique pour tous les langages; analyse approfondie HTML/CSS/SCSS/SQL; détection parfaite de l'obsolescence; fonctionnement garanti sur de très gros dépôts; disponibilité d'un fournisseur LLM distant. Les scans et documents restent locaux; les fournisseurs IA sont optionnels.

### 1.7 Écart avec le catalogue

Le projet est cadré comme un outil de documentation de dépôts de code, et non un agent de recherche dans des PDF. Il ajoute une interface locale, une CLI, l'analyse statique multi-langage, la comparaison des analyses et un workflow multi-agents. Le mode LLM est facultatif afin que la génération déterministe demeure disponible sans réseau.

## Livrable 2 — dataset

**Rédacteur :** Membre B — [nom à confirmer] · **Relecteur :** Membre C — [nom à confirmer]

### 2.1 Description

| Rubrique | Réponse |
| --- | --- |
| Nom et source | Dépôt de démonstration fourni avec le projet (`storage/projects/1abc3c99-09d8-4065-8c02-54914adaa744`) et dépôt source du projet; URL distante à ajouter par l'équipe. |
| Producteur ou propriétaire | Équipe du projet pour les exemples/fichiers de démonstration; propriétaires des autres dépôts importés selon leurs licences respectives. |
| Volume | Le dépôt contient plusieurs langages et fichiers web; inventaire exact (nombre et taille) à mesurer et consigner à l'import. Limite d'import configurée : 50 Mio, 5 000 entrées et 2 Mio par fichier. |
| Format et structure | Archives ZIP de dépôts logiciels : Python, JS/TS, PHP, Java, C#, Go, Rust, Ruby, HTML, CSS/SCSS et SQL; fichiers source et configuration. |
| Langue et période | Langues de programmation multiples; dates des dépôts variables, non utilisées comme critère principal. |
| Licence et droits | À confirmer pour le dépôt de démonstration et le dépôt source avant remise. N'importer que des dépôts dont la licence autorise l'usage pédagogique; inscrire la licence dans `data/sample/README.md`. |
| Données personnelles/sensibles | Les dépôts peuvent contenir des secrets ou données personnelles. Utiliser un échantillon audité; supprimer secrets, identifiants, `.env`, données privées et fichiers sans nécessité. L'application ignore les motifs de secrets usuels, mais cela ne remplace pas l'audit de l'échantillon. |
| Emplacement des données complètes | Dépôt d'origine du projet ou URL de chaque dépôt public retenu, à consigner dans `data/sample/README.md`; aucun gros jeu externe n'est requis. |

### 2.2 Qualité constatée

Le dépôt est exploitable comme corpus de code multi-langage. Les limites connues sont la couverture partielle de certains langages et l'absence d'analyse sémantique pour HTML/CSS/SCSS/SQL. Les fichiers volumineux, caches, dépendances compilées et liens symboliques sont ignorés; Tree-sitter applique aussi une limite de taille par fichier. Avant remise, le responsable du dataset notera les fichiers retenus, les langages effectivement couverts, les erreurs d'analyse et les exclusions observées sur l'échantillon.

### 2.3 Justification

| Fonctionnalité | Données utilisées | En quoi elles suffisent |
| --- | --- | --- |
| F1 | Sources et configurations d'un dépôt ZIP | Permettent de vérifier import, inventaire, extraction de symboles, imports et routes. |
| F2 | Même dépôt et faits extraits | Donnent matière aux pages README/modules, au graphe Mermaid et à OpenAPI. |
| F3 | Deux versions contrôlées du même dépôt | Permettent de mesurer les changements de fichiers, symboles, routes et documents. |
| F4 | Dépôt multi-module avec routes et dépendances | Permet de comparer les sorties des agents avec le scan et de vérifier leurs contrats. |
| F5 | Corpus ci-dessus et résultats enregistrés | Alimente l'import, le tableau de bord, les traitements et la consultation des documents. |

### 2.4 Alternative de repli

Utiliser la fixture de démonstration déjà présente dans le dépôt. Si elle est inutilisable, créer un petit dépôt synthétique (Python + JavaScript, quelques modules et endpoints connus), sous licence propre au projet. Cette solution valide le parcours technique mais ne mesure pas la robustesse sur des projets réels variés. URL d'un dépôt public de repli : [à sélectionner et vérifier par le membre B].

### 2.5 Jeu de test

Préparer au moins 20 cas : 10 dépôts ou variantes de dépôts pour l'inventaire et la génération, 5 questions/cas de détection de routes et symboles attendus, et 5 changements contrôlés entre deux versions pour la comparaison et l'obsolescence. Les cas doivent inclure plusieurs langages, un dépôt vide ou minimal, fichiers ignorés, syntaxe invalide et chemins malveillants dans une archive. Deux membres rédigent indépendamment les résultats attendus; un troisième arbitre les divergences. Mesures : précision/rappel des éléments détectés sur les cas annotés, complétude des documents, validité OpenAPI, réussite des contrôles du vérificateur et durée d'analyse. Les dépôts, licences et réponses attendues seront consignés sous `data/sample/` et `data/tests/`.

## Livrable 3 — maquette globale

**Rédacteur :** Membre C — [nom à confirmer] · **Relecteur :** Membre D — [nom à confirmer]

### 3.1 Architecture

```mermaid
flowchart LR
  U[Développeur] --> UI[React / Vite]
  UI -->|HTTP /api| API[FastAPI]
  API --> ZIP[Import et validation ZIP]
  ZIP --> STORE[(SQLite + fichiers locaux)]
  API --> SCAN[Analyse statique : AST / Tree-sitter]
  SCAN --> STATE[(Résultats et snapshots)]
  STATE --> GEN[Générateurs Markdown / Mermaid / OpenAPI]
  GEN --> STORE
  STATE --> CMP[Comparaison des analyses]
  API --> ORCH[Orchestrateur multi-agents]
  ORCH --> ANA[Analyste]
  ANA -->|snapshot| DOC[Documentaliste]
  DOC -->|documents| VER[Vérificateur]
  ORCH --> API
  API -. optionnel .-> LLM[Ollama ou API compatible]
  UI -->|consultation / téléchargement| STORE
```

### 3.2 Légende

- React/Vite : vues de projet, suivi et documents (F5).
- FastAPI : reçoit les opérations et renvoie les résultats (F1–F5).
- Import ZIP : contrôle chemins, taille et contenu d'archive (F1).
- Scanner AST/Tree-sitter : inventaire sans exécuter le dépôt (F1).
- SQLite et fichiers locaux : analyses, états, snapshots et documents (F1–F5).
- Générateurs : produisent README, modules, Mermaid et OpenAPI (F2).
- Comparaison : signale les écarts entre scans (F3).
- Orchestrateur, Analyste, Documentaliste, Vérificateur : produisent puis contrôlent les documents multi-agents (F4).
- Fournisseur LLM optionnel : enrichit les descriptions; le mode déterministe reste disponible (F2/F4).

### 3.3 Écrans principaux

Les images finales restent à réaliser et à déposer sous `docs/semaine1/img/` avant remise.

| Écran | Image attendue | Fonctionnalités | Action principale |
| --- | --- | --- | --- |
| Tableau de bord | `img/01-dashboard.png` | F5, projets et statuts | Ouvrir ou importer un projet |
| Détail et analyse | `img/02-projet-analyse.png` | F1, inventaire et résultats | Lancer l'analyse du ZIP |
| Documentation | `img/03-documents.png` | F2, F3, navigation et comparaison | Générer/consulter/télécharger les documents |
| Workflow multi-agents | `img/04-workflow.png` | F4, étapes et vérification | Lancer le workflow et examiner le rapport |

### 3.4 Parcours utilisateur

Écran A (tableau de bord) → « Importer » et sélectionner un ZIP → écran B (projet, progression de l'analyse et inventaire) → « Générer » → écran C (liste et aperçu des documents) → importer une nouvelle version et lancer « Comparer » pour F3, ou lancer « Workflow multi-agents » → écran D (étapes, documents, vérification et avertissements) → télécharger l'archive.

## Livrable 4 — pipeline des tâches prévues

**Consolidateur :** Membre D — [nom à confirmer] · **Relecteur :** Membre A — [nom à confirmer]  
**Hypothèse de planification à valider :** semaines de travail du 16 novembre au 11 décembre 2026, reprises du calendrier d'exemple du dossier.

### 4.1 Tâches

| ID | Tâche | Fonctionnalité | Responsable | Dépend de | Semaine | Terminée quand ? |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | Geler le périmètre, créer issues et structure de remise | F1–F5 | A | — | 1 | README de semaine 1, répartition, branches et issues visibles dans le dépôt distant. |
| T2 | Vérifier licence, expurger et figer le corpus d'échantillon | F1 | B | T1 | 1 | ZIP d'échantillon sous 10 Mo, inventorié, sans secrets connus, licence et provenance documentées. |
| T3 | Dessiner et valider l'architecture et les écrans | F5 | C | T1 | 1 | Schéma Mermaid rendu et 3–4 images déposées; toutes les fonctions reliées à une vue. |
| T4 | Consolider les tâches, dépendances, charges et jalons | F1–F5 | D | T1 | 1 | Tableau et Gantt validés par chaque membre; tâches créées comme issues. |
| T5 | Stabiliser import ZIP et analyse statique sur l'échantillon | F1 | A | T2 | 2 | ZIP accepté/refusé selon les cas documentés; inventaire attendu obtenu sur corpus témoin. |
| T6 | Stabiliser génération des documents et téléchargement | F2 | B | T5 | 2 | README, modules, Mermaid et OpenAPI produits; archive téléchargeable et OpenAPI valide. |
| T7 | Terminer l'interface de suivi et comparaison | F3, F5 | C | T5, T6 | 3 | Parcours import → analyse → documents → comparaison démontré sur deux versions. |
| T8 | Finaliser workflow multi-agents, vérification et mesures | F4 | D | T6 | 3 | Workflow termine ou signale les échecs proprement; rapport et résultats du jeu de test enregistrés. |
| T9 | Stabilisation, documentation, Docker et CI | F1–F5 | A–D | T7, T8 | 4 | Scénario de démonstration rejoué, limites consignées, CI verte, version de soutenance gelée. |

Les tâches T1–T4 sont de 1 à 2 jours chacune. T5–T9 sont des lots de 1 à 2 jours par membre; le consolidateur doit les découper en issues plus petites si leur estimation individuelle dépasse 2 jours. Chaque membre confirme et complète son propre effort avant validation du pipeline.

### 4.2 Jalons hebdomadaires

| Semaine | Jalon démontrable | Tâches |
| --- | --- | --- |
| 1 (16–20 nov.) | Dossier fusionné, corpus audité, prototype de scan en script | T1–T4 |
| 2 (23–27 nov.) | Agent accessible par API, import et génération sur corpus d'essai | T5–T6 |
| 3 (30 nov.–4 déc.) | MVP complet, interface, comparaison, workflow, Docker/CI | T7–T8 |
| 4 (7–11 déc.) | Résultats mesurés, code gelé, démonstration et soutenance | T9 |

### 4.3 Vue chronologique

```mermaid
gantt
    dateFormat YYYY-MM-DD
    title Pipeline du projet
    section Semaine 1
    T1 Cadrage et issues          :t1, 2026-11-16, 1d
    T2 Corpus et licence          :t2, after t1, 2d
    T3 Maquettes                  :t3, after t1, 2d
    T4 Consolidation pipeline     :t4, after t1, 1d
    section Semaine 2
    T5 Import et scan             :t5, after t2, 3d
    T6 Génération et API          :t6, after t5, 2d
    section Semaine 3
    T7 Interface et comparaison   :t7, after t6, 3d
    T8 Workflow et vérification   :t8, after t6, 3d
    section Semaine 4
    T9 Stabilisation et démo      :t9, after t7, 3d
```

### 4.4 Chemin critique et charge

- **Chemin critique :** T1 → T2 → T5 → T6 → T7 → T9. Le corpus conditionne le scan, puis la génération, l'interface de bout en bout et la stabilisation.
- **Charge estimative provisoire :** A 5 jours, B 5 jours, C 5 jours, D 5 jours sur les lots attribués ci-dessus. Chaque membre doit remplacer cette estimation par ses propres tâches et jours prévus; écart cible inférieur à 2 jours.

## Remise et vérification avant transmission

- [ ] Remplacer les quatre noms provisoires par les noms des étudiants et vérifier que rédacteur et relecteur sont distincts.
- [ ] Remplir les licences, liens de dépôt, volumes réellement mesurés et URL du dépôt de repli; auditer l'échantillon et ajouter `data/sample/README.md`.
- [ ] Ajouter les images réelles de maquette sous `docs/semaine1/img/`.
- [ ] Créer/valider les issues GitHub et faire relire le pipeline par chaque membre.
- [ ] Fusionner les quatre livrables par PR approuvées, poser l'étiquette `semaine1-remis` et informer l'enseignant.

**Décision de l'enseignant :** à renseigner après revue du dépôt et de l'échantillon.  
**Date et visa :** à renseigner.
