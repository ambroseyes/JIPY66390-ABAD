# ADR-0008 — Pas de Redis ni de Celery avant un besoin mesuré

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Les besoins identifiés (échéances, rappels, relances) sont **périodiques** ; l'alerte d'échéances est calculée à l'affichage (audit 02, AR-7). Aucune page n'a de latence mesurée posant problème.

## Décision
Utiliser des **commandes de gestion planifiées par le système** pour les traitements périodiques. N'introduire **Redis** (cache, sessions, file) puis **Celery** que si une latence ou un traitement long déclenché par l'utilisateur est **mesuré** et ne se règle pas autrement.

## Conséquences
Moins de composants à exploiter et à superviser. Les traitements longs (OCR, exports volumineux) pourront déclencher la réévaluation.

## Alternatives écartées
Celery dès maintenant (courtier, travailleurs, supervision pour un besoin périodique simple) ; cache applicatif sans mesure.

## Déclencheur de réévaluation
Tâche longue déclenchée par l'utilisateur, ou latence de page mesurée.
