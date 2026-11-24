# Documentation de transformation de JIPY66390-ABAD

Date : 24 novembre 2026 · **Rien ici n'est décidé ni réalisé** : tout est PROPOSÉ, en attente de relecture et d'approbation du responsable humain. Aucune ligne de code n'a été modifiée pour produire ces documents.
Preuves : **[V]** vérifié par commande, exécution ou analyse syntaxique · **[R]** relevé par relecture de code, non revérifié. Statuts : CONFIRMÉ PAR LE CODE · OBSERVÉ À L'EXÉCUTION · DÉDUIT · À VÉRIFIER · PROPOSÉ · BLOQUÉ.

## Par où commencer

1. `TRANSFORMATION_MASTER_PLAN.md` : le plan, le cadre qui s'impose, les phases, les risques.
2. `DECISION_LOG.md` : **les 11 décisions qui vous reviennent** et le traitement des neuf missions.
3. `ROADMAP.md` : les incréments chiffrés en heures, leurs critères d'acceptation et leurs dépendances.

## Audit (mission 1) — `audit/`

| Document | Contenu |
|---|---|
| `audit/01_FUNCTIONAL_AUDIT.md` | 23 fonctionnalités, leur état, bugs, limites ; ce qui est cassé, mort, absent mais nécessaire |
| `audit/02_ARCHITECTURE_AUDIT.md` | structure, couplage, duplication, exploitation |
| `audit/03_SECURITY_AUDIT.md` | 18 constats, gravité CRITICAL à INFORMATIONAL, preuve, effort |
| `audit/04_DATABASE_AUDIT.md` | 23 constats, finance, stratégie de correction compatible avec les données existantes |
| `audit/05_UX_AUDIT.md` | deux familles d'interface, accessibilité, refonte sans retrait de fonctionnalité (**sans navigateur** : rendu à vérifier) |
| `audit/06_CODE_QUALITY_AUDIT.md` | mesures par analyse syntaxique, duplication, tests, documentation |
| `audit/07_RISK_REGISTER.md` | 20 risques consolidés |

## Architecture cible (mission 2) — `architecture/`

| Document | Contenu |
|---|---|
| `architecture/01_GLOBAL_ARCHITECTURE.md` | technologies évaluées une à une, modules regroupés, dépendances (Mermaid) |
| `architecture/02_DOMAIN_MODEL.md` | modèle de données (Mermaid), agrégats, événements, source de vérité, correspondance avec l'existant |
| `architecture/03_SECURITY_ARCHITECTURE.md` | tenant, autorisation, fichiers, données sensibles, production, tests |
| `architecture/04_API_ARCHITECTURE.md` | conventions REST, webhooks |
| `architecture/05_EVENTS_ARCHITECTURE.md` | événements métier, niveaux d'autonomie |
| `architecture/06_AI_GATEWAY.md` | passerelle IA : interface et garde-fous, **réalisation différée** |
| `architecture/07_MIGRATION_STRATEGY.md` | migration sans perte de données, retours arrière |
| `architecture/adr/` | 15 décisions d'architecture (ADR), toutes PROPOSÉES |

## Synthèses de la première passe

`ARCHITECTURE_AS_IS.md` · `FEATURE_INVENTORY.md` · `SECURITY_AUDIT.md` (synthèse ; la version détaillée est `audit/03`) · `TECHNICAL_DEBT.md` · `ARCHITECTURE_TO_BE.md` (synthèse ; le détail est dans `architecture/`) · `TEST_STRATEGY.md` · `IMPLEMENTATION_STATUS.md`.

## Documents cités qui vivent ailleurs

Ces documents sont dans le dépôt documentaire `xxl-lockimmo-strategie` (pas dans celui-ci) : `ENGINEERING_REFERENCE.md`, `PROJECT_INVARIANTS.md`, `REGULATORY_MATRIX.md`, le journal des décisions du kit (`DECISION_LOG.md`) et `G-STRAT/STRATEGIC_DECISIONS.md`. `SECRETS_ROTATION_CHECKLIST.md` y existe aussi, mais **n'est volontairement pas versionné** (sensible). En cas de divergence entre ce dépôt et ces documents, **le dépôt documentaire prévaut** pour les décisions du projet.

## Ce qui n'a pas été fait

Aucune des missions 3 à 9 (corrections de sécurité, normalisation des données, organisations et accès, qualité, graphe, cycle de vie, moteur de workflow) n'est engagée : voir `DECISION_LOG.md` §1bis. Les missions 7 à 9 sont du développement fonctionnel, suspendu par le cadre du projet jusqu'aux entretiens terrain.
