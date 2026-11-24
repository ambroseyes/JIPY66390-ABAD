# ADR-0003 — PostgreSQL (UE) pour la production, après correction des types

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
SQLite en dur (audit 04, AR-9) : pas de sauvegarde à chaud, pas de concurrence d'écriture sérieuse, pas de contraintes avancées, pas de recherche plein texte. Les types SIRET et téléphones en entiers sont **acceptés sur SQLite mais refusés sur PostgreSQL** (observé : un SIRET à 14 chiffres passe aujourd'hui) ; ils bloqueraient la bascule.

## Décision
Adopter **PostgreSQL hébergé dans l'Union européenne** pour la production. **Corriger d'abord les types** (DB-01, DB-02, DB-03) selon `07_MIGRATION_STRATEGY.md`, puis migrer les données sur une copie avec comparaison des comptages et des sommes. Configuration de la base par l'environnement.

## Conséquences
Contraintes `CHECK` et partielles, index adaptés, recherche plein texte, sauvegardes cohérentes. Coût d'hébergement **à chiffrer** (décision D4) dans le plafond de 300 € par mois.

## Alternatives écartées
Rester sur SQLite (inadapté au multi-utilisateur) ; MySQL (aucun avantage démontré, moins adapté aux contraintes visées).

## Déclencheur de réévaluation
Décision D4 sur l'hébergement.
