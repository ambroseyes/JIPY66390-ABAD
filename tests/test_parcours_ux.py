"""UX du parcours d'inscription : choix du type, formulaires, messages (aucun changement de l'authentification elle-même)."""
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from tests.juridique import cgu_publiee, donnees_acceptation
from tests.test_inscription_parcours import MOT_DE_PASSE, PARCOURS, PARTICULIER

TYPES = {"accounts_register_particulier": "particulier", "accounts_register_pro": "professionnel", "accounts_register_entrep": "entreprise"}


class ChoixDuTypeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def setUp(self):
        self.page = self.client.get(reverse("accounts_register_index"))
        self.texte = self.page.content.decode()

    def test_each_type_has_a_title_a_description_usages_an_icon_and_one_clear_button(self):
        self.assertEqual(self.texte.count("Principaux usages"), 3)
        self.assertEqual(self.texte.count('class="types-compte__icone"'), 3)
        for icone in ("maison", "agence", "immeuble"):
            self.assertIn(f"sprite.svg#xxl-{icone}", self.texte)
        for nom, type_compte in TYPES.items():
            with self.subTest(type=type_compte):
                self.assertContains(self.page, f"Créer un compte {type_compte}</a>")
                self.assertEqual(self.texte.count(f'href="{reverse(nom)}"'), 1)

    def test_the_identifier_asked_at_signup_is_named_for_each_professional_type(self):
        self.assertContains(self.page, "numéro SIREN")
        self.assertContains(self.page, "numéro SIRET")
        self.assertContains(self.page, "Numéro SIREN, nom de l'établissement")
        self.assertContains(self.page, "Numéro SIRET, nom de l'entreprise")

    def test_the_page_states_that_the_type_does_not_gate_the_product_and_has_no_placeholder_text(self):
        self.assertContains(self.page, "donnent accès au même logiciel")
        self.assertNotIn("Lorem", self.texte)
        self.assertNotContains(self.page, "vendeurs")        # fonctionnalité non vérifiée dans le produit : jamais promise

    def test_every_usage_named_on_the_page_has_a_screen_that_exists(self):
        for nom in ("liste_biens", "liste_locataires", "liste_baux", "index_reg", "index_EXTRANET", "liste_echeances_conformite", "index_TRAVAUX",
                    "equipe_membres", "list_prets", "index_md_comptable", "graphe_qualite", "list_docGD", "liste_relances"):
            with self.subTest(route=nom):
                self.assertTrue(reverse(nom))

    def test_the_page_offers_the_way_back_to_login(self):
        self.assertContains(self.page, f'href="{reverse("accounts_login")}"')

    def test_each_button_leads_to_a_form_that_opens(self):
        for nom in TYPES:
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200)


class FormulairesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def setUp(self):
        cache.clear()      # le plafond d'envois d'inscription est partagé par le cache : pas de 429 hérité d'un autre test

    def test_the_chosen_type_stays_visible_with_a_link_to_change_it(self):
        for nom, type_compte in TYPES.items():
            with self.subTest(type=type_compte):
                page = self.client.get(reverse(nom))
                self.assertContains(page, f"<h1>Créez votre compte {type_compte}</h1>")
                self.assertContains(page, f"Type de compte choisi : <strong>{type_compte}</strong>")
                self.assertContains(page, f'href="{reverse("accounts_register_index")}">Changer de type de compte</a>', count=2)

    def test_fields_carry_context_help_and_the_right_mobile_keyboard(self):
        for nom in TYPES:
            with self.subTest(formulaire=nom):
                texte = self.client.get(reverse(nom)).content.decode()
                self.assertIn("identifiant de connexion et reçoit le lien d", texte)
                self.assertIn('inputmode="tel"', texte)
                self.assertIn('inputmode="numeric"', texte)
                self.assertIn('autocomplete="new-password"', texte)
                self.assertIn('autocapitalize="none"', texte)
                self.assertIn("Saisissez de nouveau le même mot de passe.", texte)

    def test_the_password_rules_are_written_under_the_field_and_the_strength_gauge_needs_a_script_to_show(self):
        texte = self.client.get(reverse("accounts_register_particulier")).content.decode()
        self.assertIn("au minimum 8 caractères", texte)        # règles réelles des validateurs, lisibles sans JavaScript
        self.assertIn("data-force-mdp hidden", texte)
        self.assertIn("js/mot-de-passe-force.js", texte)
        self.assertNotIn(' style="', texte)

    def test_a_duplicate_email_is_explained_next_to_the_field_with_login_and_recovery_links(self):
        donnees = {**PARTICULIER, **donnees_acceptation(self.cgu)}
        self.client.post(reverse("accounts_register_particulier"), donnees)
        autre = {**donnees, "email": "JEAN@exemple.test", "numero_tel1": "+33611111111", "numero_tel2": "+33622222222"}   # autre casse, autres numéros
        reponse = self.client.post(reverse("accounts_register_particulier"), autre)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertContains(reponse, "Cette adresse ne peut pas servir à créer un compte.")
        self.assertContains(reponse, "Cette adresse est déjà utilisée")
        self.assertContains(reponse, f'href="{reverse("accounts_login")}">connectez-vous</a>')
        self.assertContains(reponse, f'href="{reverse("password_reset")}">réinitialisez votre mot de passe</a>')
        self.assertContains(reponse, 'id="resume-erreurs"')

    def test_a_duplicate_email_is_refused_for_the_three_types(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                User.objects.filter(email=donnees["email"]).delete()
                User.objects.create_user(username=donnees["email"], email=donnees["email"], password=MOT_DE_PASSE)
                reponse = self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu)})
                self.assertEqual(reponse.status_code, 200)
                self.assertContains(reponse, "Cette adresse ne peut pas servir à créer un compte.")

    def test_a_malformed_email_gets_a_clear_message_with_an_example(self):
        reponse = self.client.post(reverse("accounts_register_particulier"), {**PARTICULIER, **donnees_acceptation(self.cgu), "email": "pas-un-email"})
        self.assertContains(reponse, "Saisissez une adresse e-mail valide, par exemple nom@exemple.fr.")
        self.assertFalse(User.objects.exists())

    def test_mismatching_passwords_say_what_to_do(self):
        reponse = self.client.post(reverse("accounts_register_particulier"),
                                   {**PARTICULIER, **donnees_acceptation(self.cgu), "password2": MOT_DE_PASSE + "x"})
        self.assertContains(reponse, "saisissez le même mot de passe dans les deux champs")
        self.assertFalse(User.objects.exists())

    def test_a_missing_second_password_is_a_field_error_not_a_crash(self):
        donnees = {**PARTICULIER, **donnees_acceptation(self.cgu)}
        donnees.pop("password2")
        self.assertEqual(self.client.post(reverse("accounts_register_particulier"), donnees).status_code, 200)

    def test_the_cgu_box_stays_unchecked_and_carries_version_and_fingerprint(self):
        for nom in TYPES:
            texte = self.client.get(reverse(nom)).content.decode()
            self.assertIn('name="accepte_cgu"', texte)
            self.assertNotIn("checked", texte.split('name="accepte_cgu"')[1].split(">")[0])
            self.assertIn(f'name="empreinte_cgu" value="{self.cgu.empreinte}"', texte)

    def test_a_successful_signup_lands_on_the_login_page_with_a_readable_message(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                reponse = self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu)}, follow=True)
                self.assertEqual(reponse.redirect_chain[-1][0], reverse("accounts_login"))
                self.assertContains(reponse, "est créé. Connectez-vous avec votre adresse e-mail et votre mot de passe.")
                self.assertNotContains(reponse, "&lt;b&gt;")
                self.client.logout()


class ConnexionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def test_wrong_credentials_never_reveal_whether_the_address_exists_and_point_to_recovery(self):
        User.objects.create_user(username="a@exemple.test", email="a@exemple.test", password=MOT_DE_PASSE)
        for email in ("a@exemple.test", "inconnu@exemple.test"):
            with self.subTest(email=email):
                reponse = self.client.post(reverse("accounts_login"), {"email": email, "password": "Mauvais-Mot2Passe!"})
                self.assertContains(reponse, "adresse e-mail ou mot de passe incorrect.")
                self.assertContains(reponse, "Mot de passe oublié ?")
                self.assertContains(reponse, f'href="{reverse("password_reset")}"')

    def test_arriving_with_a_return_address_explains_that_the_session_ended(self):
        page = self.client.get(reverse("accounts_login") + "?next=/XXL-IMMO/biens/")
        self.assertContains(page, "Votre session a expiré")
        self.assertNotContains(self.client.get(reverse("accounts_login")), "Votre session a expiré")

    def test_a_protected_page_without_session_redirects_to_login_with_the_return_address(self):
        reponse = self.client.get(reverse("index_annones"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("accounts_login"), reponse["Location"])
