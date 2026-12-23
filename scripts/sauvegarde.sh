#!/usr/bin/env bash
# Sauvegarde CHIFFRÉE de la base PostgreSQL : pg_dump (format personnalisé) -> AES-256-CBC (openssl, PBKDF2).
#
#   DJANGO_DATABASE_URL=postgresql://...            (base à sauvegarder, lue dans l'ENVIRONNEMENT)
#   SAUVEGARDE_DIR=/dossier/privé/hors/dépôt         (destination ; créée en mode 700)
#   SAUVEGARDE_PASSPHRASE_FILE=/chemin/hors/dépôt    (fichier en mode 600) ou SAUVEGARDE_PASSPHRASE=...
#   [SAUVEGARDE_RETENTION=14]  nombre de sauvegardes conservées (les plus anciennes sont purgées)
#   [SAUVEGARDE_JOURNAL=/chemin/journal.log]  journal (sans secret) ; sinon stderr seulement
#   [PYTHON=python3]
#
# Produit abad-AAAAMMJJTHHMMSSZ.dump.enc (+ .sha256 du fichier chiffré, + .clair.sha256 du dump en clair), droits 600.
# Aucun secret en argument de commande, aucun journal de secret, aucun dump en clair sur le disque.
# Code de sortie : 0 succès ; non nul au moindre échec (aucun fichier partiel ne reste).
set -euo pipefail
umask 077
HERE="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
# shellcheck source=lib_sauvegarde.sh
. "$HERE/lib_sauvegarde.sh"

[ -n "${SAUVEGARDE_DIR:-}" ] || echec 2 "SAUVEGARDE_DIR est requis (dossier privé, hors du dépôt)"
[ -n "${DJANGO_DATABASE_URL:-}" ] || echec 2 "DJANGO_DATABASE_URL est requis"
RETENTION="${SAUVEGARDE_RETENTION:-14}"
case "$RETENTION" in ''|*[!0-9]*) echec 2 "SAUVEGARDE_RETENTION doit être un entier >= 1" ;; esac
[ "$RETENTION" -ge 1 ] || echec 2 "SAUVEGARDE_RETENTION doit être un entier >= 1"
command -v openssl >/dev/null 2>&1 || echec 2 "openssl est introuvable"
command -v pg_dump >/dev/null 2>&1 || echec 2 "pg_dump est introuvable"
preparer_phrase_de_passe

case "$(chemin_futur "$SAUVEGARDE_DIR")/" in "$DEPOT"/*) echec 2 "SAUVEGARDE_DIR ne doit pas être dans le dépôt" ;; esac
mkdir -p "$SAUVEGARDE_DIR"
ecriture_groupe_ou_autres "$SAUVEGARDE_DIR" && echec 2 "SAUVEGARDE_DIR est modifiable par le groupe ou les autres : refusé"

NOM="abad-$(date -u +%Y%m%dT%H%M%SZ)"
FINAL="$SAUVEGARDE_DIR/$NOM.dump.enc"
PARTIEL="$FINAL.partiel"
TERMINE=0
nettoyer() {
    if [ "$TERMINE" != "1" ]; then
        rm -f "$PARTIEL" "$FINAL" "$FINAL.sha256" "$FINAL.sha256.partiel" "$SAUVEGARDE_DIR/$NOM.dump.clair.sha256" "$SAUVEGARDE_DIR/$NOM.dump.clair.sha256.partiel"
        journal ERREUR "sauvegarde interrompue : fichiers partiels retirés"
    fi
}
trap nettoyer EXIT
[ ! -e "$FINAL" ] || echec 1 "la sauvegarde $NOM existe déjà"

journal INFO "début de la sauvegarde $NOM (rétention $RETENTION)"
pg DJANGO_DATABASE_URL pg_dump --format=custom --no-owner --no-privileges | chiffrer > "$PARTIEL"
[ -s "$PARTIEL" ] || echec 1 "sauvegarde vide"

# Contrôle de relecture : déchiffrer, empreinte du dump en clair, et dump lisible par pg_restore (aucun fichier en clair).
CLAIR_SHA="$(dechiffrer < "$PARTIEL" | empreinte_flux)"
dechiffrer < "$PARTIEL" | pg_restore --list > /dev/null || echec 1 "contrôle de relecture : le dump déchiffré n'est pas lisible"
CHIFFRE_SHA="$(empreinte "$PARTIEL")"

mv "$PARTIEL" "$FINAL"
printf '%s  %s\n' "$CHIFFRE_SHA" "$NOM.dump.enc" > "$FINAL.sha256"
printf '%s  %s\n' "$CLAIR_SHA" "$NOM.dump" > "$SAUVEGARDE_DIR/$NOM.dump.clair.sha256"
chmod 600 "$FINAL" "$FINAL.sha256" "$SAUVEGARDE_DIR/$NOM.dump.clair.sha256"
TERMINE=1
journal INFO "sauvegarde écrite : $NOM.dump.enc ($(wc -c < "$FINAL" | tr -d ' ') octets, sha256 ${CHIFFRE_SHA%"${CHIFFRE_SHA#????????????}"}…)"

# Rotation : on garde les RETENTION plus récentes (l'horodatage UTC du nom se trie comme le temps).
ANCIENNES="$(find "$SAUVEGARDE_DIR" -maxdepth 1 -type f -name 'abad-????????T??????Z.dump.enc' | sort | awk -v k="$RETENTION" '{a[NR]=$0} END {for (i=1;i<=NR-k;i++) print a[i]}')"
if [ -n "$ANCIENNES" ]; then
    printf '%s\n' "$ANCIENNES" | while IFS= read -r ancienne; do
        base="${ancienne%.dump.enc}"
        rm -f "$ancienne" "$ancienne.sha256" "$base.dump.clair.sha256"
        journal INFO "rotation : $(basename "$ancienne") supprimée"
    done
fi
echo "$FINAL"
