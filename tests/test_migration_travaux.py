"""Phase B, module travaux : un seul univers visuel (Sérénité), sans Bootstrap, jQuery ni Font Awesome, sans perte de fonction."""
import re

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make
from tests.ui_migration import STYLE_EN_LIGNE, classes_bootstrap, gabarits_du_module
from tests.support_coque import lien_courant

ACTIFS_HISTORIQUES = ("bootstrap.min.css", "bootstrap.min.js", "jquery.min.js", "all.min.css", "fontawesome.css", "accounts.css")


class GabaritsTravauxTests(TestCase):
    def test_no_template_of_the_module_uses_bootstrap_classes_or_inline_styles(self):
        fichiers = gabarits_du_module("md_travaux")
        self.assertTrue(fichiers)
        for fichier in fichiers:
            with self.subTest(fichier.name):
                texte = fichier.read_text(encoding="utf-8")
                self.assertEqual(classes_bootstrap(texte), set())
                self.assertIsNone(STYLE_EN_LIGNE.search(texte), "style en ligne : utiliser le design system")

    def test_the_legacy_base_is_gone(self):
        self.assertFalse(any(f.name == "base_travaux.html" for f in gabarits_du_module("md_travaux")))


class PagesTravauxTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gerant = User.objects.create_user("gerant-travaux", "g@travaux.fr", "x")
        Membre.objects.filter(user=cls.gerant).update(role=Role.GERANT)
        cls.dossier = make(FICHE_DOSSIER_TRAVAUX, cls.gerant)

    def setUp(self):
        self.client.force_login(self.gerant)

    def pages(self):
        return {
            "accueil": reverse("index_TRAVAUX"),
            "liste": reverse("liste_dossier_travaux"),
            "ajout": reverse("add_dossier_travaux"),
            "modification": reverse("update_dossier_travaux", args=[self.dossier.pk]),
            "suppression": reverse("supprimer_dossier_travaux", args=[self.dossier.pk]),
        }

    def test_every_page_uses_the_serenity_shell_only(self):
        for nom, url in self.pages().items():
            with self.subTest(nom):
                page = self.client.get(url)
                self.assertEqual(page.status_code, 200)
                corps = page.content.decode()
                self.assertIn("css/serenity.css", corps)
                for actif in ACTIFS_HISTORIQUES:
                    self.assertNotIn(actif, corps)
                self.assertEqual(corps.count("<main"), 1)
                self.assertEqual(corps.count("<h1"), 1)
                self.assertIsNotNone(lien_courant(page.content.decode(), "Travaux"))
                self.assertContains(page, 'aria-label="Fil d\'Ariane"' if nom != "suppression" else "Supprimer")

    def test_the_misleading_local_links_to_the_extranet_signup_are_gone(self):
        corps = self.client.get(reverse("liste_dossier_travaux")).content.decode()
        self.assertNotIn(reverse("inscription_extranet"), corps)
        self.assertNotIn("Welcome", corps)

    def test_the_list_shows_the_works_and_the_actions(self):
        page = self.client.get(reverse("liste_dossier_travaux"))
        self.assertContains(page, self.dossier.reference_travaux)
        self.assertContains(page, reverse("add_dossier_travaux"))
        self.assertContains(page, reverse("update_dossier_travaux", args=[self.dossier.pk]))
        self.assertContains(page, reverse("supprimer_dossier_travaux", args=[self.dossier.pk]))
        self.assertContains(page, 'class="tableau"')

    def test_a_non_manager_does_not_get_the_delete_link(self):
        collaborateur = User.objects.create_user("collab-travaux", "c@travaux.fr", "x")
        Membre.objects.filter(user=collaborateur).update(organisation=self.gerant.membre.organisation, role=Role.COLLABORATEUR)
        self.client.force_login(collaborateur)
        page = self.client.get(reverse("liste_dossier_travaux"))
        self.assertNotContains(page, reverse("supprimer_dossier_travaux", args=[self.dossier.pk]))

    def test_the_empty_list_explains_how_to_start(self):
        FICHE_DOSSIER_TRAVAUX.objects.all().delete()
        page = self.client.get(reverse("liste_dossier_travaux"))
        self.assertContains(page, "Aucun dossier de travaux")
        self.assertContains(page, reverse("add_dossier_travaux"))

    def test_the_form_keeps_browser_validation_off_like_the_removed_jquery_script(self):
        for nom in ("ajout", "modification"):
            with self.subTest(nom):
                corps = self.client.get(self.pages()[nom]).content.decode()
                self.assertIn("novalidate", corps)
                self.assertIn("csrfmiddlewaretoken", corps)
                self.assertNotIn("travaux/js/script.js", corps)

    def test_an_invalid_submission_redisplays_the_form_with_accessible_errors(self):
        page = self.client.post(reverse("add_dossier_travaux"), {})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'data-resume-erreurs')
        self.assertContains(page, 'class="erreur"')
        self.assertContains(page, 'aria-invalid="true"')

    def test_every_input_carries_the_design_system_class(self):
        corps = self.client.get(reverse("add_dossier_travaux")).content.decode()
        formulaire = re.search(r'<form method="post".*?</form>', corps, re.S).group(0)
        balises = re.findall(r'<(?:input|select|textarea)\b[^>]*>', formulaire)
        saisies = [b for b in balises if 'type="hidden"' not in b]
        self.assertTrue(saisies)
        for balise in saisies:
            with self.subTest(balise[:70]):
                self.assertRegex(balise, r'class="[^"]*\b(champ|case)\b')

    def test_every_form_field_has_a_label(self):
        corps = self.client.get(reverse("add_dossier_travaux")).content.decode()
        for champ in identifiants_des_champs(corps):
            self.assertIn(f'for="{champ}"', corps)


def identifiants_des_champs(corps: str) -> list[str]:
    """Identifiants des champs de saisie du gabarit rendu (jeton CSRF exclu : il n'a pas d'id)."""
    return re.findall(r'<(?:input|select|textarea)[^>]*\sid="([^"]+)"', corps)
