"""SEC-05 / SEC-20 : `manage.py check --deploy` sur la configuration du serveur de recette ; échoue si un avertissement NON décidé apparaît.

Avertissements décidés (décision humaine en attente, voir XXL-Lockimmo_Security/09_HTTPS_TLS.md) : security.W004 tant que la durée HSTS n'est pas choisie.
Aucun secret : la clé est tirée au hasard à chaque exécution. Usage : python scripts/verifier_production.py   (HSTS_DECIDE=true : plus aucun avertissement toléré)
"""
import os
import re
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DECIDES = frozenset({"security.W004"})


def avertissements_inattendus(sortie: str, decides=DECIDES) -> set:
    return set(re.findall(r"\((\w+\.[WEC]\d+)\)", sortie)) - set(decides)


def main() -> int:
    env = {
        "PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(RACINE), "PYTHONDONTWRITEBYTECODE": "1",
        "DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_ALLOWED_HOSTS": "exemple.test",
        # Base choisie explicitement (la production sans base choisie est refusée) : fichier temporaire, jamais créé ni migré par ce contrôle.
        "DJANGO_SQLITE_PATH": os.path.join(tempfile.gettempdir(), f"abad-verifier-{secrets.token_hex(6)}.sqlite3"),
        # Comme deploy/local/docker-compose.yml : proxy TLS de confiance, cache partagé, HSTS non activé.
        "DJANGO_BEHIND_TLS_PROXY": "true", "DJANGO_REDIS_URL": f"redis://:{secrets.token_urlsafe(12)}@cache.exemple.test:6379/0",
        "DJANGO_HSTS_SECONDS": "0",
    }
    if os.environ.get("HSTS_DECIDE") == "true":
        # Décision prise : HSTS complet (un an, sous-domaines, préchargement) ; plus aucun avertissement n'est toléré.
        env.update({"DJANGO_HSTS_SECONDS": "31536000", "DJANGO_HSTS_INCLUDE_SUBDOMAINS": "true", "DJANGO_HSTS_PRELOAD": "true"})
    fait = subprocess.run([sys.executable, "manage.py", "check", "--deploy"], cwd=RACINE, env=env, capture_output=True, text=True)  # noqa: S603 - arguments fixes, sans shell
    sortie = fait.stdout + fait.stderr
    if fait.returncode != 0:
        print(sortie, file=sys.stderr)
        return 1
    decides = set() if os.environ.get("HSTS_DECIDE") == "true" else DECIDES
    inattendus = avertissements_inattendus(sortie, decides)
    if inattendus:
        print("verifier_production : avertissement(s) non décidé(s) : " + ", ".join(sorted(inattendus)), file=sys.stderr)
        return 1
    print("verifier_production : seuls les avertissements décidés subsistent (" + ", ".join(sorted(decides)) + ").")
    return 0


if __name__ == "__main__":
    sys.exit(main())
