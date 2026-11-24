# ADR-0002 — Rendu serveur d'abord ; API REST seulement au premier consommateur

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
Il n'existe aucune API aujourd'hui et aucun consommateur : l'interface est rendue côté serveur (audit 02, AR-6). Ajouter Django REST Framework maintenant créerait une seconde surface à sécuriser (autorisation, périmètre, limitation) sans usage.

## Décision
Ne pas ajouter d'API tant qu'aucun consommateur réel n'existe. Au premier (portail propriétaire ou locataire, PWA, intégration), ajouter DRF **sous `/api/v1`**, comme seconde porte sur les **mêmes services métier**, avec les conventions de `04_API_ARCHITECTURE.md`.

## Conséquences
Pas de dette d'API non utilisée ; les conventions sont déjà fixées, donc l'ouverture est rapide et cohérente.

## Alternatives écartées
API ouverte d'emblée (surface inutile) ; GraphQL (complexité d'autorisation, pas de besoin) ; services Django Ninja (rien ne justifie de changer de bibliothèque tant que DRF couvre le besoin).

## Déclencheur de réévaluation
Premier consommateur d'API validé par le terrain.
