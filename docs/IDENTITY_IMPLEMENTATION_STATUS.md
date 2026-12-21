# Statut d'implémentation — identité

Mis à jour sur `livraison/v2-premium` (HEAD `2c8973a`). Remplace la version de la branche `feat/audit-identite` (exécution du 2026-12-21, tests ciblés, « suite complète non exécutée »). Détail par exigence : `docs/livraison/avancement/P1-auth.md`.

## Preuves globales

- Suite complète : **3804 tests OK sur `e924999`**. Sur `2c8973a` : résultat inconnu (exécution en cours à la rédaction).
- Recette réelle sur le serveur 192.168.88.148, 21/12/2026 : trois inscriptions → connexion → espace → compte, HTTP 200.
- Fournisseurs externes : **simulés** (`tests/support_identites.py`), jamais le vrai Google, Microsoft, Apple.

## Application par application

| Application | Dans `INSTALLED_APPS` | Statut | Tests |
|---|---|---|---|
| `accounts` | oui | Inscription 3 types, retour après connexion, message d'e-mail déjà utilisé : VERIFIED | `test_inscription_parcours` (5), `test_parcours_ux` (19), `test_p1_session_et_recuperation` (10), `test_identite_email_unique` |
| `identites` | oui | Flux OIDC, PKCE S256, annulations, type de compte, liaison, limitation : VERIFIED **sur jetons de test**. Vrais fournisseurs : BLOCKED | `test_identites_jeton`, `test_identites_parcours`, `test_identites_liaison`, `test_p1_fournisseurs` (4), `test_p1_type_compte` (7), `test_p1_limitation` (7), `test_inscription_federee_boutons` (3) |
| `profils` | oui | Profil progressif, complétude, états : VERIFIED. Aucun module n'en tire de restriction (D-P1-06) | `test_profils_completude`, `test_profils_etat`, `test_profils_sections`, `test_profils_vues`, `test_p1_etats_compte` (4) |
| `comptes` | oui | Transformations, propriété d'organisation, journal : tests présents | `test_comptes_transformations`, `test_comptes_organisation`, `test_comptes_garanties`, `test_comptes_vues`, `test_migration_comptes` |
| `abonnements` | oui | Offres, quotas, changement de formule : tests présents ; `abonnements/middleware.py` ne prend en compte que l'agence active (`test_identite_abonnement_agence_active`) | `test_abonnements`, `test_paiements` |
| `audit` | oui | Journal d'audit : tests présents | `test_audit`, `test_matrice_audit` |

« Tests présents » signifie que les modules existent dans `tests/` et sont dans la suite complète verte sur `e924999`. Leur contenu n'a pas été relu pour ce document.

## Défauts corrigés depuis la version précédente

| Défaut | Correctif | Test |
|---|---|---|
| Doublon de compte par la casse de l'e-mail à l'inscription | `UserForm.clean_email` (`accounts/forms.py`) | `tests/test_identite_email_unique.py` |
| Abonnement d'une autre agence du compte appliqué | Sous-requête sur l'agence active (`abonnements/middleware.py`) | `tests/test_identite_abonnement_agence_active.py` |
| `next` perdu à la connexion ; message d'adresse indisponible jamais affiché ; type de compte perdu par fournisseur | Voir `P1-auth.md` (commits `6222b39`, `db6d035`) | `test_p1_*` |

Outil de diagnostic : commande `diagnostiquer_comptes` (lecture seule) et `core/diagnostic_comptes.py`, `tests/test_diagnostic_comptes.py`.

## Reste à faire

- Preuve avec les vrais fournisseurs (D-P1-01, BLOCKED).
- Unicité de l'e-mail en base (D-P1-07), après diagnostic à zéro doublon sur chaque base.
- Vérification d'adresse par jeton (D-P1-04) ; énumération et limitation de l'inscription par e-mail (D-P1-03, D-P1-05, D-R-03).
- Aucune ré-authentification demandée hors liaison, déliaison et réauthentification de fournisseur : non revérifié pour ce document.
- Migration non testée sur une copie de base réelle ; PostgreSQL non rejoué.

Toute déclaration de conformité à l'architecture cible reste **non déclarée** : seuls les points ci-dessus sont documentés.
