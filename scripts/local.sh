#!/bin/sh
# Pilote le serveur LOCAL (Docker Compose). Aucune valeur secrète dans le dépôt : deploy/local/.env est généré ici avec des secrets aléatoires,
# droits 600, jamais suivi par Git.
#
#   sh scripts/local.sh up [--sans-demo]   générer .env (une fois), construire, démarrer, attendre, afficher l'adresse
#   sh scripts/local.sh etat               état des services et de /readyz/
#   sh scripts/local.sh logs [service]     journaux (init : mots de passe de démonstration, affichés une fois)
#   sh scripts/local.sh gerant EMAIL "Agence"   créer le premier gérant (mode non démo) : affiche un lien d'activation
#   sh scripts/local.sh sauvegarde         copie de la base dans ~/abad-sauvegardes (droits privés)
#   sh scripts/local.sh certificat         exporter le certificat racine interne pour l'approuver dans le navigateur
#   sh scripts/local.sh arreter            arrêter (les données sont conservées) ; `detruire` les supprime, après confirmation
set -eu

RACINE="$(cd "$(dirname "$0")/.." && pwd)"
DOSSIER="$RACINE/deploy/local"
ENV_FILE="$DOSSIER/.env"

compose() { docker compose -f "$DOSSIER/docker-compose.yml" --env-file "$ENV_FILE" "$@"; }
secret() { openssl rand -base64 64 | tr -d '/+=\n' | cut -c1-"$1"; }
valeur() { grep "^$1=" "$ENV_FILE" | head -n 1 | cut -d= -f2-; }

verifier_docker() {
    command -v docker >/dev/null 2>&1 || { echo "Docker est requis (docker introuvable)." >&2; exit 1; }
    docker info >/dev/null 2>&1 || {
        echo "Le moteur Docker ne répond pas. Avec colima : colima start" >&2
        exit 1
    }
}

creer_env() {
    [ -f "$ENV_FILE" ] && return 0
    demo="true"
    [ "${1:-}" = "--sans-demo" ] && demo="false"
    proprietaire="$(secret 28)"
    execution="$(secret 28)"
    cache="$(secret 28)"
    umask 077
    cat > "$ENV_FILE" <<EOF
# Généré par scripts/local.sh le $(date -u +%Y-%m-%dT%H:%M:%SZ). Secrets aléatoires : ne pas partager, ne pas suivre avec Git.
LOCAL_HOST=localhost
LOCAL_HTTPS_PORT=8443
LOCAL_BIND=127.0.0.1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost:8443
DJANGO_DEMO_MODE=$demo
DJANGO_PUBLIC_SIGNUP=$demo
DJANGO_SECRET_KEY=$(secret 64)
METRICS_TOKEN=$(secret 32)
POSTGRES_DB=abad
POSTGRES_OWNER_USER=abad_owner
POSTGRES_OWNER_PASSWORD=$proprietaire
POSTGRES_RUNTIME_USER=abad_app
POSTGRES_RUNTIME_PASSWORD=$execution
# sslmode=disable : le trafic reste sur le réseau privé de Docker, et le conteneur PostgreSQL n'a pas de TLS (en production, TLS est exigé).
DJANGO_DATABASE_URL=postgresql://abad_app:$execution@db:5432/abad?sslmode=disable
DJANGO_DATABASE_URL_OWNER=postgresql://abad_owner:$proprietaire@db:5432/abad?sslmode=disable
# Sessions et cache : Redis sur le réseau privé de Docker seulement (aucun port publié).
REDIS_PASSWORD=$cache
DJANGO_REDIS_URL=redis://:$cache@cache:6379/0
EOF
    chmod 600 "$ENV_FILE"
    echo "Configuration créée : $ENV_FILE (mode démo : $demo)"
}

# Installation créée avant l'ajout du cache : on complète le fichier existant sans toucher aux secrets déjà générés.
completer_env() {
    grep -q "^DJANGO_REDIS_URL=" "$ENV_FILE" && return 0
    cache="$(secret 28)"
    umask 077
    {
        echo "REDIS_PASSWORD=$cache"
        echo "DJANGO_REDIS_URL=redis://:$cache@cache:6379/0"
    } >> "$ENV_FILE"
    chmod 600 "$ENV_FILE"
    echo "Cache de sessions ajouté à $ENV_FILE."
}

attendre() {
    url="https://localhost:$(valeur LOCAL_HTTPS_PORT)/readyz/"
    echo "Attente de $url ..."
    i=0
    while [ "$i" -lt 90 ]; do
        if curl -ks -o /dev/null -w '%{http_code}' "$url" 2>/dev/null | grep -q '^200$'; then
            echo "Prêt."
            return 0
        fi
        i=$((i + 1))
        sleep 2
    done
    echo "Pas prêt après 3 minutes. Voir : sh scripts/local.sh logs" >&2
    return 1
}

commande="${1:-aide}"
[ "$#" -gt 0 ] && shift

case "$commande" in
    up)
        verifier_docker
        mkdir -p "$DOSSIER"
        creer_env "${1:-}"
        completer_env
        compose up -d --build
        attendre
        echo ""
        echo "Application : https://localhost:$(valeur LOCAL_HTTPS_PORT)/XXL-IMMO"
        echo "Certificat interne : le navigateur avertit tant qu'il n'est pas approuvé (sh scripts/local.sh certificat)."
        if [ "$(valeur DJANGO_DEMO_MODE)" = "true" ]; then
            echo "Comptes de démonstration : sh scripts/local.sh logs init (mots de passe affichés une seule fois)."
        else
            echo "Base vide : créer le premier gérant avec : sh scripts/local.sh gerant EMAIL \"Agence\""
        fi
        ;;
    etat)
        verifier_docker
        compose ps
        curl -ks "https://localhost:$(valeur LOCAL_HTTPS_PORT)/readyz/" || true
        echo ""
        ;;
    logs)
        verifier_docker
        compose logs --no-color --tail 200 "$@"
        ;;
    gerant)
        verifier_docker
        [ "$#" -ge 1 ] || { echo "Usage : sh scripts/local.sh gerant EMAIL \"Nom de l'agence\"" >&2; exit 1; }
        compose exec app python manage.py creer_gerant --email "$1" --agence "${2:-Mon agence}" \
            --base-url "https://localhost:$(valeur LOCAL_HTTPS_PORT)"
        ;;
    sauvegarde)
        verifier_docker
        destination="$HOME/abad-sauvegardes"
        mkdir -p "$destination"
        chmod 700 "$destination"
        fichier="$destination/abad-$(date -u +%Y%m%dT%H%M%SZ).dump"
        umask 077
        compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-privileges' > "$fichier"
        [ -s "$fichier" ] || { rm -f "$fichier"; echo "Sauvegarde vide : abandonnée." >&2; exit 1; }
        echo "Sauvegarde : $fichier ($(wc -c < "$fichier") octets). Copie hors machine et chiffrement : à votre charge (docs/ops/SAUVEGARDE.md)."
        ;;
    certificat)
        verifier_docker
        sortie="$HOME/abad-local-racine.crt"
        compose cp proxy:/data/caddy/pki/authorities/local/root.crt "$sortie"
        echo "Certificat racine exporté : $sortie"
        echo "macOS : sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain \"$sortie\""
        ;;
    arreter)
        verifier_docker
        compose down
        ;;
    detruire)
        verifier_docker
        printf "Supprimer TOUTES les données locales (base, fichiers) ? Tapez OUI : "
        read -r reponse
        [ "$reponse" = "OUI" ] || { echo "Abandon."; exit 1; }
        compose down --volumes
        ;;
    *)
        sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
        ;;
esac
