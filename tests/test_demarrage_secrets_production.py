"""SEC-03 : en production, le démarrage échoue si une configuration de sécurité obligatoire manque ou garde une valeur d'exemple.

Chaque cas s'exécute dans un interpréteur séparé, environnement entièrement contrôlé. Aucune valeur de secret n'est
écrite ici : les clés sont tirées au hasard à chaque exécution, les valeurs « d'exemple » sont des repères publics.
"""
import os
import secrets
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIRE = "import src.settings as s; print('DEMARRE')"


def demarrer(**variables):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "DJANGO_DEBUG": "false",
           "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_ALLOWED_HOSTS": "exemple.test",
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
        for exemple in ("CHANGER-cette-valeur-" + "a1" * 20, "django-insecure-" + secrets.token_urlsafe(40),
                        "changeme" * 8, "votre-cle-secrete-ici-" + "z" * 30, "example-secret-key-" + "q" * 30):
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
