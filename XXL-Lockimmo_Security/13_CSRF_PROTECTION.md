# 13 — Protection CSRF (SEC-09)

Base : `45b1c07`. Aucune vulnérabilité trouvée.

## IN-04 — exemptions — FIXED AND VERIFIED (aucun défaut ; garde ajoutée)
Deux `csrf_exempt` seulement, justifiés :
1. `abonnements.views.paiement_notification` : webhook, signature HMAC-SHA256 en temps constant (secret vide = refus), idempotence par `(fournisseur, référence)` (un rejeu ne change rien). Pas d'horodatage signé : un rejeu est inoffensif grâce à l'idempotence ; périmètre du travail « paiements », non modifié.
2. `identites.views.retour` : retour Apple `form_post`, ne dépose qu'un code lié à un `state` inconnu de l'attaquant.
Test : `test_the_csrf_exemptions_are_exactly_the_two_justified_exemptions` (liste fermée, parcours de tout le résolveur ; l'ancien test ne scannait que 9 applications). Mutation : `@csrf_exempt` ajouté à `enregistrer_reglement` → RED ; annulé → GREEN.

## IN-05 / IN-06 — POST sans jeton, origine étrangère — FIXED AND VERIFIED
- Avec `enforce_csrf_checks`, un POST authentifié sans jeton sur chaque route est refusé (403), sauf les deux exemptions ; `/healthz/` et `/readyz/` répondent 405.
- Un jeton valide avec `Origin: https://evil.example`, ou `Origin: null`, est refusé (403).
- `CSRF_TRUSTED_ORIGINS` : sans joker, schéma obligatoire, https hors développement (`src/settings.py:41-52`).

## IN-07 — GET qui écrit — FIXED AND VERIFIED
`test_a_get_never_modifies_the_business_data_of_its_owner` : le propriétaire ouvre en GET toutes les routes ; aucune table métier ne change. Complète `test_destructive_get` (qui n'inspecte que `.delete()` dans les méthodes `get`).

## Risque résiduel
Pas d'API sous cookie de session avec PUT/PATCH/DELETE trouvée. Les écritures par jeton de portail sont dans le périmètre d'un autre agent.
