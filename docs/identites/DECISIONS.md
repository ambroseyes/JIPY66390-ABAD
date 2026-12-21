# Identités fédérées (Google, Microsoft, Apple) — décisions

Application `identites`. Connexion et création de compte par fournisseur OpenID Connect, liaison et déliaison depuis « Mon compte > Méthodes de connexion ».
Tout est testé avec un fournisseur **simulé et signé** (`tests/support_identites.py`) : rien n'a été éprouvé contre les vrais Google, Microsoft ou Apple.

## Modèle
- `IdentiteExterne` = (fournisseur, sujet). Le sujet est le `sub` immuable du fournisseur (Microsoft : `tid:sub`). **L'e-mail n'est jamais une clé.**
- Un compte a au plus une identité par fournisseur ; une identité n'appartient qu'à un compte (deux contraintes d'unicité).
- `EvenementIdentite` : journal immuable (ni modification ni suppression). Il ne garde ni jeton, ni code, ni sujet en clair (empreinte de 16 caractères).
- `FluxAuthentification` : state (stocké haché), nonce et vérificateur PKCE ; usage unique, 10 minutes, effacés à l'usage. Aucun jeton du fournisseur n'est conservé.

## Flux et validation
- Code d'autorisation + PKCE S256, `state` lié à la session du navigateur, nonce vérifié dans l'id_token.
- id_token : signature par le JWKS du fournisseur (RS256 uniquement), issuer, audience (et `azp` si plusieurs), `exp`, `iat`, nonce.
- Microsoft : issuer reconstruit depuis le `tid` signé (tenant configurable, défaut `common`). Son e-mail n'est jamais tenu pour vérifié : `User.email` reste vide.
- Apple : retour en `form_post` (POST inter-sites sans cookie). Le POST ne fait que déposer le code côté serveur (route exemptée de CSRF, sans effet sur un compte) puis répond 303 vers un GET qui porte la session. Le nom n'est fourni qu'une fois ; l'e-mail peut être un relais.
- Un fournisseur dont une variable d'environnement manque est masqué et sa route répond 404.

## Création et doublons
- Jamais de fusion automatique : si un compte porte déjà l'e-mail (ou l'identifiant) reçu, certifié ou non, la connexion est refusée avec un message qui explique comment lier depuis le compte existant ; l'événement `fusion_refusee` est journalisé.
- La création respecte `PUBLIC_SIGNUP` et exige une CGU en vigueur. Une page de confirmation avec la case CGU précède la création ; le profil vérifié attend côté serveur (15 minutes, consommé une seule fois), la session ne porte qu'un jeton.
- Compte, identité, preuve d'acceptation (`enregistrer_acceptation`) et agence (`creer_organisation_pour`) sont créés dans une seule transaction.
- Compte sans mot de passe utilisable ; identifiant technique aléatoire (`fed-…`). Aucun téléphone ni adresse n'est demandé.
- Point d'accroche profil : `comptes._assurer_profil` appelle `profils.services.assurer_profil(user)` si l'application `profils` est installée (branche `feat/profil-progressif`), sinon ne fait rien. À vérifier à la fusion.

## Opérations sensibles
- Liaison, déliaison et ré-authentification par un fournisseur exigent une **authentification récente** (10 minutes, `IDENTITES_REAUTH_SECONDES`). L'horodatage est posé en session par le signal `user_logged_in` (connexion par mot de passe ou fournisseur), ou par la page « Confirmer que c'est bien vous » (mot de passe, limité par `login_throttle`, ou fournisseur déjà lié).
- La liaison est revérifiée au retour du fournisseur (la fenêtre peut avoir expiré) ; le retour doit venir du compte qui l'a demandée.
- Déliaison : le compte est verrouillé (`select_for_update`) ; on ne retire jamais la dernière méthode (mot de passe utilisable compris).
- Chaque succès et chaque refus est journalisé.

## Limites connues
- Pas de limitation de débit sur `/identites/<fournisseur>/connexion` ni sur le retour ; elle reste à faire au niveau du proxy.
- Pas de logos de marque (aucun dans le catalogue d'icônes) : boutons textuels.
- Un compte fédéré sans e-mail (Microsoft) ne peut pas utiliser « Mot de passe oublié » pour se donner un mot de passe tant qu'il n'a pas d'e-mail.
- Pas de flux d'e-mail à vérifier pour rattacher un e-mail non certifié.
- `joserfc` est utilisé directement (dépendance d'authlib) ; HTTP via `urllib`.

## Variables d'environnement
Google : `IDENTITES_GOOGLE_CLIENT_ID`, `IDENTITES_GOOGLE_CLIENT_SECRET`.
Microsoft : `IDENTITES_MICROSOFT_CLIENT_ID`, `IDENTITES_MICROSOFT_CLIENT_SECRET`, option `IDENTITES_MICROSOFT_TENANT`.
Apple : `IDENTITES_APPLE_CLIENT_ID` (Services ID), `IDENTITES_APPLE_TEAM_ID`, `IDENTITES_APPLE_KEY_ID`, `IDENTITES_APPLE_PRIVATE_KEY` (PEM, `\n` accepté).
Option générale : `IDENTITES_URL_PUBLIQUE` (base de l'URL de retour derrière un proxy). URL de retour à déclarer chez chaque fournisseur : `<base>/identites/<google|microsoft|apple>/retour`.
