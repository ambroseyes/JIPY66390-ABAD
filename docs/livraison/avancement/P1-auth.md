# Avancement P1 — consolidation de l'authentification

Départ : `a909aa0` (branche `livraison/p-auth`). États : TODO · IN_PROGRESS · BLOCKED · IMPLEMENTED · VERIFIED · DONE (implémenté ET vérifié) · DEFERRED.
Tests ciblés uniquement (jamais la suite complète).

## Ce qui est prouvé, et ce qui ne l'est pas

- **Simulé (tests)** : tous les tests de fournisseurs utilisent un fournisseur FACTICE (`tests/support_identites.py`) : paire de clés RSA/EC générée à l'exécution, vrais JWT signés avec cette clé de test, points d'accès jeton et JWKS interceptés. Ils prouvent la logique de validation de XXL-Lockimmo (state, nonce, PKCE S256, issuer, audience, signature, expiration, `sub`).
- **NON prouvé** : la compatibilité avec le vrai Google, Microsoft ou Apple (URL, formats réels, secret client Apple, relais d'e-mail réel, consentement). Aucun identifiant réel n'existe ; rien n'a été inventé ni simulé comme « réussi ». Preuve réelle = à faire avec de vrais identifiants (D-P1-01).
- Un fournisseur dont les variables `IDENTITES_<CODE>_*` manquent est masqué (bouton absent) et sa route répond 404 — jamais simulé.

## Tableau

| ID | Exigence | Existant | Action | Preuve (test) | État |
|---|---|---|---|---|---|
| P1-1a | state, nonce, PKCE S256, issuer, audience, signature, expiration, `sub` immuable | Déjà codés et testés | Audit, + preuve que le `code_verifier` envoyé au fournisseur correspond au `code_challenge` S256 | `test_identites_jeton`, `test_identites_parcours`, `test_p1_fournisseurs.PkceTests` | VERIFIED (jetons de test) |
| P1-1b | Annulation OAuth (`access_denied`, Apple `user_cancelled_authorize`) | Connexion déjà testée | Ajout : annulation Apple en form_post, annulation lors d'une liaison (retour aux méthodes, rien de lié) | `test_p1_fournisseurs.AnnulationTests`, `AnnulationLiaisonTests` | VERIFIED |
| P1-1c | Jamais de fusion automatique sur l'e-mail seul | Déjà codé (`FUSION_REFUSEE`) | Audit | `test_identites_parcours.DoublonsEtFusionTests` | VERIFIED |
| P1-1d | Apple : adresse relais, nom une seule fois | Déjà codé | Ajout : une connexion ultérieure sans nom n'efface pas le nom | `test_p1_fournisseurs.AppleNomUneSeuleFoisTests` | VERIFIED (jetons de test) |
| P1-1e | Boutons seulement si configuré, sinon 404 | Déjà codé | Audit | `test_identites_parcours.DisponibiliteTests` | VERIFIED |
| P1-1f | Preuve réelle avec Google/Microsoft/Apple | Impossible sans identifiants | — | — | BLOCKED (externe) → D-P1-01 |
| P1-2a | Type de compte conservé pendant tout le parcours par fournisseur | **Perdu** : le parcours externe n'avait aucun type | `identites/type_compte.py` : `?type=particulier\|professionnel\|entreprise` sur la route de connexion, gardé en session puis dans l'inscription en attente (jamais d'une valeur inconnue) | `test_p1_type_compte.TypeParFournisseurTests` (3 types × 3 fournisseurs) | VERIFIED |
| P1-2b | Compte fédéré : profil, agence, adhésion, rôle initiaux | Deux agences créées par compte fédéré (signal + appel explicite) | Appel explicite retiré (le signal `core` suffit) ; type posé sur l'agence et `ProfilUtilisateur.type_utilisateur` | `test_p1_type_compte` : une seule adhésion, rôle gérant, bon type | VERIFIED |
| P1-2c | Parcours e-mail : agence marquée du bon type | L'agence restait « personnel » pour pro et entreprise | `accounts/views.py` : type posé à la création | `test_p1_type_compte.TypeParEmailTests` | VERIFIED |
| P1-2d | Boutons fournisseur sur les pages d'inscription par type | Absents (gabarits d'accès hors périmètre) | Rien (voir D-P1-02) | — | DEFERRED |
| P1-3a | Retour à la page demandée après connexion | Ignoré (`next` perdu) | `accounts/retour_connexion.py` : `next` mémorisé en session, validé (même site), usage unique ; aussi après connexion par fournisseur | `test_p1_session_et_recuperation.RetourApresConnexionTests` | VERIFIED |
| P1-3b | Mauvais identifiants : message clair | « Données incorrectes » seul | Message complété (renvoie vers « Mot de passe oublié »), identique pour compte connu/inconnu | idem | VERIFIED |
| P1-3c | E-mail déjà utilisé | **Aucun message affiché** (erreur sur un formulaire non rendu) | Erreur reportée sur le champ e-mail ; texte neutre qui ne dit pas « existe » et renvoie vers connexion / mot de passe oublié | `EmailDejaUtiliseTests` | VERIFIED (non-énumération totale : D-P1-03) |
| P1-3d | Récupération du mot de passe | Django standard | Test : réponse identique connu/inconnu, lien à usage → nouveau mot de passe, ancien refusé | `RecuperationTests` | VERIFIED |
| P1-3e | Vérification de l'adresse e-mail (jeton) | **Absente** (le courriel envoyé à l'inscription est un simple lien de connexion) | Rien | — | DEFERRED → D-P1-04 |
| P1-3f | Limitation de débit | Seule la connexion par mot de passe | `identites/limitation.py` sur connexion/retour/inscription/liaison/vérification fournisseur, récupération du mot de passe, transfert de propriété (par compte) | `tests/test_p1_limitation.py` (7) | VERIFIED (inscription par e-mail : D-P1-05) |
| P1-4 | États du compte distincts et testés | `profils/etat.py` (4 états) | Tests de chaque état, compte désactivé, accès d'un profil incomplet/suspendu en lecture | `tests/test_p1_etats_compte.py` | VERIFIED (aucun blocage fonctionnel d'un profil suspendu : D-P1-06) |
| P1-5 | Unicité de l'e-mail en base | Patch mémoire `_unique` ; `makemigrations --check` veut créer `auth/0013` | Évaluation + preuve de l'index proposé ; **non appliqué** | `tests/test_p1_unicite_email_base.py` | DEFERRED (décision dans les dettes) |

Commits : voir le rapport final (`git log a909aa0..HEAD`).
