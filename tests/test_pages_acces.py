"""Habillage des pages d'accès (connexion, choix du type de compte, formulaires d'inscription) repris de l'ancienne version.

Ces tests protègent la structure (bandeau, sections, champs, liens), pas les couleurs : celles-ci se jugent à l'image.
"""
from django.test import TestCase, override_settings
from django.urls import reverse

TYPES = ("accounts_register_particulier", "accounts_register_pro", "accounts_register_entrep")
CHAMPS_COMMUNS = ('name="email"', 'name="password"', 'name="password2"')


@override_settings(PUBLIC_SIGNUP=True)
class PagesAccesOuvertesTests(TestCase):
    def test_every_access_page_has_the_green_bar_and_the_rounded_footer(self):
        for nom in ("accounts_login", "accounts_register_index", *TYPES):
            with self.subTest(page=nom):
                page = self.client.get(reverse(nom))
                self.assertContains(page, 'class="xi-barre"')
                self.assertContains(page, 'class="xi-pied"')
                self.assertContains(page, "XXL WEB TECHNOLOGY")

    def test_the_bar_links_to_login_and_to_registration_when_signup_is_open(self):
        page = self.client.get(reverse("accounts_login"))
        self.assertContains(page, f'href="{reverse("accounts_register_index")}">Enregistrement</a>')

    def test_the_type_choice_lists_the_three_account_types_with_a_link_each(self):
        page = self.client.get(reverse("accounts_register_index"))
        for nom, libelle in zip(TYPES, ("Particulier", "Professionnel", "Entreprise")):
            with self.subTest(type=libelle):
                self.assertContains(page, f">{libelle}</h2>")
                self.assertContains(page, f'href="{reverse(nom)}"')
        self.assertContains(page, "étape 01")

    def test_the_detail_buttons_keep_the_ids_used_by_the_modal_script(self):
        page = self.client.get(reverse("accounts_register_index"))
        for identifiant in ("modal-particulier", "modal-pro", "modal-entrep"):
            self.assertContains(page, f'id="{identifiant}"')

    def test_the_login_form_keeps_its_fields_action_and_links(self):
        page = self.client.get(reverse("accounts_login"))
        self.assertContains(page, f'action="{reverse("accounts_login")}"')
        self.assertContains(page, "Se connecter")
        self.assertContains(page, reverse("password_reset"))
        self.assertContains(page, "Pas encore de compte ?")
        self.assertContains(page, "xi-requis")

    def test_each_registration_form_opens_on_the_connection_identifiers_then_has_the_other_sections(self):
        for nom in TYPES:
            with self.subTest(formulaire=nom):
                page = self.client.get(reverse(nom))
                texte = page.content.decode()
                self.assertContains(page, "étape 02")
                self.assertIn("Identifiants de connexion", texte)
                self.assertIn("Informations supplémentaires", texte)
                self.assertLess(texte.index("Identifiants de connexion"), texte.index("Informations supplémentaires"))
                for champ in CHAMPS_COMMUNS:
                    self.assertContains(page, champ)
                self.assertContains(page, 'name="actived"')

    def test_only_the_individual_form_asks_for_first_and_last_name_because_the_other_forms_have_no_such_fields(self):
        self.assertContains(self.client.get(reverse("accounts_register_particulier")), 'name="prenom"')
        for nom in ("accounts_register_pro", "accounts_register_entrep"):
            self.assertNotContains(self.client.get(reverse(nom)), 'name="prenom"')

    def test_every_label_points_to_its_own_field(self):
        for nom in TYPES:
            for champ in ("email", "password", "password2"):
                with self.subTest(formulaire=nom, champ=champ):
                    page = self.client.get(reverse(nom))
                    self.assertContains(page, f'<label for="id_{champ}">')
                    self.assertContains(page, f'id="id_{champ}"')

    def test_the_pro_and_company_forms_do_not_show_a_first_name_or_last_name_label(self):
        for nom in ("accounts_register_pro", "accounts_register_entrep"):
            with self.subTest(formulaire=nom):
                page = self.client.get(reverse(nom))
                self.assertNotContains(page, "Prénom")
                self.assertNotContains(page, 'placeholder="Votre nom"')
                self.assertNotContains(page, '<label for=""')
                self.assertNotContains(page, '<label for="id_prenom"')

    def test_professional_and_company_forms_have_their_own_section(self):
        self.assertContains(self.client.get(reverse("accounts_register_pro")), "Informations professionnelles")
        self.assertContains(self.client.get(reverse("accounts_register_entrep")), "Informations entreprise")

    def test_a_refused_submission_reopens_every_section_so_the_errors_are_visible(self):
        page = self.client.post(reverse("accounts_register_pro"), {})
        texte = page.content.decode()
        self.assertGreaterEqual(texte.count("<details class=\"xi-section\" open>"), 3)

    def test_the_form_still_posts_to_its_own_route_with_a_csrf_token(self):
        for nom in TYPES:
            with self.subTest(formulaire=nom):
                page = self.client.get(reverse(nom))
                self.assertContains(page, f'action="{reverse(nom)}"')
                self.assertContains(page, "csrfmiddlewaretoken")


@override_settings(PUBLIC_SIGNUP=False)
class PagesAccesFermeesTests(TestCase):
    def test_the_bar_does_not_offer_registration_when_signup_is_closed(self):
        page = self.client.get(reverse("accounts_login"))
        self.assertNotContains(page, ">Enregistrement</a>")
        self.assertNotContains(page, "Pas encore de compte ?")
