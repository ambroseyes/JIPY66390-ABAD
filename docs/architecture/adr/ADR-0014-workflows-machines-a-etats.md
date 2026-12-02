# ADR-0014 — Workflows : machines à états explicites et composables

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Le cycle de vie existe déjà en partie (mandat, projet de mandat). La mission exige des workflows composables, avec autonomie à trois niveaux et validation humaine.

## Décision
Modéliser chaque cycle de vie par une **machine à états explicite** (états, transitions autorisées, permissions et événements par transition) ; une **table de tâches** suit les actions en attente, validées ou escaladées. **Un événement déclenche plusieurs actions sans dupliquer la logique**. Pas de moteur générique (BPMN) ni de monolithe de workflow.

## Conséquences
Lisible, testable (chaque transition a un test), modifiable sans tout casser. Nécessite de décrire les cycles avec le métier avant de coder.

## Alternatives écartées
Moteur BPMN ou Temporal (exploitation et complexité disproportionnées) ; logique de transition dans les vues (duplication).

## Déclencheur de réévaluation
Des processus longs, parallèles ou durables qui dépassent des machines à états simples.

## Mise à jour du 2026-12-01
Premier code : `core/machine.py` (machines immuables validées à la construction, permission, garde, effet, événement par transition ; état relu sous verrou). Machine de référence : `md_conformite/cycle.py`, **non encore branchée** aux vues. Plan : `docs/architecture/10_CYCLE_DE_VIE.md`.

Le moteur de tâches (`core/taches.py`) applique cette décision : la table `Tache` suit les actions en attente, validées, escaladées ou échouées ; chaque état est une transition de machine. Voir `docs/architecture/11_MOTEUR_AUTONOMIE.md`.
