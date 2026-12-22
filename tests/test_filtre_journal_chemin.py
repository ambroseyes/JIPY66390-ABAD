"""SEC-06 : le logger Django `django.request` ne doit pas écrire les jetons du chemin (« Not Found: /portail/<jeton>/ »)."""
import logging
import subprocess
import sys
from io import StringIO

from django.test import SimpleTestCase, override_settings

from src.masquage_chemin import FiltreChemin, MASQUE

JETON = "jeton-fictif-pour-le-test"


def _enregistrement(message, *args):
    return logging.LogRecord("django.request", logging.WARNING, __file__, 1, message, args, None)


class FiltreCheminTests(SimpleTestCase):
    def test_a_token_in_the_arguments_is_masked(self):
        enregistrement = _enregistrement("Not Found: %s", f"/portail/{JETON}/")
        FiltreChemin().filter(enregistrement)
        self.assertNotIn(JETON, enregistrement.getMessage())
        self.assertIn(MASQUE, enregistrement.getMessage())

    def test_a_token_in_a_preformatted_message_is_masked(self):
        enregistrement = _enregistrement(f"Not Found: /invitation/{JETON}/")
        FiltreChemin().filter(enregistrement)
        self.assertNotIn(JETON, enregistrement.getMessage())

    def test_the_two_reset_segments_are_masked(self):
        enregistrement = _enregistrement("Not Found: %s", f"/reinitialiser-mot-de-passe/abc/{JETON}/")
        FiltreChemin().filter(enregistrement)
        self.assertNotIn(JETON, enregistrement.getMessage())
        self.assertNotIn("abc", enregistrement.getMessage())

    def test_an_ordinary_message_and_non_text_arguments_are_untouched(self):
        enregistrement = _enregistrement("Not Found: %s (%d)", "/baux/12/", 404)
        self.assertTrue(FiltreChemin().filter(enregistrement))
        self.assertEqual(enregistrement.getMessage(), "Not Found: /baux/12/ (404)")

    def test_the_filter_never_drops_a_record(self):
        self.assertTrue(FiltreChemin().filter(_enregistrement("sans argument")))

    def test_a_real_not_found_never_reaches_the_log_with_its_token(self):
        flux = StringIO()
        gestionnaire = logging.StreamHandler(flux)
        gestionnaire.addFilter(FiltreChemin())
        journal = logging.getLogger("django.request")
        journal.addHandler(gestionnaire)
        try:
            self.client.get(f"/portail/{JETON}/")
        finally:
            journal.removeHandler(gestionnaire)
        self.assertNotIn(JETON, flux.getvalue())


class ChampsAdditionnelsTests(SimpleTestCase):
    """La ligne JSON de production écrit aussi `extra.request` (« <WSGIRequest: GET '/portail/<jeton>/'> ») : constaté sur la 148."""

    def test_a_request_object_with_a_token_in_its_representation_is_masked(self):
        class Requete:
            def __repr__(self):
                return f"<WSGIRequest: GET '/portail/{JETON}/'>"

        enregistrement = _enregistrement("Not Found: %s", "/portail/x/")
        enregistrement.request = Requete()
        enregistrement.status_code = 404
        FiltreChemin().filter(enregistrement)
        self.assertNotIn(JETON, str(enregistrement.request))
        self.assertEqual(enregistrement.status_code, 404)

    def test_a_text_extra_field_is_masked_and_the_json_line_carries_no_token(self):
        from core.journalisation import FormatJson
        enregistrement = _enregistrement("Not Found: %s", f"/invitation/{JETON}/")
        enregistrement.url = f"/invitation/{JETON}/"
        FiltreChemin().filter(enregistrement)
        self.assertNotIn(JETON, FormatJson().format(enregistrement))

    def test_an_ordinary_extra_field_is_left_as_it_was(self):
        enregistrement = _enregistrement("ok")
        enregistrement.duree = 0.5
        enregistrement.chemin = "/baux/12/"
        FiltreChemin().filter(enregistrement)
        self.assertEqual((enregistrement.duree, enregistrement.chemin), (0.5, "/baux/12/"))


class ConfigurationJournalTests(SimpleTestCase):
    def test_the_console_handler_carries_the_filter(self):
        from django.conf import settings
        self.assertIn("masquage_chemin", settings.LOGGING["handlers"]["console"]["filters"])

    def test_the_masking_module_imports_without_django_or_gunicorn(self):
        from django.conf import settings
        code = (f"import sys; sys.path.insert(0, {str(settings.BASE_DIR)!r}); import src.masquage_chemin; "
                "assert 'django' not in sys.modules; assert 'gunicorn' not in sys.modules")
        resultat = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
