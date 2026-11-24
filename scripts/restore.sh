#!/bin/sh
# Restauration d'une sauvegarde faite par scripts/backup.sh dans une base VIDE.
#
#   BACKUP=/dossier/abad-AAAAMMJJTHHMMSSZ RESTORE_DATABASE_URL=postgresql://... \
#     [RESTORE_DATA_DIR=/data] sh scripts/restore.sh
#
# Garde-fous : l'intégrité est vérifiée AVANT toute écriture (une sauvegarde altérée est refusée) ; la base cible
# doit être vide (jamais d'écrasement) ; la restauration se fait en une seule transaction (tout ou rien).
# Après une restauration : rejouer scripts/postgresql_roles.sql pour redonner leurs droits aux rôles.
set -eu
umask 077
HERE="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
: "${BACKUP:?BACKUP est requis : dossier de la sauvegarde a restaurer}"
: "${RESTORE_DATABASE_URL:?RESTORE_DATABASE_URL est requis (base cible, vide)}"
pg() { "$PYTHON" "$HERE/with_pg_env.py" --url-var RESTORE_DATABASE_URL -- "$@"; }

echo "== 1/4 intégrité de la sauvegarde"
"$PYTHON" "$HERE/checksums.py" verify "$BACKUP" || { echo "Sauvegarde altérée ou incomplète : restauration refusée." >&2; exit 4; }

echo "== 2/4 la base cible doit être vide"
TABLES="$(pg psql --no-psqlrc -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")"
if [ "$TABLES" != "0" ]; then
    echo "La base cible n'est pas vide ($TABLES tables) : restauration refusée, rien n'a été modifié." >&2
    exit 3
fi

echo "== 3/4 base de données"
pg sh -c 'exec pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -d "$PGDATABASE" "$1"' sh "$BACKUP/base.dump"

echo "== 4/4 fichiers"
if [ -f "$BACKUP/fichiers.tar.gz" ]; then
    if [ -z "${RESTORE_DATA_DIR:-}" ]; then
        echo "Attention : la sauvegarde contient des fichiers, RESTORE_DATA_DIR n'est pas défini : fichiers NON restaurés." >&2
    else
        [ -d "$RESTORE_DATA_DIR" ] || { echo "RESTORE_DATA_DIR n'existe pas : $RESTORE_DATA_DIR" >&2; exit 1; }
        [ -z "$(ls -A "$RESTORE_DATA_DIR")" ] || { echo "RESTORE_DATA_DIR n'est pas vide : fichiers non restaurés." >&2; exit 3; }
        tar -xzf "$BACKUP/fichiers.tar.gz" -C "$RESTORE_DATA_DIR"
    fi
fi
echo "Restauration terminée."
