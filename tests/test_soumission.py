"""Phase C : verrou d'envoi (un formulaire POST ne part qu'une fois à la fois) et état de chargement du bouton.

Le comportement du script se vérifie dans un vrai navigateur (voir docs/UX_DESIGN_SYSTEM.md, section Composants) ;
ces tests gardent la structure : le script est chargé partout, sans bibliothèque, et les styles existent.
"""
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Membre, Role
from tests.ui_migration import RACINE

SCRIPT = RACINE / "static" / "js" / "soumission.js"


class ScriptDeSoumissionTests(TestCase):
    def test_the_script_exists_and_needs_no_library(self):
        texte = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("$(", texte)
        self.assertNotIn("jQuery", texte)
        self.assertNotIn("bootstrap", texte.lower())

    def test_the_script_keeps_the_submit_button_enabled_so_its_value_is_still_sent(self):
        texte = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("aria-busy", texte)
        self.assertNotIn(".disabled", texte)
        self.assertNotIn('"disabled"', texte)

    def test_a_form_can_opt_out_and_a_stuck_lock_is_released(self):
        texte = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("data-sans-verrou", texte)
        self.assertIn("setTimeout", texte)
        self.assertIn("pageshow", texte)

    def test_the_busy_state_is_styled_in_both_stylesheets_and_respects_reduced_motion(self):
        for feuille in ("static/css/serenity.css", "accounts/static/css/xxl-ancien.css"):
            with self.subTest(feuille):
                css = (RACINE / feuille).read_text(encoding="utf-8")
                self.assertIn('[aria-busy="true"]', css)
        serenity = (RACINE / "static" / "css" / "serenity.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion: reduce", serenity)


@override_settings(PUBLIC_SIGNUP=True)
class ChargementDuScriptTests(TestCase):
    def test_the_application_shell_and_the_access_shell_both_load_the_script_deferred(self):
        user = User.objects.create_user("verrou", "verrou@example.com", "x")
        Membre.objects.filter(user=user).update(role=Role.GERANT)
        self.client.force_login(user)
        pages = {"application": reverse("index_annones"), "formulaire": reverse("add_dossier_travaux")}
        for nom, url in pages.items():
            with self.subTest(nom):
                self.assertRegex(self.client.get(url).content.decode(), r'<script src="[^"]*js/soumission\.js" defer></script>')
        self.client.logout()
        for nom in ("accounts_login", "accounts_register_index", "password_reset"):
            with self.subTest(nom):
                self.assertRegex(self.client.get(reverse(nom)).content.decode(), r'<script src="[^"]*js/soumission\.js" defer></script>')
