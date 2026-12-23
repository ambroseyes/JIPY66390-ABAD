# 09 — HTTPS et TLS (SEC-05)

Périmètre : dépôt seulement. Rien ici n'est appliqué au serveur 192.168.88.148 (injoignable, non touché) : ce sont des changements de code à valider en recette.

## État vérifié par test (configuration de production simulée, `DEBUG=false`)

| Contrôle | Résultat | Test |
|---|---|---|
| Redirection HTTP→HTTPS (`SECURE_SSL_REDIRECT`), exemption de `/healthz/` seulement | PROUVÉ | `ProxyDeConfianceTests` |
| `X-Forwarded-Proto` forgé sans proxy de confiance : redirection maintenue (301) | PROUVÉ | idem |
| `SECURE_PROXY_SSL_HEADER` seulement si `DJANGO_BEHIND_TLS_PROXY=true` | PROUVÉ | idem + `test_production_settings` |
| Cookies de session et CSRF `Secure`, session `HttpOnly`, `SameSite=Lax` | PROUVÉ | `DurcissementNavigateurTests` |
| `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, COOP `same-origin` | PROUVÉ (réglages) | idem |
| `ALLOWED_HOSTS` strict, `Host` forgé et `X-Forwarded-Host` forgé : 400 | PROUVÉ | `HoteAutoriseTests` |
| `CSRF_TRUSTED_ORIGINS` : https seul, sans joker (existant) | PROUVÉ | `test_production_settings` |
| CSP (rapport seul) et Permissions-Policy dans l'application (existant) ; Permissions-Policy aussi au proxy | PROUVÉ / TEST PENDING (proxy) | `test_en_tetes_securite`, `CaddyfileTests` |
| Contenu mixte : aucune ressource `http://` dans `templates/` et `static/` | PROUVÉ | `ContenuMixteTests` |
| `check --deploy` : seul `security.W004` (HSTS) subsiste | PROUVÉ | `VerificationDeDeploiementTests`, `scripts/verifier_production.py` |

Défauts corrigés : INF-01 (joker `*` et espaces dans `DJANGO_ALLOWED_HOSTS`), INF-02 (HSTS négatif ou préchargement sans les conditions), INF-03 (réglages de cookies et d'en-têtes écrits explicitement). Voir `22_INFRASTRUCTURE_SECURITY.md`.

## HSTS : activation progressive (NON ACTIVÉE — décision humaine en attente)

`DJANGO_HSTS_SECONDS` vaut 0 par défaut ; `deploy/local/docker-compose.yml` le lit désormais dans l'environnement (`${DJANGO_HSTS_SECONDS:-0}`), ce qui permet de monter sans modifier le code. Une fois un palier posé dans `deploy/local/.env`, redémarrer `app`.

| Palier | `DJANGO_HSTS_SECONDS` | Condition pour passer au suivant |
|---|---|---|
| 0 (actuel) | `0` | Certificat reconnu par les appareils (P0-11) installé et vérifié |
| 1 | `300` | Aucune erreur de certificat pendant une semaine |
| 2 | `86400` | Idem, tous les appareils utilisés testés |
| 3 | `15768000` (6 mois) | Décision du propriétaire |
| 4 (option) | `31536000` + `DJANGO_HSTS_INCLUDE_SUBDOMAINS=true` | Seulement si tous les sous-domaines sont en HTTPS |
| 5 (option, quasi irréversible) | + `DJANGO_HSTS_PRELOAD=true` | Seulement après validation écrite ; le démarrage refuse le préchargement sans 1 an et sous-domaines |

`includeSubDomains` et `preload` ne sont volontairement pas relayés par le compose : les ajouter est un changement de code explicite, après décision. Tant que la durée est 0, `check --deploy` signale `security.W004` : avertissement décidé, toléré par `scripts/verifier_production.py` (`HSTS_DECIDE=true` pour ne plus rien tolérer).

## Certificat et TLS

- Certificat de l'autorité interne de Caddy (`tls internal`) : les navigateurs affichent un avertissement tant qu'elle n'est pas installée (P0-11, action humaine). Un certificat auto-signé non approuvé rend HSTS dangereux : ne pas dépasser le palier 0 avant.
- Versions et suites TLS : valeurs par défaut de Caddy (TLS 1.2 et 1.3). NON VÉRIFIÉ ici (aucun scan de serveur, hors périmètre).
- PostgreSQL : `sslmode=disable` sur un réseau Docker désormais interne sans accès sortant (INF-08). Chiffrement du lien base : NON FAIT (décision).
- Aucun en-tête `Strict-Transport-Security` n'est écrit dans les Caddyfile : une seule source (l'application).

## Ce qui n'est pas prouvé

La syntaxe des Caddyfile modifiés n'a pas été validée (`caddy` absent, Docker arrêté) : les tests lisent le fichier (regex, structure). À faire en recette : `docker compose up`, `curl -sI`, requêtes vers `/.env`, `/.git/config` (attendu 404), corps de 20 Mo (attendu 413).
