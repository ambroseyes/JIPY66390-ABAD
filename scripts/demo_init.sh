#!/bin/sh
# Initialisation de la démo, une fois par déploiement. Relançable sans effet : rien n'est effacé ni réinitialisé.
#   1. migrations, avec le rôle PROPRIÉTAIRE de la base ;
#   2. rôle d'exécution et droits (piste d'audit en ajout seul) ;
#   3. jeu de données fictives, avec le rôle d'EXÉCUTION (seed_demo n'ajoute que ce qui manque).
set -eu

: "${DJANGO_DATABASE_URL_OWNER:?DJANGO_DATABASE_URL_OWNER est obligatoire (rôle propriétaire)}"
: "${DJANGO_DATABASE_URL:?DJANGO_DATABASE_URL est obligatoire (rôle d exécution)}"

echo "== 1/3 migrations (rôle propriétaire)"
DJANGO_DATABASE_URL="$DJANGO_DATABASE_URL_OWNER" python manage.py migrate --noinput

echo "== 2/3 rôle d exécution et droits"
python scripts/demo_roles.py

echo "== 3/3 données de démonstration (rôle d exécution)"
if [ "${DEMO_WITH_ADMIN:-false}" = "true" ]; then
    python manage.py seed_demo --with-admin
else
    python manage.py seed_demo
fi
echo "== terminé : les mots de passe créés ne sont affichés qu une fois, ci-dessus"
