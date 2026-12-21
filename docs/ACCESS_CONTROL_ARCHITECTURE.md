# Contrôle d'accès — état constaté

## Chaîne d'évaluation (code)

1. `AgenceActiveMiddleware` : agence active = choix de session **revalidé** contre `Membre`.
2. `AbonnementMiddleware` (agence active) : niveau complet / lecture / bloqué (402).
3. `RolesMiddleware` : sur les vues `md_*`, `annonces`, `core.*`, écriture exige `donnees.ecrire`, suppression `donnees.supprimer` (route contenant « supprim »).
4. `core.autorisation.peut(user, permission, organisation=None)` : refus par défaut (anonyme, inactif, sans agence, permission inconnue, rôle absent, agence ≠ active, `role_agence` d'une autre agence).
5. Périmètre des données : `core.scope.perimetre_de(user)` (sous‑requête sur l'agence active).
6. Vues d'équipe : `@gerant_requis` + `_membre_de_mon_agence` (404 hors agence) → pas d'IDOR constaté sur les routes de gestion des membres/invitations.

## Défaut de sécurité trouvé et corrigé

`AbonnementMiddleware` résolvait l'abonnement par `organisation__membres__user=user` (**n'importe quelle** agence du compte, `.first()`), pas l'agence active. Un compte membre d'une agence active et d'une agence résiliée pouvait travailler dans l'agence résiliée (contournement du blocage), ou l'inverse. Corrigé : sous‑requête de l'agence active. Test : `tests/test_identite_abonnement_agence_active.py` (RED constaté : 200 au lieu de 402, puis GREEN).

## Écarts restants (non corrigés)

- Pas de ré‑authentification ni de confirmation renforcée pour : changement de rôle, d'e‑mail, de propriétaire/gérant, suppression de compte. Les changements de rôle et invitations sont journalisés (audit), pas protégés par mot de passe.
- Pas de notion de « propriétaire » distincte du rôle gérant.
- Les services de `core.members` prennent un identifiant de membre sans contrôler l'acteur : la garde est dans la vue (`_membre_de_mon_agence`). Défense en profondeur à ajouter si un autre appelant apparaît.
- Aucune API REST dans l'existant (seuls `core.health` et la notification de paiement renvoient du JSON ; la seconde est signée par le fournisseur).
- E‑mail non vérifié : l'acceptation d'une invitation repose sur la possession du jeton envoyé à l'adresse (suffisant), mais l'adresse du compte n'est pas prouvée.
