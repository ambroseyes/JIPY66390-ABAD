# Plan de migration des comptes existants

Mis à jour sur `livraison/v2-premium` (HEAD `2c8973a`). Les applications `identites`, `profils`, `comptes`, `abonnements` sont désormais branchées dans `INSTALLED_APPS` ; leurs migrations existent : `identites/0001`, `profils/0001-0002`, `comptes/0001-0002`, `abonnements/0001-0005`, `audit/0001-0012`.

## Principes

Aucune fusion automatique. Aucun identifiant modifié. Migrations additives. Historiques immuables (`EvenementAbonnement`, `AcceptationJuridique`, `EvenementIdentite`, `EvenementCompte`, journal d'audit) conservés. La phase de diagnostic est en lecture seule.

## Étapes

1. **Diagnostiquer** : `python manage.py diagnostiquer_comptes [--json]` sur une copie représentative (lecture seule, sortie = identifiants numériques). Constats : `compte_sans_agence`, `compte_plusieurs_agences`, `email_vide`, `email_doublon` (casse ignorée), `identifiant_different_de_l_email`, `agence_sans_membre`, `agence_sans_gerant_actif`, `abonnement_manquant`, `role_d_une_autre_agence`, `plusieurs_profils_de_type`, `fiches_sans_agence`.
2. **Résoudre les ambiguïtés à la main** (doublons d'e-mail, e-mails vides, agences sans gérant) : décision humaine, une par une.
3. **Reprise** : `core.services.reprise_des_comptes()` donne une agence personnelle aux comptes sans adhésion ; rejouable, jamais de fusion.
4. **Index d'unicité de l'e-mail** (insensible à la casse) : seulement quand `email_doublon` vaut 0 sur chaque base. Forme proposée, étapes préalables et retour : `docs/livraison/dettes/P1-auth.md`, section « Décision — unicité de l'e-mail en base » (D-P1-07). **Non appliqué.** La migration ne doit pas être générée dans l'application tierce `auth`.
5. **Déploiement** : `python manage.py migrate` en tâche séparée (le conteneur ne migre pas au démarrage : `Dockerfile`, `docs/ops/CONTENEUR.md`) ; `Procfile` : `postdeploy: python manage.py migrate --noinput`.

## Preuves

`tests/test_diagnostic_comptes.py`, `tests/test_identite_migration_compat.py`, `tests/test_migration_comptes.py`, `tests/test_p1_unicite_email_base.py` (index évalué sur la base de test, non appliqué). Suite complète : 3804 OK sur `e924999`.

## Non fait

- Aucun essai sur une copie de base réelle ni sur PostgreSQL.
- Aucune contrainte d'unicité en base.
- Le rejeu aller/retour des migrations d'identité n'a pas été revérifié pour ce document.
