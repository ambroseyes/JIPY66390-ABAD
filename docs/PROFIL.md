# Profil progressif (`profils`)

Tout est facultatif : un compte venu d'un fournisseur externe n'a que son nom et son e-mail. Le profil se complète au fil des opérations, et chaque opération ne réclame que ce qu'elle exige.

## Contenu
- `models.ProfilUtilisateur` (1-1 avec `auth.User`) : coordonnées, activité, préférences, `statut` explicite. Nom, prénom et e-mail restent sur `auth.User`.
- `valeurs.lire_valeurs(user)` : valeur effective (profil > fiches d'inscription existantes > rien). Lecture seule, ne crée rien.
- `completude` : liste déclarative des champs, `progression(user)`, `exiger(user, fonctionnalite)`.
- `acces` : `@profil_requis("souscrire_offre")` / `ProfilRequisMixin` redirigent vers le formulaire contextuel (`next` contrôlé).
- `sections` : registre des sections de « Mon compte ».
- Écrans : `/informations-personnelles/`, `/profil-professionnel/`, `/completer/`.

## État du profil : `etat_profil(user)` (`profils/etat.py`)
| État | Condition |
|---|---|
| `SUSPENDED` | `statut == "suspendu"` (l'emporte sur tout) |
| `PENDING_VERIFICATION` | `statut == "en_verification"` |
| `COMPLETE` | aucun statut explicite et tous les champs comptés sont renseignés |
| `INCOMPLETE` | sinon, y compris : pas de profil, utilisateur anonyme, statut inconnu |

- Défaut sûr : en cas de doute, jamais `COMPLETE`. Aucune écriture, aucun profil créé par la lecture.
- Le `statut` est additif (migration `0002`, défaut vide) et **absent de tous les formulaires** : l'utilisateur ne peut ni se suspendre ni lever sa suspension. Seul un opérateur ou un processus de vérification le pose (admin, ou code serveur).
- Un profil `SUSPENDED` **ne bloque pas la lecture de ses données** (pages du profil, `lire_valeurs`, `progression`). Les autres modules décident, d'après `etat_profil`, d'autoriser ou non une opération : cette décision n'est pas branchée ici.

## Tests
`tests/test_profils_completude.py`, `test_profils_sections.py`, `test_profils_vues.py`, `test_profils_etat.py`.

## Limites
- Aucun module métier ne consomme encore `etat_profil` (à brancher par fonctionnalité).
- Pas d'écran d'administration du `statut`, pas de journal d'audit de ses changements, pas de transition contrôlée (à faire avec `AuditEvent`).
- Les valeurs de repli viennent des fiches `accounts` ; elles ne sont pas migrées vers `ProfilUtilisateur`.
