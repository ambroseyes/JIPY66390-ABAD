# ADR-0009 — Fichiers : stockage privé ; objet compatible S3 à l'hébergement

**Statut :** PROPOSÉ · **Date :** 2026-11-24 · **Liens :** `docs/architecture/01_GLOBAL_ARCHITECTURE.md`, `docs/audit/`

## Contexte
La GED a déjà un stockage privé local, avec téléchargement réservé au propriétaire (tests). Les images de `md_travaux` et le logo extranet sont sous `MEDIA_ROOT` public (SEC-15).

## Décision
Tous les fichiers dans un **stockage privé** ; en production, **objet compatible S3 hébergé dans l'UE**, chiffré au repos, avec **liens temporaires signés**. Validation du type réel et de la taille, quarantaine avant mise à disposition (à chiffrer).

## Conséquences
Durabilité et sauvegarde des fichiers. Remplace le volume local. Coût à chiffrer (décision D4).

## Alternatives écartées
Volume local en production (pas de durabilité) ; fichiers publics (exposition).

## Déclencheur de réévaluation
Décision D4.
