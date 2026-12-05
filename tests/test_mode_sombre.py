"""Phase E, lot E1 : le mode sombre ne passe que par les jetons ; les gabarits de l'application ne portent aucune couleur en ligne."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from core.models import Membre, Organisation, Role

GABARITS = Path(settings.BASE_DIR) / "templates"
COULEUR_EN_LIGNE = re.compile(r'style="[^"]*(#[0-9a-fA-F]{3,8}\b|rgba?\()')


class GabaritsDeBaseTests(SimpleTestCase):
    def test_the_two_base_templates_declare_both_colour_schemes(self):
        for nom in ("base_app.html", "base_erreur.html"):
            with self.subTest(nom):
                self.assertIn('<meta name="color-scheme" content="light dark">', (GABARITS / nom).read_text())

    def test_the_base_templates_carry_no_inline_colour(self):
        for nom in ("base_app.html", "base_erreur.html"):
            with self.subTest(nom):
                self.assertEqual(COULEUR_EN_LIGNE.findall((GABARITS / nom).read_text()), [])


class BandeauDeDemonstrationTests(TestCase):
    def test_the_demo_banner_is_styled_by_tokens_not_by_an_inline_style(self):
        user = User.objects.create_user("demo", "demo@x.fr", "x")
        Membre.objects.filter(user=user).update(organisation=Organisation.objects.create(nom="A"), role=Role.GERANT)
        self.client.force_login(user)
        with override_settings(DEMO_MODE=True):
            html = self.client.get(reverse("index_annones")).content.decode()
        self.assertIn('<p class="bandeau-demo" role="status">', html)
        self.assertNotIn("fff3cd", html.lower())
