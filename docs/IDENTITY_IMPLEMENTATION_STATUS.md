# Statut d'implémentation — audit identité (branche `feat/audit-identite`)

Dernière exécution : 2026-12-21, tests ciblés uniquement (jamais la suite complète : disque quasi plein).

## Défauts corrigés (RED → GREEN)
| # | Défaut | Correctif | Test |
|---|---|---|---|
| 1 | Doublon de compte par la casse de l'e‑mail à l'inscription | `UserForm.clean_email` (iexact sur e‑mail et username) — `accounts/forms.py` | `tests/test_identite_email_unique.py` |
| 2 | Abonnement d'une autre agence du compte appliqué (contournement d'une agence résiliée) | Sous‑requête agence active — `abonnements/middleware.py` | `tests/test_identite_abonnement_agence_active.py` |

## Ajouts
- `core/diagnostic_comptes.py` + commande `diagnostiquer_comptes` (lecture seule) — `tests/test_diagnostic_comptes.py`.
- Tests transversaux : `tests/test_identite_transversal.py` ; migration/compatibilité : `tests/test_identite_migration_compat.py`.

## Résultats (tests ciblés, tous OK à la dernière exécution)
test_identite_email_unique, test_identite_abonnement_agence_active, test_diagnostic_comptes (8), test_identite_transversal (11), test_identite_migration_compat (5), plus non‑régression : test_public_signup, test_per_account_uniqueness, test_abonnements, test_performance_requetes. **Suite complète non exécutée.**

## Fourni par d'autres branches, non fusionné, non vérifié
Identités fédérées (`identites`), profil progressif (`profils`), évolution des comptes (`comptes`), offres/quotas (`abonnements`).

## Reste à faire / risques résiduels
- Unicité d'e‑mail non garantie en base ; connexion sensible à la casse.
- Pas de vérification d'e‑mail, pas de ré‑authentification pour les opérations sensibles, pas de notion de propriétaire.
- `Organisation` sans type/statut ; `Membre` sans statut ni dates de validité.
- Services `core.members` sans contrôle d'acteur (garde dans les vues).
- Migration non testée sur une copie de base réelle.
- Conformité à l'architecture cible **non déclarée** : seuls les points ci‑dessus sont prouvés.
