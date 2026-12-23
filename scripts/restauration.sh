#!/usr/bin/env bash
# Restauration d'une sauvegarde faite par scripts/sauvegarde.sh : vérification, déchiffrement, pg_restore.
#
#   SAUVEGARDE_FICHIER=/dossier/abad-AAAAMMJJTHHMMSSZ.dump.enc
#   RESTORE_DATABASE_URL=postgresql://...            (base CIBLE, lue dans l'ENVIRONNEMENT)
#   SAUVEGARDE_PASSPHRASE_FILE=/chemin (mode 600, hors dépôt) ou SAUVEGARDE_PASSPHRASE=...
#   [RESTAURATION_CREER=oui]    crée la base cible si elle n'existe pas (rôle avec CREATEDB)
#   [RESTAURATION_ECRASER=oui]  autorise la restauration dans une base NON VIDE (--clean --if-exists) ; sinon refus
#   [SAUVEGARDE_JOURNAL=...] [PYTHON=python3]
#
# Ordre des garde-fous, TOUS avant la moindre écriture dans la base : somme de contrôle du fichier chiffré (4),
# déchiffrement (5 : clé incorrecte), somme du dump en clair (5), lisibilité par pg_restore (4), base cible
# inexistante ou vide (3). La restauration se fait en une seule transaction. Les rôles ne sont pas dans la
# sauvegarde : rejouer scripts/postgresql_roles.sql ensuite.
# Codes : 0 succès ; 2 configuration ; 3 base cible non vide/inexistante ; 4 sauvegarde altérée ; 5 clé incorrecte.
set -euo pipefail
umask 077
HERE="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
# shellcheck source=lib_sauvegarde.sh
. "$HERE/lib_sauvegarde.sh"

[ -n "${SAUVEGARDE_FICHIER:-}" ] || echec 2 "SAUVEGARDE_FICHIER est requis"
[ -n "${RESTORE_DATABASE_URL:-}" ] || echec 2 "RESTORE_DATABASE_URL est requis"
[ -f "$SAUVEGARDE_FICHIER" ] || echec 2 "sauvegarde introuvable"
command -v openssl >/dev/null 2>&1 || echec 2 "openssl est introuvable"
command -v pg_restore >/dev/null 2>&1 || echec 2 "pg_restore est introuvable"
preparer_phrase_de_passe

SOMME_CHIFFRE="$SAUVEGARDE_FICHIER.sha256"
BASE="${SAUVEGARDE_FICHIER%.dump.enc}"
SOMME_CLAIR="$BASE.dump.clair.sha256"
[ -f "$SOMME_CHIFFRE" ] && [ -f "$SOMME_CLAIR" ] || echec 4 "sommes de contrôle manquantes : restauration refusée"

journal INFO "1/5 somme de contrôle du fichier chiffré"
[ "$(empreinte "$SAUVEGARDE_FICHIER")" = "$(cut -d' ' -f1 < "$SOMME_CHIFFRE")" ] \
    || echec 4 "fichier altéré (somme de contrôle différente) : restauration refusée, base non touchée"

TMP="$(mktemp -d "${TMPDIR:-/tmp}/abad-restauration.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
journal INFO "2/5 déchiffrement"
dechiffrer < "$SAUVEGARDE_FICHIER" > "$TMP/base.dump" 2>/dev/null \
    || echec 5 "déchiffrement impossible (clé incorrecte ?) : restauration refusée, base non touchée"
[ "$(empreinte "$TMP/base.dump")" = "$(cut -d' ' -f1 < "$SOMME_CLAIR")" ] \
    || echec 5 "contenu déchiffré différent de l'original (clé incorrecte ?) : restauration refusée, base non touchée"
journal INFO "3/5 lisibilité du dump"
pg_restore --list "$TMP/base.dump" > /dev/null 2>&1 || echec 4 "dump illisible : restauration refusée, base non touchée"

journal INFO "4/5 base cible"
EXISTE="$(pg RESTORE_DATABASE_URL sh -c 'printf "%s\n" "select 1 from pg_database where datname = :'"'"'n'"'"'" | exec psql --no-psqlrc -qtA -d postgres -v n="$PGDATABASE"' 2>/dev/null || true)"
if [ "$EXISTE" != "1" ]; then
    [ "${RESTAURATION_CREER:-}" = "oui" ] || echec 3 "la base cible n'existe pas (RESTAURATION_CREER=oui pour la créer) : rien n'a été modifié"
    pg RESTORE_DATABASE_URL sh -c 'exec createdb -- "$PGDATABASE"' >/dev/null 2>&1 || echec 3 "création de la base cible impossible"
    journal INFO "base cible créée"
fi
TABLES="$(pg RESTORE_DATABASE_URL psql --no-psqlrc -qtAc "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema')" 2>/dev/null)" \
    || echec 3 "base cible inaccessible"
OPTIONS_CLEAN=""
if [ "$TABLES" != "0" ]; then
    [ "${RESTAURATION_ECRASER:-}" = "oui" ] || echec 3 "la base cible n'est pas vide ($TABLES tables) : restauration refusée, rien n'a été modifié (RESTAURATION_ECRASER=oui pour écraser)"
    OPTIONS_CLEAN="--clean --if-exists"
    journal AVERTISSEMENT "RESTAURATION_ECRASER=oui : la base cible non vide sera écrasée"
fi

journal INFO "5/5 pg_restore (une seule transaction)"
# shellcheck disable=SC2086
pg RESTORE_DATABASE_URL sh -c 'exec pg_restore --no-owner --no-privileges --exit-on-error --single-transaction '"$OPTIONS_CLEAN"' -d "$PGDATABASE" "$1"' sh "$TMP/base.dump" \
    || echec 1 "pg_restore a échoué (transaction annulée)"
journal INFO "restauration terminée"
