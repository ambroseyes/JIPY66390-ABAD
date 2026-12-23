#!/bin/sh
# Garde contre la dépendance à l'ordre des tests (TEST-09 / P0-08).
#
# Usage :
#   sh scripts/verifier_ordre_aleatoire.sh            sous-ensemble rapide, graine fixe (quelques minutes)
#   sh scripts/verifier_ordre_aleatoire.sh complet    suite complète, les trois graines de référence (~40 min, SANS --parallel)
#   sh scripts/verifier_ordre_aleatoire.sh complet 42 suite complète, une graine au choix
# Variables : PYTHON=chemin/vers/python ; GRAINE=<entier> pour la graine du mode rapide.
#
# Le mode rapide mélange les modules qui portent l'état global le plus exposé (caches et limiteurs de débit, abonnements,
# audit, agence active, comptes). Il ne remplace PAS le mode complet : un défaut d'ordre peut venir d'un couple de tests
# éloignés que ce sous-ensemble ne réunit pas. Le mode complet n'est pas dans la découverte par défaut : il dure ~13 min par graine.
# La graine est affichée par Django (« Using shuffle seed ») : en cas d'échec, relancer avec la même graine et le test seul.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python}"
MODE="${1:-rapide}"
# Garde-fou : jamais la base d'un environnement réel (même règle que scripts/ci.sh).
unset DJANGO_DATABASE_URL
export PYTHONDONTWRITEBYTECODE=1 DJANGO_DEBUG=true

SOUS_ENSEMBLE="tests.test_isolation_cache tests.test_abonnements tests.test_audit tests.test_agence_active \
tests.test_agences_multiples tests.test_badges_etat tests.test_comptes_garanties tests.test_comptes_organisation \
tests.test_comptes_vues tests.test_connexion_egalisation_duree"
GRAINES_COMPLETES="1 20261223 987654321"

case "$MODE" in
    rapide)
        GRAINE="${GRAINE:-20261223}"
        echo "== ordre aléatoire, sous-ensemble rapide, graine $GRAINE"
        # shellcheck disable=SC2086
        "$PYTHON" manage.py test $SOUS_ENSEMBLE --shuffle "$GRAINE"
        ;;
    complet)
        for graine in ${2:-$GRAINES_COMPLETES}; do
            echo "== ordre aléatoire, suite complète, graine $graine"
            "$PYTHON" manage.py test tests --shuffle "$graine"
        done
        ;;
    *)
        echo "mode inconnu : $MODE (rapide | complet [graine])" >&2
        exit 2
        ;;
esac
