# Organisations et adhésions — état constaté

## Modèle existant (réutilisé, aucun nouveau modèle)

- `Organisation` (« agence ») = frontière de tenant. Pas de type ni de statut explicites (écart vs cible, non traité).
- `Membre(user, organisation, role, role_agence)` : une adhésion par couple (contrainte `membre_une_adhesion_par_agence`). **Multi‑organisation déjà supporté** ; rôle différent par agence.
- `Role` système : gérant / collaborateur / lecture seule ; `RoleDefini` : rôles propres à une agence (permissions par agence).
- `Invitation(organisation, email, role, jeton_hash, expire_le, utilisee_le, revoquee_le)` : jeton jamais stocké en clair (SHA‑256), 7 jours, usage unique, jamais le rôle gérant, quota de places via `core.politiques`.
- Pas de dates de validité ni de statut sur l'adhésion (suppression de la ligne = départ). Écart vs cible, non traité.

## Contexte actif

`AgenceActiveMiddleware` lit la clé de session `agence_active_id` **et ne la retient que si une adhésion existe** pour ce compte (sinon retombe sur la plus ancienne adhésion). `views_agences.choisir` refuse (404) toute agence dont le compte n'est pas membre. Les droits (`core.autorisation.peut`), le périmètre des fiches (`core.scope`) et — depuis cet audit — l'abonnement suivent l'agence active.

## Cycle de vie

- Création de compte : une agence est créée avec le compte (`core.signals`), le compte en est gérant. L'invitation supprime cette agence vide.
- Invitation d'un compte existant : lui seul accepte, connecté avec la même adresse (`accepter_pour_compte_existant`).
- Retrait (`members.retirer`) : met fin à l'adhésion de cette agence seulement ; refus de retirer soi‑même ou le dernier gérant actif.
- Désactivation globale refusée pour un compte multi‑agences.
- Rattachement des données personnelles à une organisation : jamais automatique ; `core/rattachement.py` fournit le mécanisme explicite (non modifié).

## Fourni par d'autres branches (non fusionné)

Comptes (évolution personnel → professionnel) : branche « évolution des comptes ». Non vérifié ici.
