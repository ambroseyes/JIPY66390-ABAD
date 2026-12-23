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
APPS="abonnements accounts annonces comptes core audit identites md_cptable md_etat_lieu md_extranet md_finance md_GED md_locative md_conformite md_reg md_syndic md_transaction md_travaux profils isolation_rls securite"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "== 1/6 analyse statique (ruff) : nommage, sécurité, exceptions larges, logique"
if ! "$PYTHON" -m ruff --version >/dev/null 2>&1; then
    echo "ruff est requis : python -m pip install -r requirements-dev.txt" >&2
    exit 1
fi
# Toute l'application : chaque application de la liste APPS, src et scripts. Seuls les dossiers de migrations (générés)
# et les tests.py vides sont exclus, explicitement : un nouveau code est analysé sans avoir à l'ajouter ici.
# Les noms hérités qu'on ne peut pas renommer (tables, migrations) portent un « noqa » motivé, ligne par ligne.
"$PYTHON" -m ruff check --no-cache --select N,S,BLE,E722,B,F \
    --extend-exclude migrations --extend-exclude tests.py \
    $APPS scripts src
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
DJANGO_ALLOWED_HOSTS=exemple.test DJANGO_SQLITE_PATH="$TMP/production.sqlite3" \
DJANGO_HSTS_SECONDS=3600 DJANGO_HSTS_INCLUDE_SUBDOMAINS=true DJANGO_HSTS_PRELOAD=true \
  "$PYTHON" manage.py check --deploy --fail-level WARNING

echo "== 6/6 tests mesurés par coverage (lignes et branches) ; le seuil est dans pyproject.toml"
if ! "$PYTHON" -m coverage --version >/dev/null 2>&1; then
    echo "coverage est requis : python -m pip install -r requirements-dev.txt" >&2
    exit 1
fi
REPORTS="${COVERAGE_REPORT_DIR:-reports}"
if ! mkdir -p "$REPORTS"; then
    echo "CI : impossible de créer le dossier des rapports de couverture ($REPORTS) ; choisir un autre dossier avec COVERAGE_REPORT_DIR." >&2
    exit 1
fi
export COVERAGE_FILE="$TMP/.coverage"
DJANGO_DEBUG=true DJANGO_SQLITE_PATH="$TMP/tests.sqlite3" "$PYTHON" -m coverage run manage.py test tests
# Les rapports sont produits même si le seuil n'est pas atteint (ils servent à comprendre l'échec) ; l'échec reste l'échec.
# Deux échecs de nature différente, jamais confondus : le seuil (ou l'absence de mesure) et la production des rapports.
STATUT_SEUIL=0
STATUT_RAPPORTS=0
"$PYTHON" -m coverage report || STATUT_SEUIL=$?
"$PYTHON" -m coverage xml -o "$REPORTS/coverage.xml" || STATUT_RAPPORTS=$?
# Les données brutes sont conservées pour que la CI fusionne la mesure SQLite et la mesure PostgreSQL (QA-6).
if [ -f "$COVERAGE_FILE" ]; then
    cp "$COVERAGE_FILE" "$REPORTS/coverage.data" || STATUT_RAPPORTS=$?
fi
"$PYTHON" -m coverage html -d "$REPORTS/html" || STATUT_RAPPORTS=$?
if [ "$STATUT_SEUIL" -ne 0 ]; then
    echo "CI : couverture sous le seuil de pyproject.toml (ou aucune mesure)." >&2
fi
if [ "$STATUT_RAPPORTS" -ne 0 ]; then
    echo "CI : production des rapports de couverture impossible ($REPORTS)." >&2
fi
if [ "$STATUT_SEUIL" -ne 0 ]; then
    exit "$STATUT_SEUIL"
fi
if [ "$STATUT_RAPPORTS" -ne 0 ]; then
    exit "$STATUT_RAPPORTS"
fi

echo "CI : toutes les étapes ont réussi."
