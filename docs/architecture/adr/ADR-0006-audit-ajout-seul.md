# ADR-0006 — Piste d'audit en ajout seul dans la base de données

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Aucune trace des actions sensibles ni des modifications d'écritures (audit 04, DB-13 ; SEC-10). La durée de conservation n'est pas décidée (à fixer avec le métier et le juridique).

## Décision
Table `AuditEvent` **en ajout seul** : l'application n'a ni mise à jour ni suppression sur cette table (droits de base de données, test). Écriture par un **service unique**. Chaînage de hachage optionnel pour détecter une altération (à décider).

## Conséquences
Traçabilité exploitable sans nouvelle infrastructure. Durée de conservation à décider avec le métier et le juridique.

## Alternatives écartées
Journal fichier (non interrogeable, non structuré) ; service d'audit externe (coût et dépendance sans besoin démontré).

## Déclencheur de réévaluation
Exigence contractuelle d'inviolabilité plus forte (signature, horodatage qualifié).
