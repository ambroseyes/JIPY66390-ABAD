#!/bin/sh
# Sauvegarde : base PostgreSQL (format personnalisé) + fichiers téléversés (facultatif) + sommes de contrôle.
#
#   BACKUP_DIR=/dossier/privé [DATA_DIR=/data] DJANGO_DATABASE_URL=postgresql://... sh scripts/backup.sh
#
# Écrit un dossier abad-AAAAMMJJTHHMMSSZ/ et affiche son chemin. Les droits sont privés (umask 077) : une
# sauvegarde contient des données personnelles. Ni chiffrement ni copie hors site ici : voir docs/ops/SAUVEGARDE.md.
# Le mot de passe passe par l'environnement (scripts/with_pg_env.py), jamais par un argument de commande.
set -eu
umask 077
HERE="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
: "${BACKUP_DIR:?BACKUP_DIR est requis (dossier PRIVÉ, hors du dépôt)}"

DEST="$BACKUP_DIR/abad-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$DEST"
DONE=0
# Une sauvegarde partielle ne doit jamais ressembler à une sauvegarde valable.
trap 'if [ "$DONE" != "1" ]; then rm -r "$DEST"; echo "Sauvegarde interrompue : dossier partiel retiré." >&2; fi' EXIT

"$PYTHON" "$HERE/with_pg_env.py" -- pg_dump --format=custom --no-owner --no-privileges --file "$DEST/base.dump"

if [ -n "${DATA_DIR:-}" ]; then
    [ -d "$DATA_DIR" ] || { echo "DATA_DIR n'existe pas : $DATA_DIR" >&2; exit 1; }
    tar -C "$DATA_DIR" -czf "$DEST/fichiers.tar.gz" .
fi

"$PYTHON" "$HERE/checksums.py" write "$DEST"
DONE=1
echo "$DEST"
