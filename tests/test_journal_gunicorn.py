"""SEC-06 : le journal d'accès gunicorn ne doit pas contenir les jetons portés par le chemin."""
import sys
import unittest
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

from gunicorn.config import Config

from src import journal_gunicorn
from src.journal_gunicorn import MASQUE, masquer_chemin

ROOT = Path(__file__).resolve().parent.parent
JETON = "Zx9-fictif_AbCdEf0123456789"  # généré pour les tests, n'ouvre rien
UID = "MTIz"

CAS_MASQUES = {
    "invitation": ("/invitation/%s/" % JETON, "/invitation/%s/" % MASQUE),
    "portail": ("/portail/%s/" % JETON, "/portail/%s/" % MASQUE),
    "portail_document": ("/portail/%s/documents/42/" % JETON, "/portail/%s/documents/42/" % MASQUE),
    "reinitialisation": (
        "/reinitialiser-mot-de-passe/%s/%s/" % (UID, JETON),
        "/reinitialiser-mot-de-passe/%s/%s/" % (MASQUE, MASQUE),
    ),
    "reinitialisation_apres_redirection": (
        "/reinitialiser-mot-de-passe/%s/set-password/" % UID,
        "/reinitialiser-mot-de-passe/%s/%s/" % (MASQUE, MASQUE),
    ),
    "rejoindre_organisation": (
        "/compte/organisation/rejoindre/%s/" % JETON,
        "/compte/organisation/rejoindre/%s/" % MASQUE,
    ),
}

CHEMINS_INTACTS = (
    "/", "/connexion/", "/static/css/app.css", "/static/portail/%s.js" % JETON, "/media/x.png",
    "/reinitialiser-mot-de-passe/fait/", "/reinitialiser-mot-de-passe/", "/portail/", "/invitation/",
    "/baux/12/acces/", "/paiements/stripe/notification/", "/identites/google/retour",
    "/XXL-IMMO/taches/2f1c0f0e-1111-4222-8333-444455556666/accepter/",
)


class MasquerCheminTests(unittest.TestCase):
    def test_each_sensitive_route_family_is_masked(self):
        for nom, (entree, attendu) in CAS_MASQUES.items():
            with self.subTest(nom):
                resultat = masquer_chemin(entree)
                self.assertEqual(resultat, attendu)
                self.assertNotIn(JETON, resultat)

    def test_ordinary_and_static_paths_are_left_intact(self):
        for chemin in CHEMINS_INTACTS:
            with self.subTest(chemin):
                self.assertEqual(masquer_chemin(chemin), chemin)

    def test_empty_or_unexpected_values_do_not_raise(self):
        for valeur in ("", None, 12, b"/portail/x/", "//", "/portail//", "/invitation/%s" % JETON, "\x00/portail/a/"):
            with self.subTest(valeur=valeur):
                self.assertIsInstance(masquer_chemin(valeur), str)

    def test_a_token_without_trailing_slash_is_masked_too(self):
        self.assertNotIn(JETON, masquer_chemin("/invitation/%s" % JETON))

    def test_the_module_does_not_import_django(self):
        sortie = __import__("subprocess").run(
            [sys.executable, "-I", "-c", "import sys; sys.path.insert(0, %r); import src.journal_gunicorn; "
             "sys.exit(any(m == 'django' or m.startswith('django.') for m in sys.modules))" % str(ROOT)],
            capture_output=True, text=True,
        )
        self.assertEqual(sortie.returncode, 0, sortie.stderr)


class LoggerTests(unittest.TestCase):
    def _atomes(self, chemin, requete="GET"):
        journal = journal_gunicorn.Logger(Config())
        environ = {
            "REMOTE_ADDR": "127.0.0.1", "REQUEST_METHOD": requete, "PATH_INFO": chemin,
            "RAW_URI": chemin + "?x=1", "SERVER_PROTOCOL": "HTTP/1.1", "QUERY_STRING": "x=1",
        }
        reponse = SimpleNamespace(status="200 OK", sent=10, headers=[])
        return journal.atoms(reponse, SimpleNamespace(headers=[]), environ, timedelta(milliseconds=5))

    def test_the_path_atoms_are_masked(self):
        atomes = self._atomes("/portail/%s/" % JETON)
        self.assertEqual(atomes["U"], "/portail/%s/" % MASQUE)
        self.assertNotIn(JETON, atomes["r"])

    def test_the_format_line_never_contains_the_token(self):
        atomes = self._atomes("/invitation/%s/" % JETON)
        ligne = "%(h)s %(t)s %(m)s %(U)s %(s)s %(b)s %(L)s" % atomes
        self.assertNotIn(JETON, ligne)
        self.assertIn("/invitation/%s/" % MASQUE, ligne)

    def test_an_ordinary_path_is_unchanged(self):
        self.assertEqual(self._atomes("/static/a.css")["U"], "/static/a.css")

    def test_a_missing_path_info_does_not_break_the_log(self):
        journal = journal_gunicorn.Logger(Config())
        environ = {"REQUEST_METHOD": "GET", "RAW_URI": "/", "SERVER_PROTOCOL": "HTTP/1.1"}
        reponse = SimpleNamespace(status="200 OK", sent=0, headers=[])
        atomes = journal.atoms(reponse, SimpleNamespace(headers=[]), environ, timedelta(0))
        self.assertIsInstance(atomes["U"], str)


class LigneDeCommandeTests(unittest.TestCase):
    CLASSE = "--logger-class src.journal_gunicorn.Logger"

    def test_the_dockerfile_uses_the_logger_class(self):
        texte = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn('"--logger-class", "src.journal_gunicorn.Logger"', texte)

    def test_the_procfile_uses_the_logger_class(self):
        self.assertIn(self.CLASSE, (ROOT / "Procfile").read_text(encoding="utf-8"))

    def test_the_access_format_is_unchanged(self):
        format_acces = "%(h)s %(t)s %(m)s %(U)s %(s)s %(b)s %(L)s"
        self.assertIn(format_acces, (ROOT / "Dockerfile").read_text(encoding="utf-8"))
        self.assertIn(format_acces, (ROOT / "Procfile").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
