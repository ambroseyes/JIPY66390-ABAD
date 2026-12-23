#!/bin/sh
# SEC-20 : contrôles de sécurité identiques en local et en CI (job `securite` de .github/workflows/ci.yml).
# Usage : sh scripts/ci_securite.sh        (PYTHON=... pour choisir l'interpréteur)
# Un outil absent est dit « NON EXÉCUTÉ » en local ; avec CI_STRICT=true (toujours le cas en CI) son absence est un ÉCHEC : aucun contrôle ne devient facultatif.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python}"
STRICT="${CI_STRICT:-false}"
NON_EXECUTES=""

outil() {  # outil <nom> <module> ... : 0 si le module est importable
    "$PYTHON" -m "$1" --version >/dev/null 2>&1
}
exiger() {
    if [ "$STRICT" = "true" ]; then
        echo "CI : $1 est requis (CI_STRICT=true) : python -m pip install $2" >&2
        exit 1
    fi
    NON_EXECUTES="$NON_EXECUTES $1"
    echo "NON EXÉCUTÉ : $1 absent (installer : python -m pip install $2)"
}

# Détection de secrets : UN SEUL point d'appel. Après fusion avec la branche secrets, remplacer le corps par :
#     "$PYTHON" scripts/balayage_secrets.py --tree
# puis supprimer scripts/analyse_secrets.py, scripts/secrets_factices.txt et les tests de DetectionDe* (voir docs/ops/FUSION_SECURITE_INFRA.md).
analyser_secrets() {
    "$PYTHON" scripts/analyse_secrets.py .
}

echo "== 1/6 détection de secrets (fichiers suivis par Git, sans réseau)"
analyser_secrets

echo "== 2/6 configuration de production : seuls les avertissements décidés"
"$PYTHON" scripts/verifier_production.py

echo "== 3/6 bandit : vulnérabilités de sévérité HAUTE (bloquant)"
if outil bandit; then
    "$PYTHON" -m bandit -q -r . --severity-level high --confidence-level medium -x ./tests,./.venv,./venv,./node_modules,./staticfiles,./XXL-LOCKIMMO_UI_Premium_V2
else
    exiger bandit bandit
fi

echo "== 4/6 semgrep : règles Django et Python, sévérité ERREUR (bloquant ; registre de règles = accès réseau)"
if outil semgrep; then
    "$PYTHON" -m semgrep scan --config p/django --config p/python --severity ERROR --error --metrics off --exclude tests --exclude .venv .
else
    exiger semgrep semgrep
fi

echo "== 5/6 audit des dépendances connues vulnérables (accès réseau)"
if outil pip_audit; then
    "$PYTHON" -m pip_audit -r requirements.txt
    "$PYTHON" -m pip_audit -r requirements-dev.txt
else
    exiger pip-audit pip-audit
fi

echo "== 6/6 permissions, isolation entre agences, CSRF, en-têtes et réglages de production"
DJANGO_DEBUG=true "$PYTHON" manage.py test \
    tests.test_permissions_iam tests.test_data_isolation tests.test_perimetre_agence tests.test_scope_verrou \
    tests.test_extranet_isolation tests.test_media_isolation tests.test_isolation_cache tests.test_csrf \
    tests.test_en_tetes_securite tests.test_production_settings tests.test_infra_securite tests.test_deploiement_local

if [ -n "$NON_EXECUTES" ]; then
    echo "CI sécurité : terminé, MAIS NON EXÉCUTÉ :$NON_EXECUTES"
else
    echo "CI sécurité : tous les contrôles ont réussi."
fi
