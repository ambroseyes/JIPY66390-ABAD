"""Lot L8 : plus aucune enveloppe de formulaire ni page de confirmation faite à la main. Un seul composant d'enveloppe, une seule confirmation."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

RACINE = Path(settings.BASE_DIR)
IGNORES = ("/.venv/", "/staticfiles/", "/reports/", "XXL-LOCKIMMO_UI_Premium_V2", "/composants/")


def gabarits():
    return [p for p in RACINE.rglob("*.html") if not any(i in p.as_posix() for i in IGNORES)]


class EnveloppesTests(SimpleTestCase):
    def test_no_template_builds_its_own_error_banner(self):
        restes = [p.relative_to(RACINE).as_posix() for p in gabarits() if "Le formulaire contient des erreurs" in p.read_text()]
        self.assertEqual(restes, [], "l'alerte d'erreurs vient de composants/resume_erreurs.html")

    def test_every_application_form_goes_through_the_shared_shell_or_the_error_summary(self):
        manuels = []
        for p in gabarits():
            s = p.read_text()
            if re.search(r'<form[^>]*class="formulaire"', s) and "composants/formulaire.html" not in s and "resume_erreurs.html" not in s \
                    and "base_acces.html" not in s:
                manuels.append(p.relative_to(RACINE).as_posix())
        self.assertEqual(manuels, [])

    def test_the_three_confirmation_pages_share_one_component(self):
        for chemin in ("templates/confirmer_suppression.html", "md_GED/templates/md_GD/confirmer.html", "md_reg/templates/md_registre/confirmer.html"):
            with self.subTest(chemin):
                source = (RACINE / chemin).read_text()
                self.assertIn('composants/confirmation.html', source)
                self.assertNotIn("<form", source)
