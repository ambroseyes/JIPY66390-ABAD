# ADR-0004 — L'organisation est la frontière de tenant ; le périmètre est appliqué par l'accès aux données

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Aucune notion d'organisation : la propriété est une clé `user` par fiche (audit 02, AR-1). Les trous SEC-01 à SEC-03 viennent de CRUD recopiés où chaque copie filtre ou non par compte (QL-01).

## Décision
Introduire `Organisation` et `Membre`, et faire de l'**organisation** le tenant. Le périmètre est porté par un **modèle abstrait et un `QuerySet`** (`pour(requête)`), des vues génériques et un `ScopedModelForm` ; un objet d'une autre organisation répond **404**. Pas de middleware « magique » qui masquerait la règle : le périmètre est explicite dans le code d'accès.

## Conséquences
Corrige à la source les accès par identifiant et les clés étrangères forgées. Exige une migration de la propriété (Phase 2) conditionnée à la décision D3.

## Alternatives écartées
Un schéma par tenant ou une base par tenant (complexité d'exploitation disproportionnée à l'échelle visée) ; filtrage par middleware seul (contournable, peu lisible) ; conserver `user` (ne répond pas au besoin d'équipe).

## Déclencheur de réévaluation
Un client impose une isolation physique contractuelle.
