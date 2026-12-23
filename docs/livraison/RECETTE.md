# Recette — inscription, authentification et affichage

**Mise à jour du 22/12/2026 :** la section « Recette du 22/12/2026 sur le serveur » ci-dessous complète les tableaux datés de `2c8973a`.

Branche `livraison/v2-premium`, HEAD `2c8973a` à la rédaction d'origine. Cette procédure se déroule pas à pas dans un navigateur sur le serveur déployé. Elle sépare ce qui a déjà été prouvé de ce qui ne l'a pas été.

Le mandat (`XXL-Lockimmo_Mission_Claude_Code_V2.md`, §9) demande aussi, dans ce fichier, un tableau « route, rôle, résultat, test, limite, décision » pour chaque UI et chaque INV. **Ce tableau n'est pas produit ici** : le détail par identifiant est dans `docs/livraison/avancement/L1-pilote.md` à `L4-pilotage.md`.

## Recette du 22/12/2026 sur le serveur (192.168.88.148:9011, code `4446f45` + `Caddyfile`)

Méthode : requêtes HTTP (≈ 375), anonymes puis connectées avec 3 comptes de recette. Aucun navigateur, aucun appareil réel.

| Contrôle | Résultat | Statut |
|---|---|---|
| Pages publiques (accueil, 3 inscriptions, CGU, connexion, récupération), `healthz`, `readyz` | 200, `text/html` ou JSON, un `<h1>`, `viewport` | VÉRIFIÉ |
| 19 ressources statiques (CSS, JS, police, images, manifeste) | 200, bon type | VÉRIFIÉ |
| 34 routes protégées en anonyme | 302 vers la connexion (`/admin/` : vers `/admin/login/`), `/metrics/` 403, aucun export accessible | VÉRIFIÉ |
| Inscription puis connexion, 3 types | 302 vers `/XXL-IMMO`, puis `/XXL-IMMO/accueil` | VÉRIFIÉ |
| ≈ 60 pages d'espace par type | 200, sans erreur 500 | VÉRIFIÉ |
| Déconnexion (POST) puis accès protégé | refermé (302) | VÉRIFIÉ |
| Mot de passe oublié, adresse inconnue | même réponse qu'une adresse connue | VÉRIFIÉ |
| `http://…:9011/` après correctif | 308 vers `https://…:9011/` ; avant : 400 sans `Content-Type` | VÉRIFIÉ ; À VÉRIFIER sur téléphone |
| Mêmes réponses pour iPhone, iPad, Android, ordinateur | identiques | VÉRIFIÉ |
| Soumission des formulaires de création, pages à identifiant, exports et téléchargements, e-mails reçus, isolation entre agences | non testés | À VÉRIFIER |

Défauts relevés : lien de réacceptation des CGU vers `/accounts/login/` (404) ; `<title>` de `/compte/organisation/` contenant du HTML brut ; HSTS, CSP et Permissions-Policy absents ; `robots.txt`, `sitemap.xml`, `favicon.ico` en 404 ; 5 documents juridiques « non publié ».

## Niveaux de preuve (utilisés dans toute la page)

| Niveau | Sens |
|---|---|
| **PROUVÉ par test automatique** | Un test nommé de `tests/` le vérifie, base SQLite de test, horloge figée. |
| **PROUVÉ sur le serveur réel** | Constaté par l'opérateur sur 192.168.88.148 le 21/12/2026. Aucun journal n'est stocké dans le dépôt. |
| **SIMULÉ** | Fournisseurs OAuth remplacés par un fournisseur factice : paire de clés générée à l'exécution, jetons JWT signés par cette clé de test, points d'accès « jeton » et « JWKS » interceptés (`tests/support_identites.py`). **Jamais le vrai Google, Microsoft ou Apple.** |
| **NON PROUVÉ** | Aucune exécution, ou exécution impossible faute d'accès. |

## Ce qui est prouvé et ce qui ne l'est pas

| Sujet | Niveau | Détail |
|---|---|---|
| Suite complète | PROUVÉ par test automatique sur `e924999` : **3804 tests OK**. Sur `2c8973a` : **résultat inconnu** (exécution en cours à la rédaction). | `2c8973a` ajoute seulement les boutons fournisseur des pages d'inscription. |
| Inscription des 3 types → connexion → espace → compte, accueil « premiers pas » | PROUVÉ sur le serveur réel (21/12/2026, tous HTTP 200) **et** par test | `tests/test_inscription_parcours.py`, `tests/test_premiers_pas.py`, `tests/test_parcours_ux.py` |
| CGU V1.0 | Validée et publiée le 21/12/2026 (commit `6da1af7` pour le texte ; la publication est une opération en base) | Sans CGU publiée l'inscription répond 503. |
| Connexion, retour, annulation, liaison par fournisseur | SIMULÉ | `tests/test_identites_*.py`, `tests/test_p1_fournisseurs.py`, `tests/test_p1_type_compte.py` |
| Mêmes parcours avec le vrai Google, Microsoft, Apple | NON PROUVÉ | Aucun identifiant réel (D-P1-01). Compatibilité des URL, formats réels, secret client Apple, relais d'e-mail Apple et consentement non éprouvés. |
| Rendu visuel dans un navigateur (esthétique, tiroir, modales, impression) | NON PROUVÉ | Mesure de débordement faite sous Playwright sur pages enregistrées (`docs/ux/verification/mesure_responsive.py`), aucune vérification visuelle. |
| PostgreSQL local | NON PROUVÉ | Les tests tournent sous SQLite. Le job `tests-postgresql` du mandat n'a pas été rejoué dans cette livraison. |
| Couverture, `scripts/ci.sh` | NON PROUVÉ | Aucune mesure fournie. |

## Préparation

1. Ouvrir le site (192.168.88.148, port de déploiement indiqué dans `docs/ops/`).
2. Disposer de trois adresses e-mail neuves (une par type) et d'une quatrième déjà utilisée par un compte existant.
3. Pour le niveau « fournisseurs », n'ouvrir cette partie que si les variables `IDENTITES_*` sont renseignées (section « Mise en service »). Sinon les boutons sont absents et les routes `/identites/<fournisseur>/…` répondent 404 : c'est le comportement attendu, pas un défaut.
4. Prévoir un navigateur avec outils de développement pour fixer la largeur de la fenêtre.

## Procédure pas à pas

### 1. Inscription des trois types

Page de choix : `/creation-comptes/` (nom de route `accounts_register_index`). Pages par type : `/creer-comptes/particulier`, `/creer-comptes/pro`, `/creer-comptes/entreprise`.

| Étape | Action | Résultat attendu | Niveau de preuve |
|---|---|---|---|
| 1.1 | Ouvrir le choix de type | Trois cartes (Particulier, Professionnel, Entreprise) avec intitulé, usages, icône ; aucun texte « Lorem » | Test : `ChoixDuTypeTests` |
| 1.2 | Choisir **Particulier**, remplir le formulaire, laisser la case CGU décochée, valider | Refus avec un résumé d'erreurs annoncé ; aucun compte créé | Test : `test_incomplete_or_invalid_submissions_create_nothing_and_explain_why` |
| 1.3 | Cocher la case CGU (version et empreinte vérifiées par le serveur), valider | Compte créé, retour sur la page de connexion avec un message lisible | Test + serveur réel |
| 1.4 | Se connecter avec ce compte | Arrivée dans l'espace ; l'accueil affiche les « premiers pas » du type (particulier : bien, locataire, document) | Test (`tests/test_premiers_pas.py`) + serveur réel (HTTP 200) |
| 1.5 | Ouvrir « Mon compte » (`/XXL-IMMO/mon-compte/`) | Page affichée, HTTP 200 | Serveur réel |
| 1.6 | Répéter 1.2 à 1.5 avec **Professionnel** (premiers pas : mandat, bien, locataire) | Idem | Test + serveur réel |
| 1.7 | Répéter 1.2 à 1.5 avec **Entreprise** (premiers pas : mandat, bien, équipe si droit de gérer l'équipe) | Idem | Test + serveur réel |
| 1.8 | Vérifier chaque lien des « premiers pas » | Aucun lien mort (200 ou 302) | Test : `test_every_link_of_the_welcome_steps_resolves_for_that_user` |

### 2. Mauvais identifiants

| Étape | Action | Résultat attendu | Niveau de preuve |
|---|---|---|---|
| 2.1 | Se connecter avec une adresse connue et un mot de passe faux | Message clair renvoyant vers « Mot de passe oublié » | Test : `test_wrong_credentials_never_reveal_…` (P-08, P1-3b) |
| 2.2 | Se connecter avec une adresse inconnue | **Même message**, aucune indication sur l'existence du compte | Même test |
| 2.3 | Enchaîner les échecs | Blocage temporaire (la limitation de la connexion par mot de passe existait avant) | Audit : action `connexion_bloquee` ; limitation des routes d'identités : `tests/test_p1_limitation.py` (7) |

### 3. E-mail déjà utilisé

| Étape | Action | Résultat attendu | Niveau de preuve |
|---|---|---|---|
| 3.1 | S'inscrire avec l'adresse d'un compte existant, y compris avec une autre casse | Message à côté du champ e-mail, texte neutre, liens vers connexion et récupération ; aucun compte créé | Test : `test_a_duplicate_email_is_explained_next_to_the_field_…`, `EmailDejaUtiliseTests` |
| 3.2 | Constater la limite | Le refus reste visible : un visiteur peut encore déduire qu'une adresse est prise | Limite connue : D-P1-03, D-R-03 |

### 4. Annulation côté fournisseur (OAuth)

À dérouler seulement avec des fournisseurs configurés. Départ : `/identites/<google|microsoft|apple>/connexion?type=particulier` (ou `professionnel`, `entreprise`).

| Étape | Action | Résultat attendu | Niveau de preuve |
|---|---|---|---|
| 4.1 | Sur la page du fournisseur, refuser ou annuler | Retour sur la page de connexion avec un message ; aucun compte créé, aucune session | **SIMULÉ** : `test_p1_fournisseurs.AnnulationTests` (`access_denied`, Apple `user_cancelled_authorize` en `form_post`) |
| 4.2 | Annuler pendant une **liaison** depuis « Méthodes de connexion » | Retour aux méthodes, rien de lié | **SIMULÉ** : `AnnulationLiaisonTests` |
| 4.3 | Vérifier les événements `echec` du journal d'identité (`EvenementIdentite`) | Raison courte, aucun jeton ni code | **SIMULÉ** (tests du journal) ; **NON PROUVÉ** avec un vrai fournisseur |

### 5. Perte de session et retour `next`

| Étape | Action | Résultat attendu | Niveau de preuve |
|---|---|---|---|
| 5.1 | Connecté, copier l'adresse d'une page métier ; se déconnecter (`/logout/`) | — | — |
| 5.2 | Ouvrir cette adresse déconnecté | Redirection vers la connexion avec `?next=` ; message « Votre session a expiré… » | Test (P-09) |
| 5.3 | Se connecter | Retour à la page demandée, non à l'accueil ; `next` à usage unique, limité au même site | Test : `test_p1_session_et_recuperation.RetourApresConnexionTests` |
| 5.4 | Refaire avec un `next` vers un autre site | Ignoré, retour à l'accueil | Même module de tests |
| 5.5 | Idem après une connexion par fournisseur | Même retour | **SIMULÉ** |
| 5.6 | Nouvelle version des CGU publiée pendant une session ouverte | Redirection vers `/conditions-generales/nouvelle-version/?suite=…` ; acceptation ou refus | Test : `tests/test_reacceptation_cgu.py` (17). Une publication est vue au plus 60 s plus tard (D-L2-08) |

### 6. Mobile, tablette, desktop

Fixer la largeur de la fenêtre à : 320, 390, 430 (mobile), 768 (tablette), 1024, 1280, 1920 (desktop), puis 640 à la place de 1280 en zoom 200 %. Pages à parcourir : choix de type, les trois formulaires, connexion, accueil, une liste, un tableau, une modale, « Mon compte ».

| Contrôle | Résultat attendu | Niveau de preuve |
|---|---|---|
| Aucun défilement horizontal de la page à 320, 390 et 640 | Aucun | Mesure Playwright (154 motifs de pages) ; 430, 768, 1024, 1280, 1920 mesurés avant la dernière retouche du fil d'Ariane |
| Fil d'Ariane et nom d'agence sans troncature | Texte complet, retour à la ligne | Mesure |
| Tableaux : conteneur défilant au clavier (`role="region" tabindex="0" aria-label`) | Défilement horizontal contenu | `tests/test_responsive_p2.py` (15) |
| Modales : hauteur bornée, plein écran à 40 rem et moins | Contenu défilant, bouton de fermeture accessible | Test CSS seulement ; **NON PROUVÉ en navigateur** |
| Menu tiroir : ouverture, Échap, focus | Fonctionne | Vérifié par lecture du code (P2), **pas mesuré en navigateur** |
| Cibles tactiles ≥ 44 px | 13 à 17 cibles restent plus petites à ≤ 768 px sur 3 pages `/compte/*` et 2 liens en ligne | Limite connue (P2, défaut 4) |
| Impression | Fond clair, navigation masquée | `tests/test_impression_l2.py` (4) ; **non vérifié visuellement** |
| Esthétique générale | À juger par une personne | **NON PROUVÉ** |

## Mise en service : ce qu'il faut fournir

### Fournisseurs d'identité

Variables d'environnement lues par l'application (`docs/identites/DECISIONS.md`, `deploy/local/docker-compose.yml`). Un fournisseur dont une variable obligatoire manque est masqué.

| Fournisseur | Variables | Origine |
|---|---|---|
| Google | `IDENTITES_GOOGLE_CLIENT_ID`, `IDENTITES_GOOGLE_CLIENT_SECRET` | Application créée chez Google |
| Microsoft | `IDENTITES_MICROSOFT_CLIENT_ID`, `IDENTITES_MICROSOFT_CLIENT_SECRET` ; option `IDENTITES_MICROSOFT_TENANT` (défaut `common`) | Application créée chez Microsoft |
| Apple | `IDENTITES_APPLE_CLIENT_ID` (Services ID), `IDENTITES_APPLE_TEAM_ID`, `IDENTITES_APPLE_KEY_ID`, `IDENTITES_APPLE_PRIVATE_KEY` (PEM, `\n` accepté) | Compte développeur Apple |
| Général | `IDENTITES_URL_PUBLIQUE` : base de l'URL publique, derrière un proxy | URL publique définitive |

Adresses de retour à déclarer chez chaque fournisseur :

- `<URL publique>/identites/google/retour`
- `<URL publique>/identites/microsoft/retour`
- `<URL publique>/identites/apple/retour`

Après renseignement, dérouler la section 4 et une connexion réelle par fournisseur en préproduction, puis le journal d'identité (test de clôture de D-P1-01 : parcours manuel documenté et capture du journal). Les secrets ne se mettent ni dans le dépôt ni dans une capture (`docs/ops/ROTATION_SECRETS.md`).

### Autres éléments

| Élément | Détail | Source |
|---|---|---|
| URL publique | Nom de domaine et HTTPS définitifs ; `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `IDENTITES_URL_PUBLIQUE` cohérents | `.env.example`, `src/settings.py` |
| Premier gérant | Commande `python manage.py creer_gerant --email … --agence "…" --base-url https://…` ; lien d'activation à usage unique, valable 3 jours, transmis par un canal sûr. L'inscription publique est fermée par défaut en production (`DJANGO_PUBLIC_SIGNUP`) | `docs/ops/PREMIER_GERANT.md` |
| Documents juridiques restants (5) | Seules les CGU sont publiées. Restent à valider puis publier : CGV (`cgv-1.0.fr.md`), mentions légales (`mentions_legales-1.0.fr.md`), politique de confidentialité (`confidentialite-1.0.fr.md`), DPA (`dpa-1.0.fr.md`), politique de cookies (`cookies-1.0.fr.md`), dans `core/documents_juridiques/`. La publication est une action humaine, jamais faite par le code | `docs/DOCUMENTS_JURIDIQUES.md` |
| Contact d'assistance public | Dépend de la publication des mentions légales | D-L2-05 |
| Profils sociaux du pied de page | `SOCIAL_*_URL` (5 variables), vides par défaut | `docs/livraison/avancement/L2-ui.md` (UI-06) |
| Cache partagé (Redis) | Sans lui, la limitation de débit est par processus | D-R-10 |
| Décisions humaines ouvertes | Unicité de l'e-mail en base (D-P1-07), opt-in marketing (D-L2-01), comptes sans preuve CGU (D-L2-02) | `docs/livraison/DETTES.md` |

## Retour arrière

Le caractère additif de toutes les migrations de la livraison n'a pas été revérifié pour ce document (les fichiers par lot indiquent des migrations vérifiées aller/retour pour L3). Le retour arrière d'un déploiement applicatif consiste à redéployer l'image précédente ; aucune procédure de retour de base n'est écrite dans ce document. Voir `docs/ops/CONTENEUR.md` et `docs/ops/SAUVEGARDE.md`.


## Déploiement du 22/12/2026 (`8d04ef7`) — vérifié sur la 148

- Poussée de `livraison/v2-premium` : `5cc835f..8d04ef7` (`origin` relu = `8d04ef7`). Sauvegarde de la base avant déploiement : `~/abad-sauvegardes/abad-20261222T135855Z.dump` (667 647 octets). Code envoyé par `git archive`, image `app` reconstruite, `app` et `proxy` recréés ; `db` et `cache` non touchés.
- **Vérifié** : quatre conteneurs sains ; `manage.py check` sans anomalie ; aucune migration en attente ; fichiers `.env` absents de l'image `app` (`ls` dans le conteneur) ; `/` 200, `/XXL-IMMO` 200, `/healthz/` 200 ; en-têtes `Cache-Control: no-store, private`, `Permissions-Policy`, `Content-Security-Policy-Report-Only` ; page protégée sans session → 302 vers `/XXL-IMMO?next=/compte/organisation/` ; iPhone et iPad : `text/html` 200 sans `Content-Disposition` (HTTP seulement, aucun appareil réel).
- **Durée d'inscription (SEC-02 / D-R-03)** : avant correctif 1,45 s (neuve) / 0,05 s (connue) ; après correctif, médianes **0,853 s / 0,845 s** (5 essais chacune, tous 302, numéros de téléphone neufs à chaque essai). La latence SMTP réelle et les écritures en base ne sont pas égalisées. Six comptes de test `duree-…@exemple.test` ont été créés sur la 148 par cette mesure et n'ont pas été supprimés (décision de purge en attente).
- **Constaté, non corrigé** : réutiliser un numéro de téléphone déjà pris renvoie 200 « Ce numéro est déjà pris en compte » (indice sur les champs uniques, reste de D-R-03) ; `/accounts/login/` reste 404 (chemin Django par défaut, sans route ; seule la redirection des pages protégées est corrigée).
- **Non vérifié** : SEC-03 (durée de connexion) ; journaux du nouveau conteneur (erreur `/app/.gunicorn` non réexaminée) ; HSTS (valeur 0) ; certificat toujours auto-signé ; titre de page `/compte/organisation/` côté serveur ; PostgreSQL pour la suite de tests.

## Déploiement du 22/12/2026 (`5628280`) — vérifié sur la 148

Sauvegarde préalable de la base : `abad-20261222T155854Z.dump` (669 734 octets). Image `app` **et** image `init` reconstruites (l'image `init` a la sienne). Les migrations sont jouées avec le **rôle propriétaire** (`DJANGO_DATABASE_URL_OWNER`), jamais avec `abad_app` : un premier essai dans le conteneur `app` a échoué (« must be owner of table ») et PostgreSQL a tout annulé, rien n'a été appliqué.

Migrations appliquées : `md_finance` 0008 et 0009, `md_locative` 0018, `md_travaux` 0009. Contrôle préalable en lecture seule : 2 durées de prêt, 0 inconvertible ; les trois tables `md_travaux` étaient vides.

| Contrôle | Résultat mesuré |
|---|---|
| Services app, db, cache, proxy | tous démarrés |
| `/`, `/XXL-IMMO`, `/healthz/`, `/readyz/` | 200 |
| Migrations en attente | 0 |
| Durées de prêt | entiers `[84, 240]` (étaient des chaînes) |
| `check --deploy` | seul `security.W004` (HSTS à 0, connu) ; aucun `identites.W001/W002` |
| Mot de passe proche de l'e-mail à l'inscription | refusé (200 avec message), compte non créé |
| Mot de passe robuste | accepté (302) |
| Échecs de connexion, compte existant et compte inconnu | `[200×5, 429×3]` dans les deux cas, corps du 429 identique (4 891 caractères) : pas d'énumération |

Non prouvé sur la 148 : le plafond de 20 échecs par compte depuis des adresses différentes (il faut plusieurs adresses sources), l'inactivité de session (désactivée par défaut, aucune valeur choisie), le contrôle du contenu des fichiers (tests locaux seulement). Des comptes de test jetables `@exemple.test` ont été créés pour ces mesures et restent sur le serveur (19 comptes, aucun administrateur) ; leur suppression demande une autorisation.

## État du 23/12/2026 : poussé mais non déployé

`livraison/v2-premium` est poussée à `b56bc1c` (GitHub). La 148 est restée à `5628280` et est **injoignable depuis le 23/12** (SSH expire, ping à 100 % de perte) : aucune sauvegarde ni aucun déploiement n'a pu être fait depuis.

À déployer, après sauvegarde, avec la procédure ci-dessus (image `app` et `init`, migrations en rôle propriétaire) :

- `124dd96` : `select_for_update(of=("self",))` dans `abonnements/services.py`. Sous PostgreSQL, un verrou `FOR UPDATE` est refusé sur le côté nullable d'une jointure externe (`plan_suivant`) : le changement de formule d'abonnement échouerait probablement sur la 148. **Non vérifié sur le serveur.**
- Garde `/readyz/` entre deux tests et scripts de contrôle (tests uniquement, sans effet sur l'application).

Sans migration nouvelle dans ces commits.
