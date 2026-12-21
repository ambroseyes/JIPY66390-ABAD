# Architecture d'identité — état constaté et écarts

Branche `feat/audit-identite` (base `efd2753` + authlib). Tout ce qui est dit « constaté » a été lu dans le code ; « prouvé » renvoie à un test exécuté (voir `IDENTITY_IMPLEMENTATION_STATUS.md`).

## Architecture initiale constatée

| Concept cible | Réalité dans le code | Fichier |
|---|---|---|
| User permanent | `django.contrib.auth.User` (un seul modèle utilisateur). L'identifiant interne est la clé primaire ; il ne dépend ni de l'abonnement ni de l'organisation. | `accounts/models.py` |
| Type de compte | Trois profils 1‑1 optionnels (`entrep`, `etabl`, `particulier`) accrochés au `User` : le type ne crée pas un autre utilisateur. Rien n'empêche techniquement d'avoir plusieurs profils (signalé par le diagnostic). | `accounts/models.py` |
| E‑mail | Sert d'identifiant de connexion (`EmailAuthBackend`) et de `username` à l'inscription. L'unicité n'est **pas** une contrainte de base : `User._meta.get_field('email')._unique = True` n'agit que sur la validation de formulaire (sensible à la casse). | `accounts/models.py`, `accounts/authentication.py` |
| ExternalIdentity | Absent de cette branche. Fourni par la branche « identités fédérées » (app `identites`), **non encore fusionné**. | — |
| UserProfile / complétude | Absent (profils par type de compte seulement). Fourni par la branche « profil progressif » (app `profils`), **non encore fusionné**. | — |
| Vérification de l'e‑mail | Aucune : l'adresse n'est pas confirmée à l'inscription. | `accounts/views.py` |
| Sessions | Table `SessionUtilisateur` (liste/fermeture), fermeture immédiate à la désactivation. Cookies `Secure` hors développement. CSRF actif ; `DJANGO_CSRF_TRUSTED_ORIGINS` sans joker. Pas de CORS configuré. | `core/sessions.py`, `src/settings.py` |

## Écarts relevés (code lu)

1. **Doublon d'e‑mail par la casse** : « Bob@x » et « bob@x » étaient deux comptes. **Corrigé** (voir statut).
2. Unicité d'e‑mail non garantie en base : **non corrigé** (une contrainte exigerait de résoudre d'abord les doublons existants ; lancer `diagnostiquer_comptes`).
3. Connexion sensible à la casse de l'e‑mail (un compte stocké en minuscules refuse « Bob@x »). Pas une faille ; confort à traiter avec l'unicité.
4. Aucune ré‑authentification pour les opérations sensibles (voir `ACCESS_CONTROL_ARCHITECTURE.md`).
5. Aucun secret OAuth dans le code de cette branche (authlib seul est ajouté ; la configuration relève de la branche fédérée).
