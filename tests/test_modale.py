"""UI-2 : fenêtre de confirmation (modale) en amélioration progressive. Sans JavaScript, le formulaire part comme avant (le serveur reste seul juge) ;
avec JavaScript, un `<dialog>` natif demande confirmation (focus piégé, Échap, retour du focus fournis par le navigateur).
"""
import shutil
import subprocess
from pathlib import Path
from unittest import skipUnless

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role

JS = Path(settings.BASE_DIR) / "static" / "js" / "modale.js"
CSS = Path(settings.BASE_DIR) / "static" / "css" / "serenity.css"


class EquipeTests(TestCase):
    def setUp(self):
        agence = Organisation.objects.create(nom="Agence A")
        self.gerant = self.membre("gerant@x.fr", agence, Role.GERANT)
        self.autre = self.membre("<b>Ali</b>@x.fr", agence, Role.COLLABORATEUR)
        self.client.force_login(self.gerant)

    @staticmethod
    def membre(email, agence, role):
        user = User.objects.create_user(email, email)
        Membre.objects.filter(user=user).update(organisation=agence, role=role)
        return user

    def page(self):
        return self.client.get(reverse("equipe_membres")).content.decode()

    def test_the_deactivate_form_asks_for_confirmation_with_an_escaped_question(self):
        html = self.page()
        self.assertIn("data-confirmer=\"Désactiver l'accès de &lt;b&gt;Ali&lt;/b&gt;@x.fr ?\"", html)
        self.assertNotIn("<b>Ali</b>@x.fr ?", html)

    def test_the_role_change_form_is_not_made_to_confirm(self):
        self.assertEqual(self.page().count("data-confirmer="), 1)

    def test_the_script_is_loaded_deferred_on_every_application_page(self):
        self.assertIn('js/modale.js" defer', self.page())

    def test_without_javascript_the_form_still_works(self):
        reponse = self.client.post(reverse("equipe_desactiver_membre", args=[self.autre.membre.pk]))
        self.assertEqual(reponse.status_code, 302)
        self.autre.refresh_from_db()
        self.assertFalse(self.autre.is_active)


class ScriptTests(TestCase):
    @skipUnless(shutil.which("node"), "node absent : la syntaxe JavaScript n'est pas vérifiée")
    def test_the_script_is_valid_javascript(self):
        resultat = subprocess.run(["node", "--check", str(JS)], check=False, capture_output=True, text=True)
        self.assertEqual(resultat.returncode, 0, resultat.stderr)

    def test_it_uses_a_native_dialog_and_never_injects_html(self):
        source = JS.read_text(encoding="utf-8")
        for attendu in ("showModal", "data-confirmer", "textContent", "requestSubmit", 'role", "alertdialog'):
            self.assertIn(attendu, source)
        for interdit in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval("):
            self.assertNotIn(interdit, source)

    def test_the_dialog_is_styled_in_both_themes_with_tokens_only(self):
        css = CSS.read_text(encoding="utf-8")
        bloc = css[css.index(".modale"):]
        self.assertIn("::backdrop", css)
        self.assertNotRegex(bloc.split("}")[0], r"#[0-9a-fA-F]{3,6}")
