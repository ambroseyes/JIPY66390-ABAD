# ADR-0013 — Property Intelligence Graph en relationnel, pas de base de graphe

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Les relations immobilières (propriétaire, bien, bail, document, travaux) sont des relations à profondeur faible et connue. `md_locative` est vide : le modèle n'existe pas encore.

## Décision
Modéliser le **graphe métier dans PostgreSQL** (clés étrangères, tables d'association, vues et requêtes récursives pour les arbres de biens) et exposer une **chronologie** par bien via les événements et l'audit. Pas de Neo4j.

## Conséquences
Pas de second moteur à exploiter ni à synchroniser. La valeur se démontre sur des requêtes réelles avant toute réévaluation.

## Alternatives écartées
Neo4j (aucune requête de parcours profond démontrée) ; jointures ad hoc dans les vues (couplage, duplication).

## Déclencheur de réévaluation
Requêtes de parcours profondes **mesurées** et non servies par le relationnel.
