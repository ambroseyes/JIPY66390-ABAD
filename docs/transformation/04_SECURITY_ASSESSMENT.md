# 04 — Évaluation de sécurité (lecture seule)

- Projet : XXL-LOCKIMMO, branche `livraison/v2-premium`, HEAD `5cc835f`, Django 6.1.3 (`requirements.txt`).
- Date : 2026-12-22. Périmètre : code et configuration. Aucun fichier de code, test ou migration modifié ; aucune requête réseau ; suite de tests non lancée.
- Seules commandes exécutées : lecture de fichiers, `manage.py check --deploy` (DEBUG=false, clé factice aléatoire, base par défaut), mesure locale d'un hachage PBKDF2 (hors serveur).
- Légende des statuts : CONFIRMÉ (preuve directe dans le code, comportement mesuré) · VÉRIFIÉ (lu dans le code, non exécuté) · À VÉRIFIER · BLOQUÉ · REPORTÉ · DÉCISION ATTENDUE. Une affirmation sans preuve est étiquetée HYPOTHÈSE.
- Les valeurs de `deploy/local/.env` n'ont pas été lues ni reproduites (seuls les noms de variables et quelques réglages non secrets l'ont été).

## 1. Synthèse

| Gravité | Nombre | Identifiants |
|---|---|---|
| Critique | 0 | — |
| Élevée | 1 | SEC-01 |
| Moyenne | 7 | SEC-02, 03, 04, 05, 06, 07, 08 |
| Faible | 8 | SEC-09 à SEC-16 |

Aucune faille d'isolation inter-agences (IDOR) exploitable n'a été trouvée sur les vues et selectors parcourus (voir §3). Les faiblesses portent surtout sur l'emballage (image Docker), les en-têtes HTTP, l'énumération de comptes par le temps de réponse et la journalisation de jetons.

## 2. Tableau des constats

### SEC-01 — Élevée — Secrets du déploiement local copiés dans l'image Docker — VÉRIFIÉ (lecture ; `docker build` non lancé)
- Preuve : `Dockerfile:23` `COPY . .` avec contexte `../..` (`deploy/local/docker-compose.yml:41,86`). `.dockerignore:5-6` exclut `.env` et `.env.*`, motifs ancrés à la racine du contexte. Le fichier `deploy/local/.env` (existe, ignoré par Git via `.gitignore:18`) contient `DJANGO_SECRET_KEY`, mots de passe PostgreSQL propriétaire et exécution, `METRICS_TOKEN`, URL de base. Il n'est pas exclu du contexte et entre donc dans une couche de l'image. Les deux services `app` et `init` sont construits ainsi.
- Impact : quiconque obtient l'image (registre, export, support) obtient le rôle propriétaire de la base et la clé de signature des sessions.
- Correction : ajouter `**/.env`, `**/.env.*`, `deploy/*/.env` au `.dockerignore` (ajouter aussi `*.zip`, `*.pdf`, `*.patch` : documents de conception sans lien avec l'exécution) ; faire passer les secrets uniquement par `env_file`/`environment` au lancement (déjà le cas pour `app`) ; régénérer les secrets de toute image déjà construite et partagée (`docs/ops/ROTATION_SECRETS.md`).
- Test de clôture : test qui parse `.dockerignore` et vérifie que `deploy/local/.env` est exclu ; puis `docker build` + `docker run --rm IMAGE sh -c 'test ! -e /app/deploy/local/.env'`.

### SEC-02 — Moyenne — Énumération de comptes par le temps de réponse à l'inscription — CONFIRMÉ (écart mesuré 1,45 s / 0,05 s côté serveur ; cause établie par lecture, non profilée segment par segment)
- Preuve : `accounts/views.py:162-186`. Adresse neuve : `_creer_compte` (`:77-99`) exécute `set_password` (PBKDF2 1 500 000 itérations ; 0,156 s mesurés ici, davantage sur le serveur), trois écritures (utilisateur, profil, acceptation CGU), le signal `core/signals.py:10` qui crée l'agence et l'adhésion, `poser_type_compte`, puis l'envoi d'e-mail. Adresse connue : `compte_portant_cet_email` puis un seul `send_mail` (`:195-202`, `accounts/utility/function.py:23-25`). Les réponses sont identiques (`_reponse_unique`, `:188-193`) mais pas le travail effectué : le chronomètre contredit la protection D-R-03.
- Correction (par ordre de préférence) : (1) répondre avant tout travail dépendant de l'existence : valider, puis déposer une demande dans le moteur de tâches existant (`core/taches.py`) qui crée le compte ou envoie l'information « adresse connue » en arrière-plan ; (2) à défaut, égaliser : exécuter sur le chemin « connu » un `make_password` factice et des écritures équivalentes (fragile) ; (3) ajouter un plancher de durée aléatoire en dernier recours. Appliquer la même règle à `reinitialiser-mot-de-passe/` (Django n'envoie l'e-mail que si le compte existe : HYPOTHÈSE d'écart mesurable avec SMTP réel).
- Test de clôture : test qui mesure sur ≥ 30 appels chacun la médiane adresse neuve vs connue (serveur de test, SMTP simulé de latence fixe) et exige un écart < 50 ms ou un ratio < 1,3 ; test que la réponse (statut, messages, redirection) reste identique.

### SEC-03 — Moyenne — Énumération par le temps de réponse à la connexion (1 hachage contre 2) — VÉRIFIÉ par lecture, mesure sur serveur À VÉRIFIER
- Preuve : `src/settings.py:96-99` déclare deux backends. Pour une adresse inconnue : `ModelBackend` exécute un hachage factice (comportement Django), `EmailAuthBackend` rend `None` sans hacher (`accounts/authentication.py:16-19`) : 1 hachage. Pour un compte existant et un mauvais mot de passe : `ModelBackend` vérifie (1 hachage) puis `EmailAuthBackend` revérifie (`:20`) : 2 hachages, soit environ +0,16 s (hachage mesuré à 0,156 s ici). `username` vaut l'adresse (`accounts/views.py:86`) donc le second backend double le premier.
- Correction : supprimer `EmailAuthBackend` de la connexion par mot de passe (le `ModelBackend` suffit puisque `username == email`) ou lui faire exécuter `make_password` factice quand l'utilisateur est absent et ne vérifier le mot de passe qu'une fois ; conserver `get_user` si des sessions existantes le référencent.
- Test de clôture : test mesurant la médiane de `authenticate()` pour inconnue / connue-mauvais mot de passe (écart < 30 %) ; test unitaire comptant les appels à `check_password`/`make_password` (exactement un par tentative).

### SEC-04 — Moyenne — En-têtes de sécurité manquants : HSTS, CSP, Permissions-Policy — CONFIRMÉ
- Preuve : `manage.py check --deploy` (DEBUG=false) signale `security.W004` (HSTS non défini). `deploy/local/docker-compose.yml:61` fixe `DJANGO_HSTS_SECONDS: "0"`. `deploy/local/Caddyfile:21-25` et `deploy/demo/Caddyfile:5-9` n'ajoutent que `X-Content-Type-Options`, `Referrer-Policy`, `-Server`. Aucun `Content-Security-Policy`, `Permissions-Policy` ni `Strict-Transport-Security` dans `src/`, `core/` ni les Caddyfile (grep). Avec HSTS activé, `check --deploy` signale encore W005 (sous-domaines) et W021 (préchargement) : choix volontaires (`src/settings.py:280-282`).
- Notes : `X-Frame-Options: DENY` est posé par `XFrameOptionsMiddleware` (`settings.py:149`, défaut Django). Le `Referrer-Policy` de Caddy remplace celui de Django (`same-origin`) par `strict-origin-when-cross-origin`, plus permissif ; le portail externe force `no-referrer` (`md_locative/views_portail.py:25`).
- Correction : après essai, `DJANGO_HSTS_SECONDS=3600` puis montée progressive ; ajouter dans Caddy `Permissions-Policy "camera=(), microphone=(), geolocation=()"` et une CSP d'abord en `Content-Security-Policy-Report-Only` (inventorier d'abord les scripts/styles en ligne des gabarits) ; aligner le `Referrer-Policy` sur `same-origin`.
- Test de clôture : test sur la réponse de `/` (client de test) vérifiant `Strict-Transport-Security` quand `DJANGO_HSTS_SECONDS>0` ; contrôle externe de déploiement (`curl -sI`, sur un hôte autorisé) des quatre en-têtes ; `check --deploy` sans W004.

### SEC-05 — Moyenne — Pas de `Cache-Control: no-store` sur les pages authentifiées — CONFIRMÉ
- Preuve : `never_cache`/`add_never_cache_headers` n'apparaissent que sur `core/health.py`, la page de connexion admin (`accounts/admin_throttle.py:24`), la preuve de conformité (`md_conformite/views_preuve.py:36`), les quittances et le portail (`md_locative/views.py:386,643`, `views_portail.py:29`). Aucun middleware ni réglage Caddy ne l'impose aux autres pages (listes de locataires, baux, comptabilité). Après déconnexion, le bouton « Précédent » ou un poste partagé peut ressortir ces pages depuis le cache du navigateur.
- Correction : middleware ajoutant `Cache-Control: no-store, private` aux réponses de `request.user.is_authenticated` (hors `/static/`).
- Test de clôture : test client sur trois pages authentifiées (`index_annones`, liste de baux, liste GED) vérifiant l'en-tête ; absent sur `/static/`.

### SEC-06 — Moyenne — Jetons dans les journaux d'accès gunicorn — CONFIRMÉ (configuration) ; contenu des journaux non inspecté
- Preuve : `Dockerfile:41` et `Procfile` lancent `gunicorn --access-logfile -` avec le format par défaut, qui consigne la ligne de requête complète. Les chemins portent des jetons : `/XXL-IMMO/md_locative/portail/<jeton>/` (réutilisable jusqu'à expiration ou révocation, `md_locative/urls.py:44`), `/invitation/<jeton>/` (`core/urls.py:45`), `/reinitialiser-mot-de-passe/<uid>/<token>/`, `?state=` du retour OIDC. Qui lit les journaux peut ouvrir le portail d'un propriétaire ou d'un locataire. L'application elle-même journalise `url_name`, pas le chemin (`core/observabilite.py`).
- Correction : `--access-logformat` sans `%(U)s`/`%(q)s` (ou masquage `jeton`, `state`, `code`), ou journaux d'accès uniquement côté proxy avec filtre ; durée de conservation courte.
- Test de clôture : test de configuration vérifiant que le format n'inclut ni `%(r)s` ni `%(U)s` ; exécution locale d'une requête portail factice puis recherche du jeton dans la sortie du conteneur (absent).

### SEC-07 — Moyenne — Limitation de débit : trois angles morts — VÉRIFIÉ
- Preuve : (a) Clé `(adresse IP, identifiant)` seulement (`accounts/utility/login_throttle.py:27-29`, 5 échecs / 15 min) : pas de plafond par compte ni global ; une attaque répartie sur de nombreuses adresses, ou du bourrage d'identifiants depuis une adresse sur des comptes distincts, n'est pas freinée au-delà de 5 par couple. (b) `BEHIND_TLS_PROXY` vaut `false` par défaut (`settings.py:21`) : derrière un proxy sans ce réglage, `adresse_du_client` rend l'adresse du proxy (`audit/services.py:39-48`) et tous les clients partagent le même compteur (`identites/limitation.py:26-29`) : 20 inscriptions/connexions fédérées par 5 min pour tout le monde (déni de service). Les compose local et démo posent `true` (`docker-compose.yml:60`). (c) Sans `DJANGO_REDIS_URL` le cache est `LocMemCache` par processus (`src/cacheurl.py:9`) : la limite se multiplie par `WEB_CONCURRENCY` ; et toute panne de cache désactive les limites (échec ouvert, `limitation.py:42-44`, `login_throttle.py:36-38`, choix documenté).
- Contrôle réussi voisin : la lecture de `X-Forwarded-For` prend la dernière valeur, celle que Caddy a ajoutée (`audit/services.py:45`) ; Caddy sans `trusted_proxies` réécrit l'en-tête (comportement par défaut de Caddy v2, non testé ici).
- Correction : ajouter un compteur par compte (identifiant seul, seuil plus haut, ex. 20/h) en plus du couple ; faire échouer le démarrage si `DEBUG=false`, `DJANGO_REDIS_URL` vide et `WEB_CONCURRENCY>1`, ou au moins un avertissement ; documenter `DJANGO_BEHIND_TLS_PROXY=true` comme obligatoire derrière Caddy ; si un CDN s'ajoute devant Caddy, la « dernière valeur » devient l'adresse du CDN : prévoir un nombre de proxies de confiance configurable.
- Test de clôture : tests de la limitation avec 6 clients d'adresses différentes sur un même identifiant (verrou par compte) ; test avec `BEHIND_TLS_PROXY` vrai et `X-Forwarded-For: a, b` (la clé suit `b`).

### SEC-08 — Moyenne — Aucune vérification de propriété de l'adresse e-mail à l'inscription par mot de passe — VÉRIFIÉ (lecture) ; impact À VÉRIFIER
- Preuve : `_creer_compte` (`accounts/views.py:77-99`) crée un compte actif ; l'e-mail envoyé (`send_email_login`) ne contient aucun lien de confirmation et rien n'exige un clic. `identites/parcours.py:34-39` refuse de fusionner un compte fédéré avec un compte existant portant la même adresse. Conséquence : une personne peut réserver l'adresse d'autrui par mot de passe ; la victime ne peut plus s'inscrire par Google/Apple avec cette adresse (message de refus) et doit passer par « mot de passe oublié » pour récupérer la main. Aucune prise de contrôle directe du compte de la victime n'est établie (la fusion automatique est bien refusée).
- Correction : compte créé inactif (ou « non vérifié » sans accès aux données) tant que le lien signé à usage unique envoyé à l'adresse n'a pas été ouvert.
- Test de clôture : test d'inscription puis tentative de connexion avant confirmation (refus), puis après confirmation (succès) ; test d'expiration du lien.

### SEC-09 — Faible — Validateur de similarité inopérant à l'inscription — CONFIRMÉ
- Preuve : `accounts/forms.py:98` appelle `validate_password(cd['password2'])` sans `user` : `UserAttributeSimilarityValidator` (`settings.py:215`) ne compare alors à rien. Les invitations le font correctement (`core/invitations.py:112`, `user=candidat`). Longueur minimale = défaut Django (8) ; aucun contrôle de longueur maximale.
- Correction : passer un utilisateur provisoire (`User(email=..., first_name=...)`) ; envisager `MinimumLengthValidator` à 12.
- Test de clôture : inscription avec mot de passe égal à la partie locale de l'adresse → refusée.

### SEC-10 — Faible — Durée de session longue, sans inactivité — CONFIRMÉ
- Preuve : aucun `SESSION_COOKIE_AGE`, `SESSION_SAVE_EVERY_REQUEST` ni `SESSION_COOKIE_SAMESITE` dans `settings.py` : valeurs Django (14 jours absolus, SameSite=Lax, HttpOnly vrai). Pour une application de gestion locative et comptable, une session volée vit 14 jours. La ré-authentification récente (10 min, `identites/reauth.py:7`) protège les opérations sensibles de méthodes de connexion et le transfert (`comptes/views.py:164`).
- Correction : `SESSION_COOKIE_AGE` 8–12 h avec `SESSION_SAVE_EVERY_REQUEST=True` (inactivité glissante), `SESSION_COOKIE_SAMESITE='Lax'` explicite, `CSRF_COOKIE_SAMESITE` idem.
- Test de clôture : test de réglages ; test d'expiration avec horloge simulée.

### SEC-11 — Faible — Téléversements : contrôle par extension seule, pas de plafond de corps côté proxy — VÉRIFIÉ
- Preuve : `md_GED/validators.py:14-24` (extension + taille ≤ 10 Mo, aucun contrôle du contenu réel) ; le fichier est refusé après réception complète. Aucun `request_body max_size` dans les Caddyfile ; Django n'a pas de plafond global du corps pour les fichiers (`DATA_UPLOAD_MAX_MEMORY_SIZE` ne les couvre pas) : un envoi de plusieurs Go est écrit en fichier temporaire avant refus (HYPOTHÈSE de saturation disque). Atténuations en place : stockage privé hors `MEDIA_ROOT` (`md_GED/storage.py:13-26`), nom aléatoire (`:43-46`), téléchargement en `attachment` (`md_GED/views.py` fin de fichier), `nosniff` (Caddy et Django), pas de chemin issu de l'utilisateur. Logo extranet : `ImageField` (Pillow) limité à 2 Mo (`md_extranet/forms.py:60`), stocké dans `MEDIA_ROOT` ; `urls.py:35` ne sert `/media/` qu'en DEBUG, donc en production le service de ces logos dépend d'un front non versionné (À VÉRIFIER).
- Correction : `request_body { max_size 12MB }` dans Caddy ; contrôle des octets magiques (pdf/png/jpg/zip-OOXML) et antivirus si les documents sont ré-ouverts par d'autres personnes ; documenter qui sert `/media/`.
- Test de clôture : test client envoyant un faux `.pdf` (texte) — refusé ; test Caddy `curl --data-binary @13Mo` → 413 (sur un hôte autorisé).

### SEC-12 — Faible — Fiche prestataire lisible hors périmètre d'agence — CONFIRMÉ (existence) ; portée limitée au nom
- Preuve : `core/views_graphe.py:113` `FICHE_FOURNISSEUR.objects.filter(pk=identifiant).first()` sans filtre d'agence ; le gabarit affiche `fournisseur.name` (`core/templates/core/graphe_contexte.html:37`). `FICHE_FOURNISSEUR` n'a que `name` (`md_locative/models.py:76-80`), sans propriétaire : annuaire global par conception. Un utilisateur connecté avec droit de lecture peut énumérer les noms par identifiant. Les biens listés restent filtrés par le périmètre (`core/recherche.py:81-98`). Même nature, plus faible : `md_locative/views_finance.py:163-164` distingue « filtre sans correspondance » selon que l'agence/le bien existe en base (le calcul, lui, refuse ensuite hors périmètre : `tresorerie.py:66-85`).
- Correction : n'accepter que `fournisseurs_de_l_agence(request.user)` (`recherche.py:100`) pour résoudre l'identifiant ; DÉCISION ATTENDUE si l'annuaire doit rester global.
- Test de clôture : utilisateur de l'agence A demande `?vue=prestataire&fournisseur=<id cité seulement par B>` → liste, pas de nom.

### SEC-13 — Faible — Interface d'administration exposée, sans second facteur — VÉRIFIÉ
- Preuve : `src/urls.py:15` publie `/admin/` ; Caddy ne la restreint pas. La connexion admin est limitée (`accounts/admin_throttle.py`), pas de TOTP.
- Correction : restreindre par réseau ou chemin non standard côté Caddy ; second facteur pour les comptes `is_staff`.
- Test de clôture : requête `/admin/` depuis une adresse non autorisée → 403/404.

### SEC-14 — Faible — Dépendances : vulnérabilités connues non déterminables hors ligne — À VÉRIFIER
- Preuve : `requirements.txt` épingle tout en `==` (dont `django==6.1.3`, `pillow==13.0.0`, `authlib==1.9.12`, `joserfc==1.8.0`, `gunicorn==27.0.1`, `cryptography==50.0.2`, `urllib3==2.8.0`) mais sans empreintes (`uv export --no-hashes`). `pip-audit` n'est pas installé dans le `.venv` ; aucune base de vulnérabilités n'est disponible hors ligne ; je ne prétends donc à aucun CVE. Le CI exécute `pip-audit -r requirements.txt` et `-r requirements-dev.txt` (`.github/workflows/ci.yml:41-44`) : son dernier résultat n'a pas été consulté (GitHub interdit pour cette mission). `Dockerfile:3` : image de base par tag, non par empreinte (note du fichier lui-même).
- Correction : consulter la dernière exécution CI ; installer les empreintes (`uv export` avec hachages, `pip install --require-hashes`) ; épingler l'image par digest.
- Test de clôture : `pip-audit -r requirements.txt` sans vulnérabilité connue ou avec exceptions documentées.

### SEC-15 — Faible — Mode démonstration avec inscription publique sur le serveur local — DÉCISION ATTENDUE
- Preuve : `deploy/local/.env` fixe `DJANGO_DEMO_MODE=true` et `DJANGO_PUBLIC_SIGNUP=true` (noms et valeurs non secrètes lus), `LOCAL_BIND=127.0.0.1` dans ce fichier ; le serveur 192.168.88.148 n'a pas été consulté. Si `LOCAL_BIND=0.0.0.0` y est positionné, toute personne du réseau local peut créer des agences ; en démo, les e-mails partent en console (`settings.py:114-115`). `settings.py:105-111` rappelle que ce n'est acceptable que pour des données fictives.
- Décision attendue : ce serveur contient-il uniquement des données fictives ? Sinon passer `DJANGO_DEMO_MODE=false`, `DJANGO_PUBLIC_SIGNUP=false`.
- Test de clôture : `check` au démarrage refusant `DEMO_MODE=true` avec `LOCAL_BIND=0.0.0.0` sans confirmation explicite.

### SEC-16 — Faible — Contrôle de suppression fondé sur le nom de route — VÉRIFIÉ (risque de régression, pas de faille actuelle)
- Preuve : `core/middleware.py:31,61` exige le rôle gérant uniquement si `url_name` contient `supprim` ; le commentaire dit qu'un test l'impose. `RolesMiddleware` ne couvre que les modules `md_`, `annonces`, `core.` (`:28,40`) ; `comptes`, `identites`, `profils`, `abonnements` portent leurs propres contrôles (`gerant_requis`, `peut(..., EQUIPE_GERER)` : `core/views.py` (décorateur `gerant_requis` sur les vues d'équipe), `abonnements/views_offre.py:65,89`). Une future route de suppression mal nommée contournerait la règle.
- Correction : décorateur explicite sur chaque vue destructive en plus du nom de route.
- Test de clôture : test parcourant `urlpatterns` et échouant si une vue acceptant POST et appelant `.delete()` n'est ni nommée `supprim*` ni protégée.

## 3. Contrôles réussis (avec preuve)

| Domaine | Constat | Preuve |
|---|---|---|
| DEBUG / hôtes | DEBUG faux par défaut, valeur strictement `true`/`false` ; `SECRET_KEY` obligatoire hors DEBUG ; `ALLOWED_HOSTS` par défaut localhost seulement | `src/settings.py:10-17,24-32` |
| Cookies | `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT` vrais hors DEBUG ; `check --deploy` ne signale que W004 | `settings.py:270-275` ; sortie de `check --deploy` |
| CSRF | Origines de confiance sans joker ni http hors DEBUG ; `CsrfViewMiddleware` actif ; seulement 2 exemptions, justifiées : webhook signé HMAC-SHA256 en temps constant (`abonnements/paiement.py:57-68`, secret vide = refus) et retour Apple `form_post` qui ne fait que déposer un code lié à un `state` inconnu de l'attaquant | `settings.py:35-52,141` ; `abonnements/views.py:20` ; `identites/views.py:57,77-92` |
| Session et déconnexion | `login()` renouvelle la clé (fixation) ; déconnexion en POST seulement ; désactivation d'un membre ferme toutes ses sessions ; agence active remise à zéro à la connexion | `accounts/views.py:119-120,227-233` ; `core/members.py:60-76` ; `identites/session.py:15-21` |
| Compte inactif | Refusé à l'authentification et à la relecture de session | `accounts/authentication.py:20,32` |
| Mots de passe | Quatre validateurs Django actifs ; hachage PBKDF2 1 500 000 itérations ; comptes fédérés sans mot de passe utilisable | `settings.py:214-227` ; mesure locale ; `identites/comptes.py:47` |
| Limitation de la connexion | 5 échecs/15 min par (adresse, identifiant haché), identifiant inconnu traité comme connu, blocage en 429 ; même compteur sur `/admin/login/` | `login_throttle.py:23-37` ; `admin_throttle.py:26-38` |
| Isolation inter-agences | Toutes les vues `md_*`, `annonces`, `core`, `comptes`, `profils` parcourues : chaque `get_object_or_404`/`.get(id=…)` est précédé d'un filtre `fiches_de_l_agence`/`_…_de_l_agence`/`organisation=…` (121 occurrences recensées par grep, hors tests/migrations/démo ; les occurrences non filtrées sont des services internes ou déjà précédées d'un contrôle de périmètre, sauf SEC-12) ; les listes de choix des formulaires sont restreintes à l'agence (`md_travaux/forms.py:43-53`, `md_locative/forms.py:111-116`, `md_GED/forms.py:51-53`) ; actions sur les membres limitées à l'agence (`comptes/views.py:97,169,181`, `core/views.py:126`) ; réserves d'état des lieux et champs OCR filtrés par bail de l'agence (`md_etat_lieu/service.py:206-209`, `md_locative/views_ocr.py:64`) ; une fiche d'une autre agence répond 404 | greps `get_object_or_404`, `.objects.get(`, `.filter(pk=` ; `core/scope.py:59-87` |
| RBAC | Refus par défaut (`peut`), rôle d'agence lié à son agence, écriture/suppression contrôlées avant la vue pour `md_*`, gestion d'équipe réservée au gérant, garde-fous dernier gérant / auto-désactivation | `core/autorisation.py:12-24` ; `core/middleware.py:54-67` ; `core/members.py` |
| XSS | Aucun `autoescape off` ; `|safe` unique sur `field.help_text` (textes statiques des formulaires, `templates/champ_compte_saisie.html:2`) ; `mark_safe` limité à des constantes d'icônes et au rendu de sous-gabarits échappés (`core/icones.py`, `core/templatetags/composants.py:62,144`) ; textes juridiques sans HTML libre (`core/texte_juridique.py:4`) | grep `safe|mark_safe|autoescape|format_html` |
| Injection SQL | Aucun `.raw()`, `.extra()`, `RawSQL` ; `cursor.execute` seulement avec requête constante (`core/health.py:24`) ou noms de table issus du modèle dans deux commandes de contrôle (`controler_*`, notées `noqa: S608`) ; `scripts/demo_roles.py` utilise `psycopg.sql` | grep SQL |
| SSRF | Seuls appels sortants : jetons/JWKS des fournisseurs OIDC, URL fixes de code, schéma https imposé, délai 8 s, réponse plafonnée à 256 Ko ; aucune URL fournie par l'utilisateur | `identites/http.py:10-47` ; fournisseurs `identites/fournisseurs/*` |
| Fédération d'identité | `state`, `nonce`, PKCE S256 générés côté serveur, usage unique atomique, expiration 10 min, liés à la session ; id_token : signature JWKS avec algorithmes figés, `iss`, `aud`/`azp`, `exp`, `iat`, `nonce` ; e-mail jamais présumé vérifié (Microsoft : toujours faux) ; pas de fusion automatique avec un compte portant la même adresse ; liaison/déliaison soumises à ré-authentification récente et refus de retirer la dernière méthode ; rejeu journalisé | `identites/flux.py:39-80` ; `jeton.py:47-70` ; `fournisseurs/microsoft.py:6-45` ; `parcours.py:30-43` ; `liaison.py:42-98` |
| Redirection ouverte | `next` validé (même hôte, pas de `//` ni `\`), usage unique | `accounts/retour_connexion.py:8-26` |
| Téléchargements privés | Documents hors `MEDIA_ROOT`, aucun `.url`, nom aléatoire, accès filtré par agence, journal d'audit à chaque téléchargement, `attachment` ; portail externe : jeton de 256 bits haché, révocable, expirant, relu à chaque document, `no-store`, `no-referrer`, `noindex`, limité à 60/5 min ; pas de X-Accel ni de chemin tiré de la requête (pas de traversée de répertoire) | `md_GED/storage.py` ; `md_GED/views.py` ; `md_locative/portail.py:141-212` ; `views_portail.py:24-46` |
| Secrets | Aucun secret en dur trouvé (grep de motifs : `AKIA`, clés privées, `ghp_`, affectations littérales) ; `.env` ignoré par Git et non suivi (`git ls-files` vide) ; `.env.example` sans valeur ; `/metrics` fermé sans jeton, comparaison en temps constant ; secrets S3/Redis jamais repris dans les messages d'erreur ; démo : mots de passe aléatoires ou fournis, jamais en dur | `.gitignore:18` ; `.env.example` ; `core/health.py:92-103` ; `core/demo/graine.py:26-52` |
| Piste d'audit | Journal en ajout seul (admin sans ajout/modification/suppression, requêtes `delete` bloquées), clés de détail interdites (`password`, `token`, `secret`, `key`…), adresse IP validée, panne d'écriture non bloquante | `audit/admin.py:13-19` ; `audit/models.py:39-50` ; `audit/services.py:17-29` |
| Inscription | Réponse unique (message, redirection) que l'adresse existe ou non (voir toutefois SEC-02 pour le temps) ; envoi d'un e-mail d'information sans lien | `accounts/views.py:188-202` |
| Conteneur | Utilisateur non root (uid 10001), pas de migration au démarrage, volume dédié aux données, healthcheck sans détail | `Dockerfile:9-12,28,37` |
| Exposition réseau | Seul le proxy publie un port (127.0.0.1 par défaut) ; base et Redis sur réseau interne, Redis avec mot de passe | `deploy/local/docker-compose.yml:4,23-37,104-105` |

## 4. Points de vigilance (HYPOTHÈSES, sans preuve d'exploitation)

- HYPOTHÈSE H1 : la comparaison de la ligne `Caddy → X-Forwarded-For` suppose le comportement par défaut de Caddy v2 (écrase l'en-tête d'un client non fiable) ; non testé, aucune requête n'a été émise.
- HYPOTHÈSE H2 : `FluxAuthentification` conserve `nonce` et `code_verifier` en clair jusqu'à usage (`flux.py:42-44`) ; leur effacement à l'usage est vérifié, la purge des flux expirés non cherchée.
- HYPOTHÈSE H3 : les images `ImageField` de `md_travaux` (`models.py:118,160,509`, `upload_to` dans `MEDIA_ROOT`) ne sont référencées par aucun gabarit (`upload.url` absent) ; si un front les sert un jour, elles seraient publiques sans authentification.

## 5. Plan de clôture proposé

1. SEC-01 (immédiat, 5 lignes, avant toute reconstruction ou publication d'image).
2. SEC-02 et SEC-03 ensemble (même cause : le travail varie selon l'existence du compte), avec test de médiane de durée.
3. SEC-04, 05, 06 (en-têtes et journaux : configuration Caddy/gunicorn + un middleware).
4. SEC-07, 08, puis les faibles.
5. SEC-14 : relever le dernier résultat `pip-audit` du CI.

Aucun code n'a été modifié ; chaque correction est proposée, non appliquée.
