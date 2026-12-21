# Plan de migration des comptes existants

## Principes
Aucune fusion automatique. Aucun identifiant modifié. Migrations additives. Historiques immuables (`EvenementAbonnement`, `AcceptationJuridique`, journal d'audit) conservés. Retour arrière = ne rien avoir modifié (la phase de diagnostic est en lecture seule).

## Étapes
1. **Diagnostiquer** : `python manage.py diagnostiquer_comptes [--json]` sur une copie représentative (lecture seule ; sortie = identifiants numériques uniquement). Constats : `compte_sans_agence`, `compte_plusieurs_agences`, `email_vide`, `email_doublon` (casse ignorée, **ambiguïté : décision humaine**), `identifiant_different_de_l_email`, `agence_sans_membre`, `agence_sans_gerant_actif`, `abonnement_manquant` (essai implicite), `role_d_une_autre_agence`, `plusieurs_profils_de_type`, `fiches_sans_agence`.
2. **Résoudre les ambiguïtés** à la main (doublons d'e‑mail, e‑mails vides, agences sans gérant) depuis l'administration, une par une.
3. **Reprise** : `core.services.reprise_des_comptes()` donne une agence personnelle aux comptes sans adhésion ; rejouable, jamais de fusion (prouvé).
4. Seulement ensuite, envisager une contrainte d'unicité insensible à la casse sur l'e‑mail (migration additive, après disparition des doublons).
5. Brancher les apps des autres branches (identités fédérées, profils, évolution des comptes, offres) : **non vérifié ici**.

## Preuves exécutées
`tests/test_diagnostic_comptes.py`, `tests/test_identite_migration_compat.py` (comptes incomplets, doublons, multi‑agences, abonnement et historique préservés, reprise rejouable).

## Non fait
Test sur une copie de base réelle (aucune donnée de production disponible ici) ; contrainte d'unicité en base.
