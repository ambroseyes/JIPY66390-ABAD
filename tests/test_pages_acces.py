"""Pages d'accès (connexion, choix du type de compte, formulaires d'inscription) sur la coque Sérénité des visiteurs (lot L3).

Ces tests protègent la structure (barre, sections, champs, liens, intitulés), pas les couleurs : celles-ci se jugent à l'image.
"""
import re

from django.test import TestCase, override_settings
from django.urls import reverse
from tests.juridique import cgu_publiee, donnees_acceptation

TYPES = ("accounts_register_particulier", "accounts_register_pro", "accounts_register_entrep")
CHAMPS_COMMUNS = ('name="email"', 'name="password"', 'name="password2"')


RESEAUX_DE_TEST = tuple((nom, f"https://www.{nom.lower()}.com/xxl-immo") for nom in ("Facebook", "Twitter", "LinkedIn", "Instagram"))


@override_settings(PUBLIC_SIGNUP=True)
class PagesAccesOuvertesTests(TestCase):
    def setUp(self):
        cgu_publiee()                       # sans CGU publiée, l'inscription est fermée

    def test_every_access_page_has_the_bar_the_footer_and_the_company_name(self):
        for nom in ("accounts_login", "accounts_register_index", *TYPES):
            with self.subTest(page=nom):
                page = self.client.get(reverse(nom))
                self.assertContains(page, 'class="acces-barre"')
                self.assertContains(page, '<footer class="pied-institutionnel">')
                self.assertContains(page, "XXL WEB TECHNOLOGY")

    def test_the_bar_links_to_login_and_to_registration_when_signup_is_open(self):
        page = self.client.get(reverse("accounts_login"))
        self.assertContains(page, f'<a class="lien-seul" href="{reverse("accounts_login")}">Connexion</a>')
        self.assertContains(page, f'<a class="lien-seul" href="{reverse("accounts_register_index")}">Créer un compte</a>')

    def test_the_type_choice_lists_the_three_account_types_with_a_link_each(self):
        page = self.client.get(reverse("accounts_register_index"))
        for nom, libelle in zip(TYPES, ("Particulier", "Professionnel", "Entreprise")):
            with self.subTest(type=libelle):
                self.assertContains(page, f">{libelle}</h2>")
                self.assertContains(page, f'href="{reverse(nom)}"')
        self.assertContains(page, "Étape 1 sur 2")
        self.assertContains(page, "<h1>Choisissez votre type de compte</h1>")

    def test_each_detail_button_names_the_dialog_it_opens_and_its_own_account_type(self):
        page = self.client.get(reverse("accounts_register_index"))
        for libelle in ("particulier", "professionnel", "entreprise"):
            self.assertContains(page, f'aria-label="Détails du compte {libelle}"')
        self.assertContains(page, 'aria-haspopup="dialog" aria-controls="modal-footer"', count=3)

    @override_settings(RESEAUX_SOCIAUX=RESEAUX_DE_TEST)         # les profils viennent de l'environnement : on en configure quatre
    def test_the_social_links_of_the_footer_use_https_and_have_a_name(self):
        page = self.client.get(reverse("accounts_login")).content.decode()
        liens = re.findall(r'<a class="link-icon[^"]*" href="([^"]+)" aria-label="([^"]+)"', page)
        self.assertEqual(len(liens), 4)
        for url, nom in liens:
            self.assertTrue(url.startswith("https://"), url)
            self.assertTrue(nom.strip())

    def test_the_detail_buttons_keep_the_ids_used_by_the_modal_script(self):
        page = self.client.get(reverse("accounts_register_index"))
        for identifiant in ("modal-particulier", "modal-pro", "modal-entrep"):
            self.assertContains(page, f'id="{identifiant}"')

    def test_the_login_form_keeps_its_fields_action_and_links(self):
        page = self.client.get(reverse("accounts_login"))
        self.assertContains(page, f'action="{reverse("accounts_login")}"')
        self.assertContains(page, 'name="email"')
        self.assertContains(page, 'name="password"')
        self.assertContains(page, "Se connecter")
        self.assertContains(page, reverse("password_reset"))
        self.assertContains(page, "Pas encore de compte ?")
        self.assertContains(page, "(obligatoire)")
        self.assertContains(page, "<h1>Connectez-vous à votre espace</h1>")

    def test_each_registration_form_opens_on_the_connection_identifiers_then_has_the_other_sections(self):
        for nom in TYPES:
            with self.subTest(formulaire=nom):
                page = self.client.get(reverse(nom))
                texte = page.content.decode()
                self.assertContains(page, "Étape 2 sur 2")
                self.assertIn("Identifiants de connexion", texte)
                self.assertIn("Informations supplémentaires", texte)
                self.assertLess(texte.index("Identifiants de connexion"), texte.index("Informations supplémentaires"))
                for champ in CHAMPS_COMMUNS:
                    self.assertContains(page, champ)
                self.assertNotContains(page, 'name="actived"')   # la seule case est l'acceptation des CGU

    def test_only_the_individual_form_has_first_and_last_name_fields(self):
        particulier = self.client.get(reverse("accounts_register_particulier"))
        self.assertContains(particulier, 'name="prenom"')
        self.assertContains(particulier, 'name="nom"')
        for nom in ("accounts_register_pro", "accounts_register_entrep"):
            page = self.client.get(reverse(nom))
            self.assertNotContains(page, 'name="prenom"')
            self.assertNotContains(page, 'name="nom"')

    def test_the_labels_of_the_common_fields_point_to_their_inputs(self):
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

    def test_a_refused_submission_lists_every_error_with_a_link_to_its_field_and_keeps_every_section_visible(self):
        page = self.client.post(reverse("accounts_register_pro"), {})
        texte = page.content.decode()
        self.assertIn('role="alert"', texte)
        self.assertIn('data-resume-erreurs', texte)
        self.assertIn('<a href="#id_email">', texte)
        self.assertEqual(texte.count('class="section-form__titre"'), 3)       # aucune section repliée : toutes les erreurs sont visibles

    def test_the_form_still_posts_to_its_own_route_with_a_csrf_token(self):
        for nom in TYPES:
            with self.subTest(formulaire=nom):
                page = self.client.get(reverse(nom))
                self.assertContains(page, f'action="{reverse(nom)}"')
                self.assertRegex(page.content.decode(), r'(?i)<form[^>]*method="post"')
                self.assertContains(page, "csrfmiddlewaretoken")


@override_settings(PUBLIC_SIGNUP=False)
class PagesAccesFermeesTests(TestCase):
    def test_the_bar_does_not_offer_registration_when_signup_is_closed(self):
        page = self.client.get(reverse("accounts_login"))
        self.assertNotContains(page, ">Enregistrement</a>")
        self.assertNotContains(page, "Pas encore de compte ?")
