# 22 — Sécurité de l'infrastructure et protection des données (SEC-18) et DevSecOps (SEC-20 volet CI)

Périmètre : fichiers du dépôt (`deploy/local`, `deploy/demo`, `Dockerfile`, `.dockerignore`, CI). Aucun déploiement, serveur 148 non touché, `deploy/local/.env` non ouvert. **Docker est arrêté et `caddy` absent** : seule la cohérence statique est prouvée ; le comportement à l'exécution est à valider en recette.

Méthode : défaut → test RED lancé → correction → GREEN. Tests : `tests/test_infra_securite.py` (38 + 1), `tests/test_ci_securite.py` (17). RED mesuré : 43 échecs sur 38 tests avant correction ; GREEN : 0. Les tests de `tests/test_ci_securite.py` ont été écrits après les scripts : preuve par mutation (clé AWS non détectée, `CI_STRICT` à `false` → 2 échecs), pas par RED préalable.

## Fiches

### INF-01 — ALLOWED_HOSTS : joker accepté en production — Haute — FIXED AND VERIFIED
- Composant / fichier : Django, `src/settings.py`.
- Preuve initiale : `DJANGO_ALLOWED_HOSTS="*"` démarrait en production ; `"a, b"` produisait l'hôte `" b"` (jamais reconnu) ; `" * "` n'était pas nettoyé.
- Impact : avec `*`, Host Header Injection (liens de réinitialisation, redirections construits sur un `Host` forgé).
- Cause racine : liste construite par simple `split(',')`, sans validation.
- Correction : `src/reglages_reseau.hotes_autorises` (espaces retirés, `*` refusé hors `DEBUG`, arrêt au démarrage).
- Fichiers : `src/settings.py` (changement minimal signalé, fichier partagé), `src/reglages_reseau.py` (nouveau).
- Test : `HoteAutoriseTests` (RED : 3 sous-cas joker + liste à espaces ; GREEN). Hôte forgé et `X-Forwarded-Host` forgé : 400 par la pile réelle.
- Risque résiduel : aucun côté application. Le proxy accepte tout `Host` qui lui parvient ; l'application reste la barrière.

### INF-02 — HSTS : valeurs négatives et préchargement sans conditions — Moyenne — FIXED AND VERIFIED
- Preuve initiale : `DJANGO_HSTS_SECONDS=-1` accepté ; `DJANGO_HSTS_PRELOAD=true` avec 3600 s ou sans sous-domaines accepté.
- Impact : engagement irréversible (liste de préchargement) pris par erreur ; en-tête invalide.
- Correction : `hsts_depuis_env` (négatif refusé ; préchargement exige ≥ 31536000 s et sous-domaines). `scripts/ci.sh` et deux tests existants passent de 3600 à 31536000 pour rester valides avec préchargement (aucun seuil abaissé : la règle est plus stricte).
- Test : `HstsProgressifTests` (RED : 4 sous-cas ; GREEN), dont l'envoi réel de `Strict-Transport-Security: max-age=300`.
- Risque résiduel : durée à décider (voir `09_HTTPS_TLS.md`).

### INF-03 — Cookies et en-têtes de production non écrits explicitement — Faible — FIXED AND VERIFIED
- Preuve initiale : `SESSION_COOKIE_HTTPONLY` absent de `src.settings` (valeur par défaut de Django seulement) ; `X_FRAME_OPTIONS`, `SECURE_CONTENT_TYPE_NOSNIFF`, `SameSite` non fixés.
- Correction : valeurs écrites dans le bloc `if not DEBUG` (`HttpOnly`, `SameSite=Lax`, nosniff, `DENY`, `USE_X_FORWARDED_HOST=False`).
- Test : `DurcissementNavigateurTests`. Risque : les réglages de session de l'autre périmètre (auth/sessions) peuvent les surcharger ; le test les relit à l'exécution.

### INF-04 — Proxy : aucun refus des chemins sensibles — Moyenne — FIXED — TEST PENDING
- Preuve : aucun `@sensibles` dans les Caddyfile ; seule l'application filtrait.
- Correction : `@sensibles path_regexp` + `handle { respond 404 }` avant `reverse_proxy` (`.env*`, `.git*`, `.github`, sauvegardes, `*.dump|*.enc|*.sql|*.bak|*.sqlite3|*.pem|*.key|*.log|*.gz`, `reports/`, `deploy/`, `docs/`, `src/`, `Dockerfile`, `requirements*.txt`, `manage.py`…).
- Test : `CaddyfileTests` (28 chemins sensibles refusés, 8 chemins normaux servis — avec `re` Python, pas le moteur RE2 de Caddy).
- Les extensions (`.gz .log .key .enc .sql .dump .bak .pem .sqlite3`) sont refusées partout SAUF sous `/media/` et `/static/` (noms libres des fichiers téléversés ; test dédié). Un fichier sensible déposé sous `/media/` n'est donc pas bloqué par le proxy : limite documentée.
- Résiduel : syntaxe Caddy non exécutée. Recette : `curl -s -o /dev/null -w "%{http_code}" https://…/.env` → 404.

### INF-05 — Proxy : pas de plafond de corps de requête — Moyenne — FIXED — TEST PENDING
- Correction : `request_body { max_size 15MB }` (dépôt GED 10 MiB + enveloppe). Test : borne > 10 MiB et ≤ 4 × 10 MiB. Décision : confirmer 15 MB (les images de travaux/états des lieux n'ont pas de plafond propre examiné ici). Résiduel : 413 non observé.

### INF-06 — Proxy : en-têtes manquants, API d'administration ouverte — Faible — FIXED — TEST PENDING
- Correction : `X-Frame-Options DENY`, `Permissions-Policy` (identique à `src/middleware_en_tetes.py`, test d'égalité), `admin off` (API Caddy fermée). Aucune confiance aux `X-Forwarded-*` du client (`trusted_proxies` interdit par test). Aucun journal d'accès Caddy brut (les jetons de chemin y réapparaîtraient : SEC-06). Résiduel : plus de rechargement à chaud (redémarrer le conteneur).

### INF-07 — Conteneurs : capacités et privilèges — Moyenne — FIXED — TEST PENDING
- Preuve : aucun `cap_drop`, `no-new-privileges`, `read_only` dans le compose.
- Correction : tous les services `cap_drop: [ALL]` + `no-new-privileges` ; `read_only: true` + `tmpfs` pour app, init, proxy, db, cache ; ajouts minimaux et documentés : `NET_BIND_SERVICE` (proxy), `CHOWN, DAC_OVERRIDE, FOWNER, SETGID, SETUID` (db, bascule vers `postgres`). Image applicative déjà non root (`abad`, uid 10001) avec code appartenant à root (propriétaire ≠ exécution) : verrouillé par test.
- Validation : `docker compose config` accepte le fichier ; **aucun conteneur lancé**. Risque : racine en lecture seule ou capacités insuffisantes pouvant empêcher un démarrage (PostgreSQL, Caddy) : à constater en recette ; retour possible service par service.

### INF-08 — Réseau : base et cache joignables et avec accès sortant — Moyenne — FIXED — TEST PENDING
- Correction : réseau `donnees` (`internal: true`) pour db et cache ; l'application est sur `interne` + `donnees` ; le proxy n'atteint plus ni la base ni le cache ; `init` n'a que la base. Seul le proxy publie un port (déjà vrai, verrouillé), aucun `expose`, volume de données `app-data` jamais monté dans le proxy.
- Résiduel : l'application garde un accès sortant (OIDC, SMTP) ; PostgreSQL sans TLS.

### INF-09 — Journaux des conteneurs sans rotation — Faible — FIXED — TEST PENDING
- Correction : ancre `x-journalisation` (json-file, 10 Mo × 5) sur chaque service. Les journaux de l'application masquent déjà les jetons (SEC-06) et ne portent ni corps ni mot de passe. Accès aux journaux : réservé à l'opérateur Docker de l'hôte (non vérifié).

### INF-10 — Contexte de construction — Faible — FIXED AND VERIFIED (statique)
- Ajouts à `.dockerignore` : `reports`, `htmlcov`, `.coverage*`, `*.dump`, `*.dump.enc`, `*.sql.gz`, `*.bak`, `*.pem`, `*.key`, `*.log`, `deploy`, `backups`, `sauvegardes`, `XXL-Lockimmo_Security`. Test : `ContexteDeConstructionTests` (et `scripts/`, `src/` restent copiés).

### INF-11 — Redis exécuté en administrateur du conteneur, risque de boucle de redémarrage — Moyenne — FIXED — TEST PENDING
- Cause : `command: ["sh","-c","exec redis-server …"]` contournait l'entrée de l'image (qui n'abaisse les privilèges que si `$1 = redis-server`) : Redis en root, sans `DAC_OVERRIDE` (retiré par `cap_drop`), donc sans écriture possible dans `/data` possédé par `redis`.
- Correction : `command: ["redis-server", "--requirepass", "${REDIS_PASSWORD}", …]` (sans shell ; interpolation par compose) + `cap_add: [CHOWN, SETGID, SETUID]` : l'entrée rend `/data` à `redis` (ce qui répare aussi un volume existant appartenant à root) puis bascule vers `redis`.
- Test : `test_redis_is_started_directly_…` et `test_no_service_is_privileged_…` (aucun `sh -c` pour app, cache, proxy, db ; capacités de Redis exactement ces trois-là). RED : 2 échecs ; GREEN.
- **Démarrage NON PROUVÉ** (Docker arrêté). Résiduel : le mot de passe reste visible dans la ligne de commande du processus (dans le conteneur) ; interpolé dans la configuration compose.

### INF-12 — CI : aucun contrôle de sécurité dédié — Moyenne — FIXED — TEST PENDING
- Ajouts : job `securite` (bloquant, `CI_STRICT=true`) qui lance `scripts/ci_securite.sh` : détection de secrets (`scripts/analyse_secrets.py`, sans réseau : noms préfixés, valeurs nues ou courtes, filtre « factice » sur la valeur seulement par mots entiers, fichiers non UTF-8 et lourds analysés, fichiers non analysés listés, fichier illisible = code 2, `tests/` analysé avec une liste blanche par empreinte SHA-256 `scripts/secrets_factices.txt` ; 0 trouvaille sur le dépôt). Chevauchement signalé : l'agent secrets/Git écrit `scripts/balayage_secrets.py` (autre branche), non dupliqué ni lu ; à fusionner par le chef, configuration de production (`scripts/verifier_production.py`), bandit (sévérité haute), semgrep (`p/django`, `p/python`, erreurs), pip-audit (deux fichiers), puis permissions/isolation/CSRF/en-têtes/production. Le job `dependencies` existant est conservé (pip-audit bloquant en double volontaire). Étape 5 de `ci.sh` (`check --deploy --fail-level WARNING`) inchangée. `makemigrations --check` (limite DB-04 sur `auth`) déjà couvert par `ci.sh` et `tests/test_ci_contract.py`.
- Exécuté localement : étapes 1, 2, 6 (OK). **NON EXÉCUTÉ localement : bandit, semgrep, pip-audit** (absents, pas de réseau). Les seuils (bandit haute/confiance moyenne) peuvent révéler des trouvailles au premier passage en CI : à traiter, pas à baisser.
- La CI distante n'a jamais démarré (`startup_failure`, blocage d'accès administrateur du dépôt) : non contourné. Ce job n'est donc PAS prouvé en CI.
- Limite : le scanner de secrets ne lit pas l'historique Git (gitleaks recommandé) ; `semgrep`/`bandit` non épinglés (versions inconnues sans réseau) : épingler après le premier passage.

### INF-13 — Image de base non épinglée par empreinte — Faible — NOT VERIFIED
`python:3.12-slim-bookworm` et `postgres:16-bookworm`, `redis:7-alpine`, `caddy:2-alpine` sont des tags. Épingler demande le réseau et une décision de mise à jour. Non fait.

## Comptes techniques et secrets
Propriétaire de la base (`abad_owner`, migrations) ≠ exécution (`abad_app`) : l'application ne reçoit jamais les identifiants du propriétaire (test). Limite : `init` reçoit tout `.env` (y compris la clé Django et le mot de passe Redis), alors qu'il n'en utilise qu'une partie : à resserrer (non fait).

## Conservation des données — politique PROPOSÉE (pas une conformité RGPD)
À valider par le propriétaire et un juriste : journaux de conteneurs 5 × 10 Mo par service (rotation), journaux applicatifs hors machine non prévus ; sauvegardes chiffrées 14 conservées (`SAUVEGARDE_RETENTION`, `docs/ops/SAUVEGARDE.md`) ; données de comptes et documents : durée selon la finalité et les obligations légales (bail, comptabilité) non fixée dans le dépôt ; suppression et export à la demande : existants pour certains modules, non audités ici. Aucune durée n'est appliquée par le code livré.
