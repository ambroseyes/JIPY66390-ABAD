# ADR-0001 — Monolithe modulaire Django, sans microservices

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Le projet est un monolithe Django de ≈ 5 800 lignes applicatives, 12 applications, déployé comme une seule unité (audit 02). Les modules solides (`md_reg`, `md_GED`) sont testés. L'équipe dispose de 6 h par semaine (REQ-DEC-23) et d'un budget de 300 € par mois.

## Décision
Conserver Django comme base unique (REQ-DEC-09) et le structurer en **monolithe modulaire** : applications à responsabilités nettes, dépendances descendantes uniquement, communication par services et événements.

## Conséquences
Un seul déploiement, une seule base, peu d'exploitation. La discipline de modularité repose sur des **tests d'architecture** (imports interdits). Une extraction ultérieure reste possible (cf. `07_MIGRATION_STRATEGY.md` §6).

## Alternatives écartées
Microservices (coût d'exploitation, supervision, cohérence des données : disproportionné) ; réécriture dans un autre cadre (aucun bénéfice démontré).

## Déclencheur de réévaluation
Un module a un besoin de montée en charge, de déploiement ou d'équipe **mesuré** et distinct des autres.
