# Architecture de référence (état constaté)

Lu dans `src/settings.py` (`INSTALLED_APPS`) et dans l'arborescence, HEAD `2c8973a`.

## Applications du projet

| Application | Rôle constaté |
|---|---|
| `accounts` | Inscription (3 types), connexion, `EmailAuthBackend`, modèles `UserImmoNoPro`, `EntrepriseUserImmo`, `EtablissementUserImmo`, réacceptation des CGU |
| `identites` | Identités externes (Google, Microsoft, Apple), flux OIDC, journal immuable `EvenementIdentite`, limitation de débit |
| `profils` | `ProfilUtilisateur` (progressif, facultatif), complétude, état `etat_profil` |
| `comptes` | Évolution des comptes : transformations (`comptes/transformations/`), propriété d'organisation, journal immuable `EvenementCompte` |
| `abonnements` | Plans, quotas, abonnement, paiements reçus, changements de formule |
| `audit` | Journal d'audit `AuditEvent` |
| `core` | Agence, membres, portée par agence, documents juridiques, acceptations |
| `annonces` | Accueil et « premiers pas » |
| `md_reg`, `md_cptable`, `md_etat_lieu`, `md_extranet`, `md_GED`, `md_finance`, `md_travaux`, `md_transaction`, `md_syndic`, `md_locative`, `md_conformite` | Modules métier. `md_syndic` et `md_transaction` : coquilles (D-L3-06, D-L3-07) |

Applications tierces déclarées : `django.contrib.*`, `widget_tweaks`, `phonenumber_field`.

## Utilisateur et authentification : un seul système

- **Un seul modèle utilisateur** : `django.contrib.auth.User`. Le type de compte (particulier, professionnel, entreprise) ne crée pas un autre utilisateur : il est porté par l'agence (`core.models.TypeCompte`) et par `ProfilUtilisateur.type_utilisateur`.
- **Authentification Django** : `AUTHENTICATION_BACKENDS = ModelBackend + accounts.authentication.EmailAuthBackend` (`src/settings.py`). L'e-mail sert d'identifiant de connexion.
- **Identités externes** : `identites.IdentiteExterne` rattache un `(fournisseur, sujet)` à un `User` existant ou créé. Ce n'est pas un second système d'identité : la connexion par fournisseur ouvre une session Django du même `User`. Jamais de fusion automatique sur l'e-mail seul.
- **Sessions** : sessions Django ; moteur de session et cache par `session_et_cache_depuis_env()` (Redis si `DJANGO_REDIS_URL`).
- Aucun doublon constaté : une seule application, un seul `INSTALLED_APPS`, un seul modèle d'utilisateur.

## Limites connues de cette architecture

Unicité de l'e-mail seulement en mémoire, non en base (D-P1-07). Pas de vérification d'adresse par jeton (D-P1-04). `etat_profil` ne restreint aucune opération (D-P1-06). Détail : `docs/livraison/DETTES.md`.
