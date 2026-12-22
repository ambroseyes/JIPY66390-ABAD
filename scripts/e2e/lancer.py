"""Lanceur E2E navigateur : serveur de développement Django sur SQLite TEMPORAIRE, parcours Playwright, nettoyage.

    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/e2e/lancer.py [--captures DOSSIER] [--rapport FICHIER.md]

Garanties : la base est un fichier `e2e.sqlite3` créé dans un dossier temporaire neuf (`e2e-xxl-*`), jamais `db.sqlite3` ni une base
distante ; l'environnement du serveur est construit de zéro (aucune variable DJANGO_* héritée, donc aucune URL de base, aucun Redis) ;
le mot de passe est généré à l'exécution. Hors de la découverte de `manage.py test` : ce dossier n'est pas dans `tests/` et aucun
fichier n'y commence par `test`. Aucun accès Internet : le navigateur ne parle qu'à 127.0.0.1.
"""
import argparse
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
PREFIXE_DOSSIER = "e2e-xxl-"
NOM_BASE = "e2e.sqlite3"
HOTE = "127.0.0.1"
DELAI_DEMARRAGE_S = 40
VARIABLES_HERITEES = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR")
CODE_CGU = (
    "from core.models import DocumentJuridique\n"
    "d = DocumentJuridique.objects.create(type='cgu', version='1.0', langue='fr', titre=\"Conditions générales d'utilisation\","
    " contenu=\"## Objet\\n\\nTexte de test des conditions générales d'utilisation.\\n\")\n"
    "d.publier()\n"
)


class BaseNonTemporaire(ValueError):
    """La base demandée n'est pas un fichier SQLite jetable créé par ce lanceur."""


def verifier_base_temporaire(chemin, racine=RACINE, dossier_temp=None):
    """Renvoie le chemin résolu si c'est bien la base jetable attendue, sinon lève BaseNonTemporaire (fonction pure : ne touche à rien)."""
    texte = str(chemin)
    if "://" in texte or "192.168." in texte:
        raise BaseNonTemporaire("une URL ou un serveur distant n'est pas une base temporaire")
    base = Path(texte)
    if not base.is_absolute():
        raise BaseNonTemporaire("le chemin de la base doit être absolu")
    base = base.resolve()
    temp = Path(dossier_temp or tempfile.gettempdir()).resolve()
    if base.name != NOM_BASE or not base.parent.name.startswith(PREFIXE_DOSSIER):
        raise BaseNonTemporaire(f"seul <dossier temporaire>/{PREFIXE_DOSSIER}*/{NOM_BASE} est accepté")
    if temp not in base.parents:
        raise BaseNonTemporaire("la base doit se trouver dans le dossier temporaire du système")
    if Path(racine).resolve() in base.parents:
        raise BaseNonTemporaire("la base ne peut pas se trouver dans le dépôt")
    return base


def construire_environnement(dossier, base, port, environnement_parent=None):
    """Environnement du serveur, bâti de zéro : seules quelques variables neutres sont héritées, aucune variable DJANGO_*."""
    parent = os.environ if environnement_parent is None else environnement_parent
    herite = {nom: parent[nom] for nom in VARIABLES_HERITEES if nom in parent}
    return {
        **herite,
        "PYTHONDONTWRITEBYTECODE": "1",
        "DJANGO_DEBUG": "true",
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(48),
        "DJANGO_SQLITE_PATH": str(verifier_base_temporaire(base)),
        "DJANGO_ALLOWED_HOSTS": f"{HOTE},localhost",
        "DJANGO_MEDIA_ROOT": str(Path(dossier) / "media"),
        "DJANGO_PRIVATE_MEDIA_ROOT": str(Path(dossier) / "private_media"),
        "DJANGO_LOG_LEVEL": "ERROR",
        "E2E_PORT": str(port),
    }


def port_libre():
    with socket.socket() as s:
        s.bind((HOTE, 0))
        return s.getsockname()[1]


def manage(env, *arguments):
    """Lance `manage.py` depuis le dépôt avec l'environnement jetable ; lève CalledProcessError en cas d'échec."""
    subprocess.run([sys.executable, str(RACINE / "manage.py"), *arguments], cwd=RACINE, env=env, check=True, capture_output=True, text=True)


def attendre_serveur(url, delai_s=DELAI_DEMARRAGE_S):
    fin = time.monotonic() + delai_s
    while time.monotonic() < fin:
        try:
            with urllib.request.urlopen(url, timeout=2):  # noqa: S310 - 127.0.0.1 uniquement
                return
        except OSError:
            time.sleep(0.4)
    raise TimeoutError(f"le serveur ne répond pas sur {url} après {delai_s} s")


def demarrer_serveur(env, port):
    return subprocess.Popen([sys.executable, str(RACINE / "manage.py"), "runserver", f"{HOTE}:{port}", "--noreload"], cwd=RACINE, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)


def lancer_navigateur(playwright):
    """Chromium complet en mode headless (le « headless shell » n'est pas installé dans ce cache Playwright)."""
    return playwright.chromium.launch(headless=True, channel="chromium")


def analyser_arguments(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--captures", type=Path, help="dossier des captures (défaut : dossier temporaire e2e-captures-*, conservé)")
    p.add_argument("--rapport", type=Path, help="fichier Markdown à écrire (défaut : rien d'écrit, rapport sur la sortie standard)")
    return p.parse_args(argv)


def executer(args):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from playwright.sync_api import sync_playwright
    import parcours
    import rapport

    captures = args.captures or Path(tempfile.mkdtemp(prefix="e2e-captures-"))
    captures.mkdir(parents=True, exist_ok=True)
    dossier = Path(tempfile.mkdtemp(prefix=PREFIXE_DOSSIER)).resolve()
    port, serveur = port_libre(), None
    mot_de_passe, email = f"Zx9!{secrets.token_hex(8)}Qw", f"e2e-{secrets.token_hex(4)}@exemple.test"
    try:
        env = construire_environnement(dossier, dossier / NOM_BASE, port)
        manage(env, "migrate", "--noinput", "-v", "0")
        manage(env, "shell", "-c", CODE_CGU)
        serveur = demarrer_serveur(env, port)
        base_url = f"http://{HOTE}:{port}"
        attendre_serveur(base_url + "/healthz/")
        with sync_playwright() as pw:
            navigateur = lancer_navigateur(pw)
            version = navigateur.version
            resultats = parcours.jouer(navigateur, base_url, email, mot_de_passe, captures)
            navigateur.close()
        texte = rapport.markdown(resultats, version, captures)
        print(texte)
        if args.rapport:
            args.rapport.write_text(texte, encoding="utf-8")
        return 0 if rapport.tout_conforme(resultats) else 1
    finally:
        arreter(serveur)
        supprimer_dossier(dossier)


def arreter(serveur):
    """Arrête le serveur démarré par ce lanceur (et lui seul)."""
    if serveur is None:
        return
    serveur.terminate()
    try:
        serveur.wait(timeout=10)
    except subprocess.TimeoutExpired:
        serveur.kill()


def supprimer_dossier(dossier):
    import shutil
    shutil.rmtree(dossier, ignore_errors=True)


def main(argv=None):
    return executer(analyser_arguments(argv))


if __name__ == "__main__":
    sys.exit(main())
