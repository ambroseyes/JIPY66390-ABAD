# PostgreSQL — configuration, droits et transfert depuis SQLite (R4.3)

Décision D4 : **agnostique**. Rien ici ne suppose un hébergeur ; ce document décrit ce qui a été **vérifié sur un PostgreSQL 16 local jetable** et ce qui ne l'a pas été.

## 1. Choisir la base par l'environnement

| Variable | Rôle |
|---|---|
| `DJANGO_DATABASE_URL` | `postgresql://utilisateur:motdepasse@hôte:port/base` (caractères réservés du mot de passe en pourcentage : `@` → `%40`, `/` → `%2F`). Absente : fichier SQLite local. |
| `DJANGO_SQLITE_PATH` | Déplace le fichier SQLite (utilisé par la CI). Ignorée si `DJANGO_DATABASE_URL` est définie. |

- Paramètre accepté : `?sslmode=` (`disable`, `allow`, `prefer`, `require`, `verify-ca`, `verify-full`). **En production, une base distante exige TLS (`require`) sauf choix explicite** ; une base locale (`localhost`, `127.0.0.1`) n'impose rien. Pour authentifier le serveur, utiliser `verify-full` (nécessite le certificat de l'autorité).
- Toute valeur invalide arrête le démarrage avec un message clair ; **le message ne reproduit jamais l'URL** (elle contient le mot de passe).
- Connexions réutilisées 60 s et testées avant usage.
- L'URL est un secret : l'injecter par l'environnement du conteneur ou de l'hébergeur, jamais dans un fichier du dépôt.

## 2. Deux rôles : migrer, et servir l'application

`scripts/postgresql_roles.sql` donne au rôle d'**exécution** les droits courants, mais **seulement SELECT et INSERT** sur la piste d'audit (`audit_auditevent`). Le **propriétaire** migre.

```sh
# 1. en propriétaire : appliquer le schéma
DJANGO_DATABASE_URL="$URL_PROPRIETAIRE" python manage.py migrate
# 2. en propriétaire : donner ses droits au rôle d'exécution (à refaire après chaque migrate)
psql "$URL_PROPRIETAIRE" -v ON_ERROR_STOP=1 -v app_role=abad_run -v db=abad -f scripts/postgresql_roles.sql
# 3. l'application tourne avec DJANGO_DATABASE_URL = URL du rôle d'exécution
```

Pourquoi : les déclencheurs d'ajout seul (migrations d'audit 0002 pour SQLite, 0004 pour PostgreSQL) peuvent être supprimés par le propriétaire de la table. Avec le rôle d'exécution restreint, l'application ne peut ni modifier ni effacer un événement, même sans déclencheur. **C'est la première ligne de défense ; les déclencheurs sont la seconde.**

## 3. Transfert SQLite → PostgreSQL

Pour des données de développement ou de pilote (décision D3 : aucune donnée de production à conserver aujourd'hui).

```sh
# Export depuis SQLite (le contenu technique recréé par migrate est exclu)
python manage.py dumpdata --natural-foreign --natural-primary \
  --exclude contenttypes --exclude auth.permission --exclude admin.logentry --exclude sessions \
  -o export.json
# Cible : base neuve, schéma appliqué, puis chargement
DJANGO_DATABASE_URL="$URL_PROPRIETAIRE" python manage.py migrate
DJANGO_DATABASE_URL="$URL_PROPRIETAIRE" python manage.py loaddata export.json
```

`export.json` contient des données personnelles (comptes, adresses e-mail, empreintes de mots de passe) : le traiter comme un secret et le supprimer après chargement. **Les fichiers téléversés ne sont pas dans l'export** : copier `media/` et le dossier privé de la GED (`DJANGO_PRIVATE_MEDIA_ROOT`) à part.

## 4. Ce qui a été vérifié (PostgreSQL 16.14, cluster local jetable)

- La suite complète (239 tests) passe sur PostgreSQL, **et** sur SQLite ; le script `scripts/ci.sh` aussi, avec `DJANGO_DATABASE_URL`.
- Premier essai : 3 échecs, tous le même : **la table d'audit n'était pas protégée sur PostgreSQL** (déclencheurs SQLite seulement). Corrigé par la migration `audit/0004` (UPDATE, DELETE et TRUNCATE refusés) ; installation, retour arrière et rejeu vérifiés.
- Transfert d'un jeu d'exemple (2 comptes, 1 agence partagée, 1 fiche, 3 événements) : mêmes effectifs, liens conservés, **séquences correctes** (insertion possible après chargement).
- Rôle d'exécution restreint : l'application crée un compte et écrit un événement ; `UPDATE` et `TRUNCATE` sur l'audit sont refusés par les droits. `DELETE` découle du même retrait de droits mais n'a pas été essayé séparément.

## 5. Ce qui n'a PAS été vérifié

- Aucun hébergeur ni PostgreSQL géré réel : TLS, `verify-full`, pooleur de connexions intermédiaire, extensions et quotas dépendent du fournisseur.
- Aucun volume de données : le transfert par `dumpdata` charge tout en mémoire ; pour une base volumineuse, préférer un transfert par outil dédié.
- Le job PostgreSQL de `.github/workflows/ci.yml` n'a jamais tourné (dépôt non poussé) ; son équivalent local a été exécuté.
- `pip-audit` (le 2026-11-24, sur `requirements.txt`, option `--no-deps` car l'export est complet) : **aucune vulnérabilité connue**, `psycopg`, `psycopg-binary` et `gunicorn` compris. Cet audit date du jour ; il est à relancer régulièrement (la CI le prévoit, sans l'avoir jamais exécuté).
- `sslmode=verify-full` : le paramètre `sslrootcert` n'est pas accepté dans l'URL (seul `sslmode` l'est). libpq lit normalement la variable d'environnement `PGSSLROOTCERT` ; **non essayé ici** (aucun serveur avec certificat).
- En développement, le moteur par défaut reste SQLite. En production (`DJANGO_DEBUG=false`), l'application refuse de démarrer sans `DJANGO_DATABASE_URL` ni `DJANGO_SQLITE_PATH` (choix explicite) et refuse un mot de passe d'exemple dans l'URL (SEC-03, `src/controles_demarrage.py`).
