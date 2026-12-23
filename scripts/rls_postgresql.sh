#!/bin/sh
# Preuves RLS (SEC-04) sur une instance PostgreSQL 16 JETABLE : créée, utilisée, puis détruite (même en cas d'échec ou d'interruption).
# Usage : sh scripts/rls_postgresql.sh [libellés de tests, défaut : tests.test_rls_contexte tests.test_rls_postgresql tests.test_rls_requetes]
# Variables : PG_BIN, PG_PORT (défaut 55440), PG_DIR (dossier NEUF, supprimé à la sortie), PG_SOCK (dossier COURT pour la socket Unix : limite de ~103
#   caractères, le lanceur de tests rallonge le chemin), PYTHON, PG_LOG (journal conservé, défaut reports/rls_postgresql.log).
# Rôles créés (aucun mot de passe, `trust` local, 127.0.0.1 seulement) :
#   bootstrap_rls   super-utilisateur d'amorçage de CETTE instance (jamais utilisé par l'application ni par les tests)
#   abad_test       propriétaire du schéma (CREATEDB, sans SUPERUSER ni BYPASSRLS) : rôle de migration
#   abad_rls_run    rôle d'EXÉCUTION : non propriétaire, sans SUPERUSER, sans BYPASSRLS, sans CREATEROLE/CREATEDB
# N'écoute jamais hors de la machine, ne touche à aucune autre instance. S'arrête sous 300 Mo libres.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python}"
PG_PORT="${PG_PORT:-55440}"
PG_BIN="${PG_BIN:-/opt/homebrew/opt/postgresql@16/bin}"
[ -x "$PG_BIN/initdb" ] || PG_BIN="$(dirname "$(command -v initdb)")"
PG_SOCK="${PG_SOCK:-/tmp/rls$PG_PORT}"
PG_LOG="${PG_LOG:-reports/rls_postgresql.log}"
LIBELLES="${*:-tests.test_rls_contexte tests.test_rls_postgresql tests.test_rls_requetes}"
MIN_FREE_MB=300
export PYTHONDONTWRITEBYTECODE=1
PATH="$PG_BIN:$PATH"; export PATH

libre=$(df -Pm "${TMPDIR:-/tmp}" | awk 'NR==2 {print $4}')
if [ "$libre" -lt "$MIN_FREE_MB" ]; then echo "Espace libre insuffisant : ${libre} Mo < ${MIN_FREE_MB} Mo. Arrêt." >&2; exit 3; fi

CREE=0
if [ -z "${PG_DIR:-}" ]; then PG_DIR="$(mktemp -d "${TMPDIR:-/tmp}/pg_rls.XXXXXX")"; CREE=1
elif [ -e "$PG_DIR" ]; then echo "PG_DIR existe déjà ($PG_DIR) : refus d'y créer ou d'y supprimer quoi que ce soit." >&2; exit 2
else mkdir -p "$PG_DIR"; CREE=1; fi
if [ -e "$PG_SOCK" ]; then echo "PG_SOCK existe déjà ($PG_SOCK) : refus." >&2; [ "$CREE" -eq 1 ] && rm -rf "$PG_DIR"; exit 2; fi
DATA="$PG_DIR/data"
DEMARRE=0

nettoyer() {
    statut=$?
    if [ "$DEMARRE" -eq 1 ]; then "$PG_BIN/pg_ctl" -D "$DATA" -m immediate -w stop >/dev/null 2>&1 || true; fi
    [ "$CREE" -eq 1 ] && [ -d "$PG_DIR" ] && rm -rf "$PG_DIR"
    rm -rf "$PG_SOCK"
    echo "== instance arrêtée, dossiers supprimés (code $statut)"
    exit "$statut"
}
trap nettoyer EXIT INT TERM

mkdir -p "$PG_SOCK" "$(dirname "$PG_LOG")"
"$PG_BIN/initdb" -D "$DATA" -U bootstrap_rls -A trust -E UTF8 --locale=C --no-sync >/dev/null
"$PG_BIN/pg_ctl" -D "$DATA" -w -l "$PG_DIR/serveur.log" \
    -o "-p $PG_PORT -c listen_addresses=127.0.0.1 -c unix_socket_directories=$PG_SOCK -c fsync=off -c synchronous_commit=off -c full_page_writes=off" start >/dev/null
DEMARRE=1
"$PG_BIN/psql" -h 127.0.0.1 -p "$PG_PORT" -U bootstrap_rls -d postgres -v ON_ERROR_STOP=1 -qX \
    -c "CREATE ROLE abad_test LOGIN CREATEDB NOSUPERUSER NOBYPASSRLS" \
    -c "CREATE ROLE abad_rls_run LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOCREATEDB" \
    -c "CREATE DATABASE abad_test OWNER abad_test"

STATUT=0
DJANGO_DEBUG=true RLS_TEST_RUNTIME_ROLE=abad_rls_run \
DJANGO_DATABASE_URL="postgresql://abad_test@127.0.0.1:$PG_PORT/abad_test" \
    "$PYTHON" manage.py test $LIBELLES --noinput -v 2 > "$PG_LOG" 2>&1 || STATUT=$?
tail -n 12 "$PG_LOG"
echo "Journal complet : $PG_LOG (statut $STATUT)"
exit "$STATUT"
