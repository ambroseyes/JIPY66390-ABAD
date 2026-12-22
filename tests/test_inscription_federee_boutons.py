"""Les pages d'inscription par type proposent « Continuer avec … » pour les seuls fournisseurs configurés, en transmettant le type choisi."""
from contextlib import ExitStack
from urllib.parse import parse_qs, urlsplit

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from tests.juridique import cgu_publiee
from tests.support_identites import environnement

PAGES = (("accounts_register_particulier", "personnel"), ("accounts_register_pro", "professionnel"), ("accounts_register_entrep", "entreprise"))
CODES = ("google", "microsoft", "apple")


class BoutonsInscriptionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(override_settings(PUBLIC_SIGNUP=True))
        cgu_publiee()

    def liens(self, html):
        return [ligne for code in CODES for ligne in [reverse("identites_connexion", args=[code])] if ligne in html]

    def test_each_registration_page_offers_the_three_providers_carrying_its_account_type(self):
        self.stack.enter_context(environnement())
        for nom, type_attendu in PAGES:
            with self.subTest(nom):
                html = self.client.get(reverse(nom)).content.decode()
                self.assertEqual(len(self.liens(html)), 3)
                for code in CODES:
                    chemin = reverse("identites_connexion", args=[code])
                    debut = html.index(f'href="{chemin}?')
                    lien = html[debut + 6:html.index('"', debut + 6)].replace("&amp;", "&")
                    self.assertEqual(parse_qs(urlsplit(lien).query).get("type"), [type_attendu])

    def test_a_provider_that_is_not_configured_shows_no_button(self):
        self.stack.enter_context(environnement(IDENTITES_GOOGLE_CLIENT_ID="", IDENTITES_MICROSOFT_CLIENT_ID="", IDENTITES_APPLE_CLIENT_ID=""))
        for nom, _type in PAGES:
            with self.subTest(nom):
                html = self.client.get(reverse(nom)).content.decode()
                self.assertEqual(self.liens(html), [])
                self.assertNotIn("Continuer avec", html)

    def test_the_login_page_keeps_its_buttons_without_a_type(self):
        self.stack.enter_context(environnement())
        html = self.client.get(reverse("accounts_login")).content.decode()
        for code in CODES:
            chemin = reverse("identites_connexion", args=[code])
            self.assertIn(f'href="{chemin}"', html)
