"""SEC-03 : en production, le démarrage échoue si une configuration de sécurité obligatoire manque ou garde une valeur d'exemple.

Chaque cas s'exécute dans un interpréteur séparé, environnement entièrement contrôlé. Aucune valeur de secret n'est
écrite ici : les clés sont tirées au hasard à chaque exécution, les valeurs « d'exemple » sont des repères publics.
"""
import os
import secrets
import string
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIRE = "import src.settings as s; print('DEMARRE')"
HASARD = secrets.SystemRandom()


def mot(longueur):
    """Valeur aléatoire à caractères distincts, sans séparateur : jamais de mot factice entier ni de répétition (déterministe)."""
    return "".join(HASARD.sample(string.ascii_letters + string.digits, longueur))


def demarrer(**variables):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "DJANGO_DEBUG": "false",
           "DJANGO_SECRET_KEY": mot(55), "DJANGO_ALLOWED_HOSTS": "exemple.test",
           "DJANGO_SQLITE_PATH": "/srv/donnees/base.sqlite3"}
    env.update(variables)
    env = {k: v for k, v in env.items() if v is not None}
    return subprocess.run([sys.executable, "-c", LIRE], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell


class DemarrageProductionTests(unittest.TestCase):
    def verifier_refus(self, done, fragment, valeur=None):
        self.assertNotEqual(done.returncode, 0, "le démarrage aurait dû échouer (fail secure)")
        self.assertIn(fragment, done.stderr)
        if valeur:
            self.assertNotIn(valeur, done.stderr + done.stdout, "le message ne doit jamais reproduire la valeur")

    def test_a_random_key_a_host_and_a_database_start_fine(self):
        self.assertIn("DEMARRE", demarrer().stdout)

    def test_a_missing_secret_key_stops_the_start(self):
        self.verifier_refus(demarrer(DJANGO_SECRET_KEY=None), "DJANGO_SECRET_KEY")

    def test_example_values_of_the_secret_key_are_refused(self):
        for exemple in ("CHANGER-cette-valeur-" + mot(30), "django-insecure-" + mot(40),
                        "votre-cle-secrete-ici-" + mot(30), "example-secret-key-" + mot(30)):
            with self.subTest(exemple=exemple[:12]):
                self.verifier_refus(demarrer(DJANGO_SECRET_KEY=exemple), "DJANGO_SECRET_KEY", exemple)

    def test_a_short_or_repetitive_secret_key_is_refused(self):
        for faible in (secrets.token_urlsafe(3), "x" * 60, "ab" * 30, secrets.token_urlsafe(10)):
            with self.subTest(longueur=len(faible)):
                self.verifier_refus(demarrer(DJANGO_SECRET_KEY=faible), "DJANGO_SECRET_KEY", faible)

    def test_missing_allowed_hosts_stop_the_start(self):
        self.verifier_refus(demarrer(DJANGO_ALLOWED_HOSTS=None), "DJANGO_ALLOWED_HOSTS")
        self.verifier_refus(demarrer(DJANGO_ALLOWED_HOSTS=" , "), "DJANGO_ALLOWED_HOSTS")

    def test_wildcard_allowed_hosts_are_refused(self):
        for joker in ("*", "exemple.test,*"):
            with self.subTest(joker=joker):
                self.verifier_refus(demarrer(DJANGO_ALLOWED_HOSTS=joker), "DJANGO_ALLOWED_HOSTS")

    def test_a_missing_database_choice_stops_the_start(self):
        """Sans choix explicite, la production retomberait en silence sur un fichier SQLite local du conteneur."""
        self.verifier_refus(demarrer(DJANGO_SQLITE_PATH=None), "base de données")

    def test_example_database_password_is_refused_without_echoing_the_url(self):
        url = "postgresql://abad:CHANGER-le-mot-de-passe@db.interne:5432/abad"
        self.verifier_refus(demarrer(DJANGO_SQLITE_PATH=None, DJANGO_DATABASE_URL=url), "DJANGO_DATABASE_URL", "CHANGER-le-mot-de-passe")

    def test_development_mode_keeps_working_without_any_of_them(self):
        done = demarrer(DJANGO_DEBUG="true", DJANGO_SECRET_KEY=None, DJANGO_ALLOWED_HOSTS=None, DJANGO_SQLITE_PATH=None)
        self.assertIn("DEMARRE", done.stdout, done.stderr[-300:])

    def test_a_repetitive_key_is_refused_for_its_repetition_not_as_an_example(self):
        done = demarrer(DJANGO_SECRET_KEY="x" * 60)
        self.verifier_refus(done, "trop peu de caractères distincts")
        self.assertNotIn("exemple", done.stderr.splitlines()[-1])

    def test_a_valid_postgresql_url_starts_fine(self):
        url = f"postgresql://exemple_utilisateur:{mot(20)}@db.interne:5432/votre_base"
        self.assertIn("DEMARRE", demarrer(DJANGO_SQLITE_PATH=None, DJANGO_DATABASE_URL=url).stdout)

    def test_invalid_allowed_hosts_stop_the_start(self):
        for invalide in (".com", "*.exemple.fr", "https://exemple.fr", "exemple.fr:8000"):
            with self.subTest(hote=invalide):
                self.verifier_refus(demarrer(DJANGO_ALLOWED_HOSTS=invalide), "DJANGO_ALLOWED_HOSTS")
        self.assertIn("DEMARRE", demarrer(DJANGO_ALLOWED_HOSTS=".exemple.fr").stdout)

    def test_the_key_leaked_in_the_git_history_stops_the_start(self):
        try:
            source = subprocess.run(["git", "show", "f394eb6:src/settings.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout  # noqa: S603, S607
        except (subprocess.CalledProcessError, FileNotFoundError):
            self.skipTest("historique Git absent (clone superficiel)")
        ligne = next((ligne for ligne in source.splitlines() if ligne.startswith("SECRET_KEY")), "")
        valeur = ligne.split("=", 1)[1].strip().strip("'\"") if "=" in ligne else ""
        if len(valeur) < 30:
            self.skipTest("clé historique introuvable")
        done = demarrer(DJANGO_SECRET_KEY=valeur)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("divulguée", done.stderr)
        self.assertFalse(valeur in done.stderr + done.stdout, "la valeur ne doit jamais être reproduite")
