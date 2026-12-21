# Comptes : types, transformations, adhésions

Application Django `comptes`. Le **type de compte** est un attribut de l'agence (`core.Organisation.type_compte`), indépendant du rôle, de l'offre et des permissions. Aucune transformation ne crée un utilisateur, ne copie ni ne supprime de donnée métier.

## Types et chemin d'évolution

| Depuis | Scénario | Vers |
|---|---|---|
| personnel | `personnel_vers_professionnel` (profil pro + périmètre des données à choisir explicitement) | professionnel |
| professionnel | `professionnel_vers_equipe` | équipe |
| équipe | `equipe_vers_entreprise` (SIRET) | entreprise |

Les agences existantes sont « personnel » (`db_default`, migration `core/0016`). Les types ne donnent aucune permission.

## Squelette commun (`comptes/base.py`)

`planifier()` (lecture seule : situation actuelle/future, conséquences, coût, bloqueurs) puis `appliquer(motif)` : une transaction atomique, agence verrouillée (`verrouiller_agence`), autorisation et bloqueurs revérifiés sous verrou, idempotente (second appel = `deja_applique`), écrit un `EvenementCompte` **immuable** dans la même transaction (échec du journal = rien n'est modifié). Les vues exigent POST + CSRF + case cochée + mot « CONFIRMER ».

## Adhésions et propriété

| Scénario | Qui | Règles |
|---|---|---|
| `membre_vers_administrateur` | gérant de la même agence | motif obligatoire |
| `rattachement_organisation` | le compte invité (adresse = celle de l'invitation) | jamais gérant, jamais de partage des données personnelles, quota de places |
| `depart_organisation` | le membre lui-même | supprime **uniquement** son adhésion ; refusé au propriétaire, au dernier gérant actif et si c'est sa seule agence |
| `transfert_propriete` | propriétaire actuel | mot de passe ressaisi (ré-authentification), motif obligatoire, confirmation, le nouveau propriétaire (membre actif) devient gérant, l'ancien reste gérant |
| `revocation_invitation` | qui a le droit `EQUIPE_GERER` dans l'agence | invitation de **cette** agence seulement ; refusée si déjà acceptée ou expirée ; idempotente |

**Propriétaire** (`ProprieteOrganisation`, migration `comptes/0002`) : un seul par agence, distinct du rôle de gérant. Sans ligne, le gérant actif le plus ancien est propriétaire implicite (`droits.proprietaire_de`), donc aucune agence existante n'est migrée à la main.

**Concurrence** : toutes ces opérations verrouillent la ligne d'agence puis les adhésions (`select_for_update`) ; la révocation verrouille aussi l'invitation, que l'acceptation consomme par `UPDATE … WHERE revoquee_le IS NULL AND utilisee_le IS NULL`. Révocation et acceptation simultanées : une seule réussit.

## Écrans

`/compte/evolution/`, `/compte/organisation/` (membres, invitations en attente, transfert, départ), `…/rejoindre/<jeton>/`. Toute action vise l'agence ACTIVE revalidée côté serveur ; un identifiant d'une autre agence donne 404.

## Migrations

`comptes/0001` (dépend de `core/0016_organisation_type_compte`), `comptes/0002_propriete_organisation`.

## Tests

`tests/test_comptes_transformations.py`, `test_comptes_garanties.py`, `test_comptes_vues.py`, `test_comptes_organisation.py`. Les tests de concurrence exigent PostgreSQL (`DJANGO_DATABASE_URL`) et sont ignorés sous SQLite.

## Limites connues

- Pas de limitation de débit sur la ressaisie du mot de passe du transfert (à brancher sur celle de la connexion).
- La ré-authentification est « mot de passe ressaisi dans la même requête », pas un horodatage de session.
- Le propriétaire implicite dépend de l'ordre des adhésions tant qu'aucun transfert n'a eu lieu.
- Pas de notification e-mail au nouveau propriétaire ni à l'invité révoqué.
- La révocation existe aussi dans `core.views.equipe_revoquer_invitation` (journal d'audit, sans `EvenementCompte`) : deux chemins à unifier.
