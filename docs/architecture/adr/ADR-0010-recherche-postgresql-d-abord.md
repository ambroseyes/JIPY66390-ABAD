# ADR-0010 — Recherche : PostgreSQL d'abord, pas de moteur dédié

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Aucune recherche n'existe (audit 05, UX-03). L'échelle visée est celle de petites agences.

## Décision
Implémenter recherche et filtres avec **PostgreSQL** (recherche plein texte et `pg_trgm`) sur mandats, personnes, biens et documents.

## Conséquences
Aucun composant supplémentaire. Limite : recherche sémantique ou multi-critères très lourde à reconsidérer.

## Alternatives écartées
Elasticsearch ou Meilisearch (exploitation, synchronisation des index sans besoin).

## Déclencheur de réévaluation
Recherche transversale lente **mesurée** à grande échelle.
