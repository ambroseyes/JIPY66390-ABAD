"""Phase B puis lot L3, module comptes (pages d'accès) : plus de Bootstrap, jQuery, Font Awesome ni de ressource externe, une seule feuille (Sérénité),
et les pages de mot de passe oublié adoptent la même carte que la connexion."""
import re

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from tests.ui_migration import RACINE, STYLE_EN_LIGNE, classes_bootstrap
from tests.juridique import cgu_publiee

ACTIFS_HISTORIQUES = ("bootstrap.min.css", "bootstrap.min.js", "jquery.min.js", "all.min.css", "fontawesome", "accounts.css", "globals.css",
                      "mobile.css", "styleguide.css", "connexion.css", "mot-de-passe-oublie.css", "pop-up-", "creation-de-compte",
                      "reinitialisation-du-mot-de-passe.css", "font-awesome", "fonts.googleapis", "cdnjs")
GABARITS = ("accounts/login", "accounts/index_creation_compt", "accounts/register-particulier", "accounts/register-pro",
            "accounts/register-entrep", "accounts/_identifiants", "accounts/_acceptation_cgu",
            "reset_password/password_reset_form", "reset_password/password_reset_done",
            "reset_password/password_reset_confirm", "reset_password/password_reset_complete")
TYPES = ("accounts_register_particulier", "accounts_register_pro", "accounts_register_entrep")


class GabaritsComptesTests(TestCase):
    def test_no_access_template_uses_bootstrap_or_figma_classes_or_inline_styles(self):
        chemins = [RACINE / "accounts" / "templates" / f"{nom}.html" for nom in GABARITS] + [RACINE / "templates" / "base_acces.html"]
        for chemin in chemins:
            nom = chemin.name
            with self.subTest(nom):
                texte = chemin.read_text(encoding="utf-8")
                self.assertEqual(classes_bootstrap(texte), set())
                self.assertIsNone(STYLE_EN_LIGNE.search(texte), "style en ligne : utiliser la feuille serenity.css")
                self.assertNotRegex(texte, r'class="[^"]*\b(frame-\d+|poppins-[\w-]+|screen|overlap-group|form-control|form-group)\b')

    def test_the_script_needs_no_jquery_and_the_old_access_stylesheet_is_gone(self):
        js = (RACINE / "accounts" / "static" / "js" / "accounts.js").read_text(encoding="utf-8")
        self.assertNotIn("$(", js)
        self.assertNotIn("jQuery", js)
        self.assertFalse((RACINE / "accounts" / "static" / "css" / "xxl-ancien.css").exists())


@override_settings(PUBLIC_SIGNUP=True)
class PagesComptesTests(TestCase):
    def setUp(self):
        cgu_publiee()                       # sans CGU publiée, l'inscription est fermée
        user = User.objects.create_user("oubli", "oubli@example.com", "x")
        self.uid, self.jeton = urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)

    def pages(self):
        uid, jeton = self.uid, self.jeton
        lien = self.client.get(reverse("password_reset_confirm", args=[uid, jeton]), follow=True)
        return {
            "connexion": reverse("accounts_login"), "choix": reverse("accounts_register_index"),
            **{nom: reverse(nom) for nom in TYPES},
            "oubli": reverse("password_reset"), "oubli-envoye": reverse("password_reset_done"),
            "nouveau": lien.redirect_chain[-1][0] if lien.redirect_chain else reverse("password_reset_confirm", args=[uid, jeton]),
            "oubli-fini": reverse("password_reset_complete"),
            "lien-invalide": reverse("password_reset_confirm", args=["xx", "invalide"]),
        }

    def test_every_access_page_is_a_clean_standalone_document(self):
        for nom, url in self.pages().items():
            with self.subTest(nom):
                page = self.client.get(url, follow=True)
                self.assertEqual(page.status_code, 200)
                corps = page.content.decode()
                self.assertTrue(corps.lstrip().lower().startswith("<!doctype html>"))
                for actif in ACTIFS_HISTORIQUES:
                    self.assertNotIn(actif, corps)
                self.assertEqual(corps.count("<main"), 1)
                self.assertEqual(corps.count("<h1"), 1)
                self.assertIn('href="#contenu"', corps)
                self.assertEqual(len(re.findall(r'<link rel="stylesheet"(?![^>]*media="print")', corps)), 3)  # serenity.css + xxl/brand.css + design-system/acces.css
                self.assertNotRegex(corps, r'(?:src|href)="https?://(?!www\.(?:facebook|twitter|linkedin|instagram)\.com)')

    def test_the_four_reset_pages_use_the_same_card_as_the_login(self):
        for nom in ("oubli", "oubli-envoye", "nouveau", "oubli-fini", "lien-invalide"):
            with self.subTest(nom):
                corps = self.client.get(self.pages()[nom], follow=True).content.decode()
                self.assertIn('class="acces-barre"', corps)
                self.assertIn("acces__carte", corps)
                self.assertIn('<footer class="pied-institutionnel">', corps)

    def test_the_reset_pages_no_longer_show_the_placeholder_support_phone_number(self):
        for nom in ("oubli", "nouveau"):
            with self.subTest(nom):
                self.assertNotIn("06 65 65 45", self.client.get(self.pages()[nom], follow=True).content.decode())

    def test_the_reset_form_keeps_its_field_csrf_and_a_way_back(self):
        corps = self.client.get(reverse("password_reset")).content.decode()
        self.assertIn('name="email"', corps)
        self.assertIn("csrfmiddlewaretoken", corps)
        self.assertIn(f'href="{reverse("accounts_login")}"', corps)
        self.assertRegex(corps, r'<label for="id_email">')

    def test_the_new_password_form_labels_both_fields_and_shows_server_errors_accessibly(self):
        url = self.pages()["nouveau"]
        corps = self.client.get(url, follow=True).content.decode()
        for champ in ("new_password1", "new_password2"):
            self.assertRegex(corps, rf'<label for="id_{champ}">')
        refuse = self.client.post(url, {"new_password1": "a", "new_password2": "b"}, follow=True)
        self.assertEqual(refuse.status_code, 200)
        self.assertContains(refuse, 'aria-invalid="true"')
        self.assertContains(refuse, 'role="alert"')

    def test_an_invalid_link_explains_what_to_do(self):
        page = self.client.get(self.pages()["lien-invalide"], follow=True)
        self.assertContains(page, "invalide")
        self.assertContains(page, reverse("password_reset"))

    def test_the_complete_page_leads_back_to_the_login(self):
        self.assertContains(self.client.get(reverse("password_reset_complete")), reverse("accounts_login"))

    def test_the_type_choice_dialog_is_a_native_dialog_closable_by_a_button(self):
        corps = self.client.get(reverse("accounts_register_index")).content.decode()
        self.assertIn('<dialog id="modal-footer"', corps)
        self.assertIn("data-fermer", corps)
        self.assertIn("js/accounts.js", corps)

    def test_the_footer_links_keep_their_names_without_an_icon_font(self):
        """Les liens sont fournis par l'environnement (voir test_reseaux_sociaux) : on en configure quatre pour vérifier leur forme."""
        quatre = tuple((nom, f"https://www.{nom.lower()}.com/xxl-immo") for nom in ("Facebook", "Twitter", "LinkedIn", "Instagram"))
        with override_settings(RESEAUX_SOCIAUX=quatre):
            corps = self.client.get(reverse("accounts_login")).content.decode()
        self.assertNotIn('class="fa ', corps)
        self.assertEqual(len(re.findall(r'<a class="link-icon[^"]*" href="https://', corps)), 4)
        for nom in ("Facebook", "Twitter", "LinkedIn", "Instagram"):
            self.assertIn(f'aria-label="{nom}"', corps)

    def test_the_form_messages_use_the_same_message_component_as_the_application(self):
        page = self.client.post(reverse("accounts_login"), {"email": "x@example.com", "password": "mauvais"})
        self.assertNotContains(page, "alert-danger")
