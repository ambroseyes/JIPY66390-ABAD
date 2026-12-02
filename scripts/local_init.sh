#!/bin/sh
# Initialisation du serveur local, relançable sans effet : rien n'est effacé ni réinitialisé.
#   1. migrations, avec le rôle PROPRIÉTAIRE de la base ;
#   2. rôle d'exécution et droits (piste d'audit en ajout seul) ;
#   3. jeu de données fictives, SEULEMENT si DJANGO_DEMO_MODE=true (sinon la base reste vide : voir docs/ops/PREMIER_GERANT.md).
set -eu

: "${DJANGO_DATABASE_URL_OWNER:?DJANGO_DATABASE_URL_OWNER est obligatoire (rôle propriétaire)}"
: "${DJANGO_DATABASE_URL:?DJANGO_DATABASE_URL est obligatoire (rôle d exécution)}"

echo "== 1/3 migrations (rôle propriétaire)"
DJANGO_DATABASE_URL="$DJANGO_DATABASE_URL_OWNER" python manage.py migrate --noinput

echo "== 2/3 rôle d exécution et droits"
python scripts/demo_roles.py

if [ "${DJANGO_DEMO_MODE:-false}" = "true" ]; then
    echo "== 3/3 données de démonstration FICTIVES (rôle d exécution)"
    python manage.py seed_demo
    echo "== les mots de passe créés ne sont affichés qu une fois : docker compose logs init"
else
    echo "== 3/3 aucune donnée ajoutée (mode non démo) : créer le premier gérant avec creer_gerant"
fi
