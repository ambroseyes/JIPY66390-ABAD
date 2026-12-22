# Architecture d'identité — état constaté

Mis à jour sur `livraison/v2-premium` (HEAD `2c8973a`). Tout ce qui est dit « constaté » vient de la lecture de `accounts/`, `identites/`, `profils/`, `comptes/`, `abonnements/`, `audit/`, `src/settings.py`. Ce document remplace la version de la branche `feat/audit-identite` (base `efd2753`), qui décrivait ces applications comme « non fusionnées » : elles sont maintenant dans `INSTALLED_APPS`.

## Concepts et réalité dans le code

| Concept | Réalité | Fichier |
|---|---|---|
| Utilisateur | Un seul modèle : `django.contrib.auth.User`. L'identifiant interne est la clé primaire. | `accounts/models.py` |
| Type de compte | Profils 1-1 optionnels par type d'inscription (`UserImmoNoPro`, `EntrepriseUserImmo`, `EtablissementUserImmo`) ; type d'agence `core.models.TypeCompte` ; type déclaré `profils.models.TypeUtilisateur` (personnel, professionnel, équipe, entreprise). Le type ne crée pas un autre utilisateur. | `accounts/models.py`, `core/models.py`, `profils/models.py` |
| Authentification par mot de passe | `ModelBackend` + `accounts.authentication.EmailAuthBackend` (l'e-mail sert d'identifiant). | `src/settings.py` |
| Identité externe | `IdentiteExterne(user, fournisseur, sujet, email, email_verifie, …)` ; sujet = `sub` immuable ; contraintes d'unicité `(fournisseur, sujet)` et `(user, fournisseur)`. Fournisseurs enregistrés : Google, Microsoft, Apple. Aucun jeton conservé. | `identites/models.py`, `identites/fournisseurs/registre.py` |
| Flux en cours | `FluxAuthentification` : `state` haché, nonce, vérificateur PKCE, usage unique, inscription en attente d'acceptation des CGU. | `identites/models.py`, `identites/flux.py` |
| Journal d'authentification | `EvenementIdentite`, immuable (connexion, inscription, liaison, déliaison, réauthentification, échec, rejeu refusé, fusion refusée…). Pas de jeton, code ni sujet en clair. | `identites/models.py`, `identites/journal.py` |
| Profil progressif | `ProfilUtilisateur` 1-1 avec `User`, tous champs facultatifs, statut explicite (`en_verification`, `suspendu`). États dérivés `INCOMPLETE`, `PENDING_VERIFICATION`, `COMPLETE`, `SUSPENDED` par `etat_profil(user)`. | `profils/models.py`, `profils/etat.py` |
| Transformations de compte | Scénarios planifiés puis appliqués dans une transaction, journal immuable `EvenementCompte`, propriétaire d'organisation `ProprieteOrganisation`. Scénarios : `personnel_vers_professionnel`, `professionnel_vers_equipe`, `equipe_vers_entreprise`, `membre_vers_administrateur`, `rattachement_organisation`, `depart_organisation`, `revocation_invitation`, `transfert_propriete`. | `comptes/transformations/`, `comptes/models.py` |
| Abonnement | `Plan`, `QuotaPlan`, `FonctionnalitePlan`, `Abonnement`, `EvenementAbonnement` (immuable), `PaiementRecu`, `ChangementFormule` (immuable) ; `AbonnementMiddleware`. Paiement : `FournisseurManuel` par défaut. | `abonnements/models.py`, `src/settings.py` |
| Audit | `AuditEvent`, actions dont `connexion`, `connexion_bloquee`, `invitation_*`, `role_modifie`, `membre_*`, `gerant_cree`, `agence_changee`. | `audit/models.py` |
| Sessions | Sessions Django, table `SessionUtilisateur` (liste et fermeture), cookies `Secure` hors développement. | `core/sessions.py`, `src/settings.py` |

## Règles constatées

- **Jamais de fusion automatique** sur l'e-mail seul : un compte déjà porteur de l'e-mail reçu refuse la connexion fédérée (événement `fusion_refusee`).
- Le type de compte choisi à l'inscription est conservé pendant le parcours par fournisseur (`identites/type_compte.py`, paramètre `?type=`).
- Liaison, déliaison et réauthentification exigent une authentification récente (`IDENTITES_REAUTH_SECONDES`, 10 minutes par défaut) ; on ne retire jamais la dernière méthode de connexion.
- Retour à la page demandée après connexion : `accounts/retour_connexion.py` (`next` en session, même site, usage unique).
- Limitation de débit : `identites/limitation.py` (routes d'identités, récupération du mot de passe, transfert de propriété).

## Écarts restants

1. **Unicité de l'e-mail non garantie en base** : `_unique = True` n'agit que sur la validation de formulaire (`UserForm.clean_email`, insensible à la casse). Décision et index proposé dans `docs/livraison/dettes/P1-auth.md` (D-P1-07), non appliqué.
2. **Aucune vérification de l'e-mail par jeton** à l'inscription (D-P1-04).
3. **`etat_profil` ne restreint aucune opération** (D-P1-06).
4. Limitation de débit absente de l'inscription par e-mail (D-P1-05) ; énumération d'adresses encore possible (D-P1-03, D-R-03).
5. **Aucune preuve contre les vrais Google, Microsoft, Apple** : tout est testé avec un fournisseur factice signé (D-P1-01).
6. Compte fédéré Microsoft : l'e-mail n'est jamais tenu pour vérifié, `User.email` reste vide (`docs/identites/DECISIONS.md`).
