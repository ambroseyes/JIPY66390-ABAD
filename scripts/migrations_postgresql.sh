#!/bin/sh
# P0-17 : migrations depuis une base VIDE sous PostgreSQL, sur une instance JETABLE créée puis détruite ici.
#   - instance locale (127.0.0.1, port MIGRATIONS_PG_PORT, défaut 55433), authentification `trust` : aucun mot de passe réel ;
#   - deux rôles comme en recette : propriétaire (migrations) et exécution restreint (scripts/local_init.sh, étapes 1 et 2 seulement) ;
#   - migrate complet, check, showmigrations, droits sur la piste d'audit, aller-retour des migrations récentes, makemigrations --check.
# Ne touche à aucun serveur ni à aucune base existante. L'instance et son dossier sont supprimés à la sortie, même en cas d'échec.
# Variables facultatives : PG_BIN (dossier des binaires PostgreSQL 16), PYTHON, MIGRATIONS_PG_PORT, MIGRATIONS_PG_DIR (dossier NEUF).
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PYTHON=${PYTHON:-python}
PORT=${MIGRATIONS_PG_PORT:-55433}
MIN_FREE_MB=300
export PYTHONDONTWRITEBYTECODE=1

WORK=${MIGRATIONS_PG_DIR:-$(mktemp -d "${TMPDIR:-/tmp}/pg_migrations.XXXXXX")}
# Le dossier est SUPPRIMÉ à la sortie : il doit être neuf (absent ou vide), jamais un dossier existant qui contient autre chose.
if [ -e "$WORK" ] && { [ ! -d "$WORK" ] || [ -n "$(ls -A "$WORK" 2>/dev/null)" ]; }; then
    echo "$WORK existe et n'est pas un dossier vide : dossier neuf exigé, rien n'a été touché" >&2
    exit 2
fi
mkdir -p "$WORK"

if [ -z "${PG_BIN:-}" ]; then
    if command -v pg_ctl >/dev/null 2>&1; then PG_BIN=$(dirname "$(command -v pg_ctl)")
    else PG_BIN=/opt/homebrew/opt/postgresql@16/bin; fi
fi
[ -x "$PG_BIN/initdb" ] || { echo "PostgreSQL introuvable (PG_BIN=$PG_BIN)" >&2; exit 2; }

free_mb=$(df -Pm "$WORK" | awk 'NR==2 {print $4}')
if [ "$free_mb" -lt "$MIN_FREE_MB" ]; then
    echo "Espace libre insuffisant : ${free_mb} Mo < ${MIN_FREE_MB} Mo. Arrêt." >&2
    rmdir "$WORK" 2>/dev/null || true
    exit 3
fi

cleanup() {
    status=$?
    "$PG_BIN/pg_ctl" -D "$WORK/data" -m immediate stop >/dev/null 2>&1 || true
    rm -rf "$WORK"
    echo "== instance arrêtée et dossier supprimé (code $status)"
    exit "$status"
}
trap cleanup EXIT INT TERM

echo "== instance PostgreSQL jetable (127.0.0.1:$PORT, trust local)"
"$PG_BIN/initdb" -D "$WORK/data" -U bootstrap_admin -A trust -E UTF8 --no-sync >/dev/null
"$PG_BIN/pg_ctl" -D "$WORK/data" -w -l "$WORK/pg.log" \
    -o "-p $PORT -c listen_addresses=127.0.0.1 -c unix_socket_directories=$WORK -c fsync=off" start >/dev/null
psql_admin() { "$PG_BIN/psql" -h 127.0.0.1 -p "$PORT" -U bootstrap_admin -v ON_ERROR_STOP=1 -qX "$@"; }
psql_admin -d postgres -c "CREATE ROLE abad_owner LOGIN CREATEROLE" -c "CREATE DATABASE abad OWNER abad_owner"

HOST="127.0.0.1:$PORT"
export MIGRATIONS_PG_ADMIN_URL="postgresql://bootstrap_admin@$HOST/abad"
export DJANGO_DATABASE_URL_OWNER="postgresql://abad_owner@$HOST/abad"
export MIGRATIONS_PG_RUNTIME_URL="postgresql://abad_run@$HOST/abad"
export DJANGO_DATABASE_URL="$MIGRATIONS_PG_RUNTIME_URL"
export DJANGO_DEBUG=true
export POSTGRES_RUNTIME_USER=abad_run POSTGRES_DB=abad
# Le mot de passe du rôle d'exécution est tiré au hasard, ne sort jamais du processus et disparaît avec l'instance.
POSTGRES_RUNTIME_PASSWORD=$("$PYTHON" -c 'import secrets; print(secrets.token_hex(16))')
export POSTGRES_RUNTIME_PASSWORD

cd "$ROOT"
echo "== 1/6 scripts/local_init.sh (migrations puis rôle d'exécution), base vide ; pas de données de démonstration"
DJANGO_DEMO_MODE=false sh scripts/local_init.sh

echo "== 2/6 check et migrations en attente (rôle propriétaire)"
export DJANGO_DATABASE_URL="$DJANGO_DATABASE_URL_OWNER"
"$PYTHON" manage.py check
pending=$("$PYTHON" manage.py showmigrations --plan | grep -c '^\[ \]' || true)
echo "migrations en attente : $pending"
[ "$pending" -eq 0 ]
"$PYTHON" manage.py migrate --check

echo "== 3/6 droits du rôle d'exécution sur la piste d'audit"
"$PYTHON" scripts/migrations_postgresql_checks.py rights

echo "== 4/6 aller-retour des migrations récentes avec lignes synthétiques"
"$PYTHON" scripts/migrations_postgresql_checks.py roundtrip

echo "== 5/6 makemigrations --check --dry-run, nos applications (liste OUR_APPS du test de contrat)"
"$PYTHON" -m unittest tests.test_ci_contract.MigrationConsistencyTests

echo "== 6/6 makemigrations --check --dry-run SANS argument (DB-04, informatif : code et sortie)"
set +e
"$PYTHON" manage.py makemigrations --check --dry-run
echo "code de sortie : $?"
set -e
echo "== terminé"
