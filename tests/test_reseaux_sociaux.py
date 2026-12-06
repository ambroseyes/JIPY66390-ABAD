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
        self.assertEqual(liens_depuis_environnement({"SOCIAL_FACEBOOK_URL": f"  {FACEBOOK}  "}), (("Facebook", FACEBOOK),))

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
        self.assertNotIn("pied-institutionnel__reseaux", html)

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


class HotesExactsTests(SimpleTestCase):
    """Lot L5 : l'adresse d'un profil doit mener chez le réseau annoncé (une valeur d'environnement mal collée ne devient pas un lien trompeur)."""

    def test_the_five_networks_are_offered_in_a_fixed_order(self):
        environnement = {"SOCIAL_YOUTUBE_URL": "https://www.youtube.com/@xxl", "SOCIAL_FACEBOOK_URL": FACEBOOK, "SOCIAL_TWITTER_URL": "https://x.com/xxl",
                         "SOCIAL_LINKEDIN_URL": "https://www.linkedin.com/company/xxl", "SOCIAL_INSTAGRAM_URL": "https://www.instagram.com/xxl"}
        self.assertEqual([libelle for libelle, _ in liens_depuis_environnement(environnement)], ["Facebook", "Twitter", "LinkedIn", "Instagram", "YouTube"])

    def test_an_address_of_another_host_than_the_network_is_refused(self):
        refusees = {"SOCIAL_FACEBOOK_URL": ["https://www.youtube.com/x", "https://facebook.com.evil.fr/x", "https://evilfacebook.com/x", "https://exemple.fr/xxl",
                                            "https://www.facebook.com:8443/x", "https://m.facebook.com/x"],
                    "SOCIAL_YOUTUBE_URL": [FACEBOOK], "SOCIAL_TWITTER_URL": ["https://www.facebook.com/x"]}
        for variable, valeurs in refusees.items():
            for valeur in valeurs:
                with self.subTest(variable=variable, valeur=valeur):
                    self.assertEqual(liens_depuis_environnement({variable: valeur}), ())

    def test_the_host_case_does_not_matter_and_both_twitter_hosts_work(self):
        self.assertEqual(liens_depuis_environnement({"SOCIAL_FACEBOOK_URL": "https://WWW.Facebook.com/xxl"}), (("Facebook", "https://WWW.Facebook.com/xxl"),))
        for adresse in ("https://twitter.com/xxl", "https://x.com/xxl"):
            with self.subTest(adresse):
                self.assertEqual(liens_depuis_environnement({"SOCIAL_TWITTER_URL": adresse}), (("Twitter", adresse),))


@override_settings(RESEAUX_SOCIAUX=(("Facebook", FACEBOOK),))
class PiedDeLApplicationTests(TestCase):
    def test_the_signed_in_application_shows_the_same_institutional_footer(self):
        from django.contrib.auth.models import User
        from core.models import Membre, Role
        from tests.juridique import cgu_publiee
        cgu_publiee()
        user = User.objects.create_user("pied", "pied@example.com", "x")
        Membre.objects.filter(user=user).update(role=Role.GERANT)
        self.client.force_login(user)
        html = self.client.get(reverse("index_annones")).content.decode()
        pied = html[html.index('<footer class="pied-institutionnel">'):html.index("</footer>", html.index("pied-institutionnel"))]
        self.assertIn("XXL WEB TECHNOLOGY", pied)
        self.assertIn(f'href="{reverse("conditions_generales")}"', pied)
        self.assertIn(f'href="{FACEBOOK}"', pied)
        self.assertIn('aria-label="Informations légales"', pied)


class CoutDuPiedTests(TestCase):
    def test_the_legal_links_of_the_footer_cost_a_single_query_whatever_the_number_of_documents(self):
        from django.test import RequestFactory
        from core.juridique import PAGES, pages_disponibles
        from core.models import DocumentJuridique
        for page in PAGES:
            DocumentJuridique.objects.create(type=page.type, version="1.0", langue="fr", titre=page.libelle, contenu="## Objet\n\nTexte.\n").publier()
        with self.assertNumQueries(1):
            disponibles = pages_disponibles(RequestFactory().get("/"))
        self.assertEqual(len(disponibles), len(PAGES))
