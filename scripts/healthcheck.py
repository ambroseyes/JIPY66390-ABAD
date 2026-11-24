"""Contrôle de santé exécuté DANS le conteneur (HEALTHCHECK du Dockerfile) : code de sortie 0 si l'application répond.

Sans dépendance (bibliothèque standard). L'en-tête Host reprend le premier hôte autorisé : sans lui, Django
refuserait la requête (ALLOWED_HOSTS) et le conteneur serait déclaré malade à tort.
"""
import os
import sys
import urllib.request


def host_header():
    first = (os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost").split(",")[0]).strip().lstrip(".")
    return "localhost" if first in ("", "*") else first


def main():
    port = os.environ.get("PORT", "8000")
    if not (port.isdigit() and 0 < int(port) < 65536):
        return 1  # PORT construit l'URL : une valeur à suffixe (chemin, requête) enverrait une requête inattendue
    request = urllib.request.Request(f"http://127.0.0.1:{port}/healthz/", headers={"Host": host_header()})
    try:
        with urllib.request.urlopen(request, timeout=4) as response:  # noqa: S310 - schéma « http » écrit en dur, hôte 127.0.0.1
            return 0 if response.status == 200 else 1
    except Exception:  # noqa: BLE001 - toute erreur (réseau, 4xx, 5xx) signifie « malade »
        return 1


if __name__ == "__main__":
    sys.exit(main())
