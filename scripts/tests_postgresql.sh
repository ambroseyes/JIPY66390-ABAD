#!/bin/sh
# Suite complète sur une instance PostgreSQL 16 ÉPHÉMÈRE : créée, utilisée puis détruite (même en cas d'échec ou d'interruption).
# Usage : sh scripts/tests_postgresql.sh [libellé de tests, défaut « tests »]
# Variables (toutes facultatives) :
#   PG_BIN      dossier des binaires PostgreSQL (défaut : /opt/homebrew/opt/postgresql@16/bin, sinon le PATH)
#   PG_PORT     port TCP, sur 127.0.0.1 seulement (défaut 55432)
#   PG_DIR      dossier de travail jetable, créé puis SUPPRIMÉ (défaut : dossier temporaire). Doit ne pas exister.
#   PG_LOG      fichier du journal complet de la suite, conservé (défaut : ./reports/tests_postgresql.log)
#   PG_LOCALE   locale de la grappe (défaut fr_FR.UTF-8 : tri et casse comme en exploitation française)
#   PYTHON      interpréteur (défaut : python)
# Aucun secret : authentification « trust » limitée à la socket Unix du dossier jetable et à 127.0.0.1 ; aucun mot de passe.
# N'écoute jamais hors de la machine, ne lit ni n'écrit aucune base existante.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python}"
PG_PORT="${PG_PORT:-55432}"
PG_LOCALE="${PG_LOCALE:-fr_FR.UTF-8}"
PG_BIN="${PG_BIN:-/opt/homebrew/opt/postgresql@16/bin}"
[ -x "$PG_BIN/initdb" ] || PG_BIN="$(dirname "$(command -v initdb)")"
LIBELLE="${1:-tests}"
PG_LOG="${PG_LOG:-reports/tests_postgresql.log}"
CREE_PAR_NOUS=0
if [ -z "${PG_DIR:-}" ]; then
    PG_DIR="$(mktemp -d "${TMPDIR:-/tmp}/pg_suite.XXXXXX")"
    CREE_PAR_NOUS=1
elif [ -e "$PG_DIR" ]; then
    echo "PG_DIR existe déjà ($PG_DIR) : refus d'y créer ou d'y supprimer quoi que ce soit." >&2
    exit 2
else
    mkdir -p "$PG_DIR"
    CREE_PAR_NOUS=1
fi
DATA="$PG_DIR/data"
SOCK="$PG_DIR/sock"
DEMARRE=0

nettoyer() {
    statut=$?
    if [ "$DEMARRE" -eq 1 ]; then
        "$PG_BIN/pg_ctl" -D "$DATA" -m immediate -w stop >/dev/null 2>&1 || true
    fi
    if [ "$CREE_PAR_NOUS" -eq 1 ] && [ -d "$PG_DIR" ]; then
        rm -rf "$PG_DIR"
    fi
    exit "$statut"
}
trap nettoyer EXIT INT TERM

mkdir -p "$SOCK" "$(dirname "$PG_LOG")"
"$PG_BIN/initdb" -D "$DATA" -U amorce_pg -A trust -E UTF8 --locale="$PG_LOCALE" >/dev/null
"$PG_BIN/pg_ctl" -D "$DATA" -w -l "$PG_DIR/serveur.log" \
    -o "-p $PG_PORT -c listen_addresses=127.0.0.1 -c unix_socket_directories=$SOCK -c fsync=off -c synchronous_commit=off -c full_page_writes=off" start >/dev/null
DEMARRE=1
"$PG_BIN/psql" -h "$SOCK" -p "$PG_PORT" -U amorce_pg -d postgres -v ON_ERROR_STOP=1 -q \
    -c "CREATE ROLE abad_test LOGIN CREATEDB" -c "CREATE DATABASE abad_test OWNER abad_test"

DJANGO_DEBUG=true \
DJANGO_DATABASE_URL="postgresql://abad_test@127.0.0.1:$PG_PORT/abad_test" \
    "$PYTHON" -c "import django, os; os.environ['DJANGO_SETTINGS_MODULE']='src.settings'; django.setup(); from django.db import connection; print('moteur :', connection.vendor, connection.cursor().connection.info.server_version)"

# Sans --parallel : la suite est exécutée dans l'ordre, une seule base de test (test_abad_test), détruite à la fin.
STATUT=0
DJANGO_DEBUG=true \
DJANGO_DATABASE_URL="postgresql://abad_test@127.0.0.1:$PG_PORT/abad_test" \
    "$PYTHON" manage.py test "$LIBELLE" --noinput > "$PG_LOG" 2>&1 || STATUT=$?
tail -n 8 "$PG_LOG"
echo "Journal complet : $PG_LOG (statut $STATUT)"
exit "$STATUT"
