# Fonctions communes à scripts/sauvegarde.sh et scripts/restauration.sh (à inclure avec `.`, jamais exécuté seul).
# Aucune fonction n'affiche une URL, une phrase de passe ou une variable d'environnement.

journal() {  # journal NIVEAU message... : horodaté UTC, sur stderr, et dans SAUVEGARDE_JOURNAL s'il est défini
    _niveau="$1"; shift
    _ligne="$(date -u +%Y-%m-%dT%H:%M:%SZ) [$_niveau] $*"
    echo "$_ligne" >&2
    if [ -n "${SAUVEGARDE_JOURNAL:-}" ]; then
        ( umask 077; printf '%s\n' "$_ligne" >> "$SAUVEGARDE_JOURNAL" ) || true
    fi
}

echec() {  # echec CODE message... : journalise et sort avec le code
    _code="$1"; shift
    journal ERREUR "$*"
    exit "$_code"
}

empreinte() {  # empreinte FICHIER : SHA-256 en hexadécimal
    if command -v sha256sum >/dev/null 2>&1; then sha256sum < "$1" | cut -d' ' -f1
    else shasum -a 256 < "$1" | cut -d' ' -f1; fi
}

empreinte_flux() {  # empreinte_flux : SHA-256 de l'entrée standard
    if command -v sha256sum >/dev/null 2>&1; then sha256sum | cut -d' ' -f1
    else shasum -a 256 | cut -d' ' -f1; fi
}

acces_groupe_ou_autres() {  # vrai si un droit quelconque est donné au groupe ou aux autres
    [ -n "$(find "$1" -maxdepth 0 \( -perm -040 -o -perm -020 -o -perm -010 -o -perm -004 -o -perm -002 -o -perm -001 \) -print 2>/dev/null)" ] && return 0
    return 1
}

ecriture_groupe_ou_autres() {  # vrai si le groupe ou les autres peuvent écrire
    [ -n "$(find "$1" -maxdepth 0 \( -perm -020 -o -perm -002 \) -print 2>/dev/null)" ] && return 0
    return 1
}

chemin_futur() {  # chemin absolu même si le dossier n'existe pas encore (ancêtre existant résolu, reste ajouté)
    _reste=""; _cur="$1"
    case "$_cur" in /*) ;; *) _cur="$(pwd -P)/$_cur" ;; esac
    while [ ! -d "$_cur" ]; do _reste="/$(basename "$_cur")$_reste"; _cur="$(dirname "$_cur")"; done
    printf '%s%s\n' "$(cd "$_cur" && pwd -P)" "$_reste"
}

chemin_absolu() {
    ( cd "$(dirname "$1")" 2>/dev/null && printf '%s/%s\n' "$(pwd -P)" "$(basename "$1")" )
}

# Prépare PASS_ARG (argument -pass d'openssl : « file:chemin » ou « env:NOM », jamais la valeur).
preparer_phrase_de_passe() {
    DEPOT="$(cd "$HERE/.." && pwd -P)"
    if [ -n "${SAUVEGARDE_PASSPHRASE_FILE:-}" ]; then
        [ -f "$SAUVEGARDE_PASSPHRASE_FILE" ] || echec 2 "SAUVEGARDE_PASSPHRASE_FILE : fichier introuvable"
        _abs="$(chemin_absolu "$SAUVEGARDE_PASSPHRASE_FILE")"
        case "$_abs" in "$DEPOT"/*) echec 2 "la phrase de passe ne doit pas se trouver dans le dépôt" ;; esac
        acces_groupe_ou_autres "$SAUVEGARDE_PASSPHRASE_FILE" && echec 2 "le fichier de phrase de passe doit être en mode 600 (aucun droit pour le groupe ni les autres)"
        [ "$(wc -c < "$SAUVEGARDE_PASSPHRASE_FILE" | tr -d ' ')" -ge "$PHRASE_MIN" ] || echec 2 "phrase de passe trop courte (minimum $PHRASE_MIN caractères)"
        PASS_ARG="file:$SAUVEGARDE_PASSPHRASE_FILE"
    elif [ -n "${SAUVEGARDE_PASSPHRASE:-}" ]; then
        [ "${#SAUVEGARDE_PASSPHRASE}" -ge "$PHRASE_MIN" ] || echec 2 "phrase de passe trop courte (minimum $PHRASE_MIN caractères)"
        PASS_ARG="env:SAUVEGARDE_PASSPHRASE"
    else
        echec 2 "phrase de passe absente : définir SAUVEGARDE_PASSPHRASE_FILE (fichier 600 hors dépôt) ou SAUVEGARDE_PASSPHRASE"
    fi
}

PHRASE_MIN=16
CHIFFREMENT_ITERATIONS=600000

chiffrer() {  # entrée standard -> sortie standard
    openssl enc -aes-256-cbc -pbkdf2 -iter "$CHIFFREMENT_ITERATIONS" -salt -pass "$PASS_ARG"
}

dechiffrer() {
    openssl enc -d -aes-256-cbc -pbkdf2 -iter "$CHIFFREMENT_ITERATIONS" -pass "$PASS_ARG"
}

pg() {  # pg VARIABLE_URL commande... : la connexion passe par l'environnement, jamais par un argument
    _var="$1"; shift
    "$PYTHON" "$HERE/with_pg_env.py" --url-var "$_var" -- "$@"
}
