# Conteneur d'exécution (R4.2)

Décision D4 : **agnostique**. L'image tourne sur n'importe quel hébergeur de conteneurs ; aucun n'est choisi ici.

## Construire et lancer

```sh
docker build -t abad:local .

# 1. Migrer (une seule fois par déploiement, avec le rôle PROPRIÉTAIRE de la base) — jamais au démarrage de l'application
docker run --rm -e DJANGO_SECRET_KEY=… -e DJANGO_ALLOWED_HOSTS=exemple.fr \
  -e DJANGO_DATABASE_URL="postgresql://propriétaire:…@hôte/base" abad:local python manage.py migrate --noinput
# 2. Droits du rôle d'exécution : voir docs/ops/POSTGRESQL.md (scripts/postgresql_roles.sql)
# 3. Lancer l'application avec le rôle d'EXÉCUTION
docker run -d -p 8000:8000 -v abad-data:/data \
  -e DJANGO_SECRET_KEY=… -e DJANGO_ALLOWED_HOSTS=exemple.fr \
  -e DJANGO_DATABASE_URL="postgresql://exécution:…@hôte/base" \
  -e DJANGO_BEHIND_TLS_PROXY=true abad:local
```

## Variables d'environnement

| Variable | Obligatoire | Rôle |
|---|---|---|
| `DJANGO_SECRET_KEY` | oui | Clé secrète (au moins 50 caractères aléatoires). Jamais dans l'image ni le dépôt. |
| `DJANGO_ALLOWED_HOSTS` | oui | Hôtes acceptés, séparés par des virgules. Le contrôle de santé utilise le premier. |
| `DJANGO_DATABASE_URL` | obligatoire en production | Voir `POSTGRESQL.md`. Sans elle (et sans `DJANGO_SQLITE_PATH`, choix explicite), l'application refuse de démarrer hors développement (SEC-03). Un mot de passe d'exemple est refusé. |
| `DJANGO_REDIS_URL` | facultatif | `redis://:motdepasse@hôte:6379/0` (`rediss://` pour TLS). Définie : les sessions et le cache vont dans Redis, et une panne de la base donne le message lisible (503) au lieu de la page 500 (D-QA-2). Absente : sessions en base, comme avant. Redis doit être persistant (`--appendonly yes`), sinon un redémarrage déconnecte tout le monde. `/readyz/` passe à 503 si Redis ne répond pas. |
| `DJANGO_BEHIND_TLS_PROXY` | si un proxy termine le TLS | `true` : fait confiance à `X-Forwarded-Proto`. **Ne l'activer que si le conteneur n'est joignable que par ce proxy.** |
| `DJANGO_HSTS_SECONDS` | production | Durée HSTS ; commencer court (3600), puis augmenter. `0` par défaut. |
| `DJANGO_HSTS_INCLUDE_SUBDOMAINS`, `DJANGO_HSTS_PRELOAD` | non | **Irréversibles en pratique** : ne les activer qu'après décision. |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DJANGO_DEFAULT_FROM_EMAIL` | pour les invitations | Envoi des e-mails (hôte SMTP écrit dans le code : Gmail). |
| `WEB_CONCURRENCY` | non | Nombre de processus gunicorn (2 par défaut). |

Le conteneur fixe lui-même `DJANGO_DEBUG=false` et les dossiers `/data/media`, `/data/private_media` (volume `/data`).

## Ce que fait l'image

Python 3.12 (image de base **épinglée par tag, pas par empreinte**), utilisateur sans droits (uid 10001), dépendances installées depuis `requirements.txt` verrouillé, fichiers statiques collectés à la construction et servis par l'application (WhiteNoise), gunicorn, `HEALTHCHECK` sur `/healthz/` (200 si la base répond, 503 sinon, sans aucun détail dans la réponse). Contexte de construction filtré par `.dockerignore` (ni `.git`, ni `.env`, ni base locale, ni tests, ni documents).

## Vérifié (Docker 29, Linux ARM via colima, PostgreSQL 16 en conteneur)

- Construction réussie ; aucun secret ni variable sensible dans l'historique ni la configuration de l'image ; `.env`, `db.sqlite3`, `tests`, `docs`, `.git` absents de l'image ; exécution en uid 10001.
- Base distante en production : **connexion refusée sans TLS** (`sslmode=require` par défaut) ; avec `?sslmode=disable` explicite, `migrate` réussit depuis une base vide.
- Le conteneur devient `healthy` ; HTTP simple → **301 vers HTTPS** ; avec `X-Forwarded-Proto: https` (proxy déclaré) : page de connexion 200, `/healthz/` 200, fichier statique servi avec le bon type (`text/css`) ; écriture possible dans `/data` sans root.
- PostgreSQL arrêté → `/healthz/` répond **503** et `{"status": "unavailable"}`, sans nom d'hôte ni mot de passe.
- Aucune ressource Docker résiduelle après le contrôle.

## Non vérifié

- Aucun hébergeur réel, aucun proxy TLS réel (le comportement derrière un proxy a été simulé avec l'en-tête), aucun certificat.
- Image de base épinglée par tag, **pas par empreinte** (l'épingler garantit la reproductibilité mais demande de la mettre à jour pour recevoir les correctifs de sécurité : à décider avec le rythme de mise à jour).
- `pip-audit` du 2026-11-24 : aucune vulnérabilité connue sur les dépendances verrouillées, `gunicorn` et `whitenoise` compris.
- Aucun essai de charge ; le nombre de processus (2) est un défaut non dimensionné.
- Les fichiers téléversés (`/data`) et leur sauvegarde ne sont pas couverts ici (voir R4.4). Les logos publics dans `/data/media` ne sont servis par aucune route en production : **la diffusion des fichiers publics reste à décider** (SEC-15).
- Architecture : construit et essayé sur ARM (Apple Silicon) ; une image pour une autre architecture n'a pas été construite.
