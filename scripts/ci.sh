#!/bin/sh
# Intégration continue : les mêmes étapes en local et dans GitHub Actions (.github/workflows/ci.yml).
# Usage : sh scripts/ci.sh        (PYTHON=chemin/vers/python pour choisir l'interpréteur)
# Aucun secret n'est lu ni écrit : la clé de la vérification « production » est tirée au hasard à chaque exécution.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python}"
# Garde-fou : ne jamais migrer ni toucher une base fournie par l'environnement de la personne qui lance ce script
# (étape « migrations depuis une base vide »). Seul le job PostgreSQL de la CI, dont la base est jetable, l'autorise.
if [ "${CI_ALLOW_DATABASE_URL:-}" != "true" ]; then
    unset DJANGO_DATABASE_URL
fi
APPS="accounts annonces core audit md_cptable md_etat_lieu md_extranet md_finance md_GED md_locative md_reg md_syndic md_transaction md_travaux"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "== 1/6 analyse statique (ruff) : nommage, sécurité, exceptions larges, logique"
if ! "$PYTHON" -m ruff --version >/dev/null 2>&1; then
    echo "ruff est requis : python -m pip install -r requirements-dev.txt" >&2
    exit 1
fi
# Code écrit pendant la remise à niveau (le code hérité reste à nettoyer : renommer changerait des URL existantes).
"$PYTHON" -m ruff check --no-cache --select N,S,BLE,E722,B,F \
    core audit scripts src/dburl.py \
    accounts/authentication.py \
    md_locative/models.py md_locative/forms.py md_locative/views.py md_locative/urls.py md_locative/loyers.py md_locative/quittances.py \
    accounts/utility/confirm_delete.py accounts/utility/login_throttle.py accounts/utility/per_account_unique.py
# Tests : secrets littéraux, exceptions larges, erreurs de logique.
"$PYTHON" -m ruff check --no-cache --select N,S105,S106,S107,S108,S603,S607,BLE,E722,F tests

echo "== 2/6 manage.py check (développement)"
DJANGO_DEBUG=true "$PYTHON" manage.py check

echo "== 3/6 aucune modification de modèle sans migration (nos applications)"
DJANGO_DEBUG=true "$PYTHON" manage.py makemigrations --check --dry-run $APPS

echo "== 4/6 migrations depuis une base vide et collecte des fichiers statiques"
DJANGO_DEBUG=true DJANGO_SQLITE_PATH="$TMP/vide.sqlite3" "$PYTHON" manage.py migrate --noinput
DJANGO_DEBUG=true DJANGO_STATIC_ROOT="$TMP/statiques" "$PYTHON" manage.py collectstatic --noinput > /dev/null

echo "== 5/6 configuration de production : check --deploy sans aucun avertissement"
DJANGO_DEBUG=false \
DJANGO_SECRET_KEY="$("$PYTHON" -c 'import secrets; print(secrets.token_urlsafe(60))')" \
DJANGO_ALLOWED_HOSTS=exemple.test \
DJANGO_HSTS_SECONDS=3600 DJANGO_HSTS_INCLUDE_SUBDOMAINS=true DJANGO_HSTS_PRELOAD=true \
  "$PYTHON" manage.py check --deploy --fail-level WARNING

echo "== 6/6 tests"
DJANGO_DEBUG=true DJANGO_SQLITE_PATH="$TMP/tests.sqlite3" "$PYTHON" manage.py test tests

echo "CI : toutes les étapes ont réussi."
