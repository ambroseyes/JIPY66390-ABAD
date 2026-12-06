"""Les liens vers les réseaux sociaux du pied de page des pages d'accès pointaient vers les pages d'accueil génériques des sites (facebook.com…),
pas vers un profil de l'entreprise. Ils sont désormais fournis par l'environnement (adresses réelles) et absents tant qu'ils ne le sont pas."""
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from core.reseaux_sociaux import liens_depuis_environnement

FACEBOOK = "https://www.facebook.com/xxl-immo"


class LecteurTests(SimpleTestCase):
    def test_nothing_is_offered_when_nothing_is_configured(self):
        self.assertEqual(liens_depuis_environnement({}), ())
        self.assertEqual(liens_depuis_environnement({"SOCIAL_FACEBOOK_URL": ""}), ())

    def test_a_configured_https_profile_is_offered_with_its_label_in_a_fixed_order(self):
        environnement = {"SOCIAL_INSTAGRAM_URL": "https://www.instagram.com/xxl", "SOCIAL_FACEBOOK_URL": FACEBOOK}
        self.assertEqual(liens_depuis_environnement(environnement), (("Facebook", FACEBOOK), ("Instagram", "https://www.instagram.com/xxl")))

    def test_surrounding_spaces_are_ignored(self):
        self.assertEqual(liens_depuis_environnement({"SOCIAL_LINKEDIN_URL": f"  {FACEBOOK}  "}), (("LinkedIn", FACEBOOK),))

    def test_anything_that_is_not_a_plain_https_address_is_refused(self):
        refusees = ["http://www.facebook.com/x", "javascript:alert(1)", "data:text/html,x", "//www.facebook.com/x", "https://", "https:///x",
                    "https://user:pass@www.facebook.com/x", "https://www.facebook.com/x y", "ftp://x.fr/y", "facebook.com/x", "https://" + "a" * 400 + ".fr"]
        for valeur in refusees:
            with self.subTest(valeur[:40]):
                self.assertEqual(liens_depuis_environnement({"SOCIAL_FACEBOOK_URL": valeur}), ())

    def test_an_invalid_value_does_not_hide_the_valid_ones(self):
        environnement = {"SOCIAL_FACEBOOK_URL": "javascript:alert(1)", "SOCIAL_TWITTER_URL": "https://x.com/xxl"}
        self.assertEqual(liens_depuis_environnement(environnement), (("Twitter", "https://x.com/xxl"),))


class PiedDePageTests(TestCase):
    def pied(self):
        return self.client.get(reverse("accounts_login")).content.decode()

    def test_by_default_the_footer_has_no_social_link_and_no_third_party_address(self):
        html = self.pied()
        self.assertNotIn("link-icon", html)
        self.assertNotIn("facebook.com", html)
        self.assertNotIn("acces-pied__reseaux", html)

    @override_settings(RESEAUX_SOCIAUX=(("Facebook", FACEBOOK), ("LinkedIn", "https://www.linkedin.com/company/xxl")))
    def test_configured_profiles_are_offered_as_external_links_that_do_not_leak_the_referrer(self):
        html = self.pied()
        self.assertIn(f'href="{FACEBOOK}"', html)
        self.assertIn("LinkedIn", html)
        self.assertEqual(html.count('rel="noopener noreferrer"'), 2)
        self.assertNotIn("instagram", html.lower())

    @override_settings(RESEAUX_SOCIAUX=(("Facebook", 'https://www.facebook.com/x"onmouseover="alert(1)'),))
    def test_a_configured_value_is_escaped_in_the_page(self):
        self.assertNotIn('"onmouseover="alert(1)', self.pied())
