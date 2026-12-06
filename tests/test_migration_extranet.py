"""Phase B, module extranet : un seul univers visuel (Sérénité), sans Bootstrap, jQuery ni Font Awesome, sans perte de fonction."""
import re

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_extranet.models import FICHE_EXTRANET
from md_locative.models import FICHE_INFOS_PROPRIETAIRE_EXTRANET, FICHE_PROPRIETAIRE_locat
from tests.factories import make
from tests.ui_migration import RACINE, STYLE_EN_LIGNE, classes_bootstrap, gabarits_du_module
from tests.support_coque import lien_courant

ACTIFS_HISTORIQUES = ("bootstrap.min.css", "bootstrap.min.js", "jquery.min.js", "all.min.css", "fontawesome.css", "accounts.css")


class GabaritsExtranetTests(TestCase):
    def test_no_page_template_uses_bootstrap_classes_or_inline_styles(self):
        fichiers = [f for f in gabarits_du_module("md_extranet") if f.parent.name != "email"]
        self.assertTrue(fichiers)
        for fichier in fichiers:
            with self.subTest(fichier.name):
                texte = fichier.read_text(encoding="utf-8")
                self.assertEqual(classes_bootstrap(texte), set())
                self.assertIsNone(STYLE_EN_LIGNE.search(texte), "style en ligne : utiliser le design system")

    def test_the_legacy_base_is_gone(self):
        self.assertFalse(any(f.name == "base_extranet.html" for f in gabarits_du_module("md_extranet")))


class PagesExtranetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gerant = User.objects.create_user("gerant-extranet", "g@extranet.fr", "x")
        Membre.objects.filter(user=cls.gerant).update(role=Role.GERANT)
        cls.extranet = make(FICHE_EXTRANET, cls.gerant)
        cls.inscrit = make(FICHE_PROPRIETAIRE_locat, cls.gerant)
        cls.non_inscrit = make(FICHE_PROPRIETAIRE_locat, cls.gerant)
        for numero, (proprietaire, inscription) in enumerate(((cls.inscrit, True), (cls.non_inscrit, False))):
            portail = User.objects.create_user(f"portail-{numero}", f"portail{numero}@extranet.fr")
            FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.create(
                proprietaire=proprietaire, extranet=cls.extranet, user=portail, iscription=inscription)

    def setUp(self):
        self.client.force_login(self.gerant)
        self.client.raise_request_exception = False

    def pages(self):
        return {
            "accueil": reverse("index_EXTRANET"),
            "liste": reverse("list_extranet"),
            "ajout": reverse("add_extranet"),
            "modification": reverse("update_extranet", args=[self.extranet.pk]),
            "suppression": reverse("supprimer_extranet", args=[self.extranet.pk]),
            "inscriptions": reverse("inscription_extranet"),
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
                self.assertIsNotNone(lien_courant(page.content.decode(), "Location"))
                self.assertIsNotNone(lien_courant(page.content.decode(), "Espace propriétaires"))

    def test_the_module_pages_share_one_labelled_local_navigation(self):
        for nom in ("accueil", "liste", "inscriptions"):
            with self.subTest(nom):
                corps = self.client.get(self.pages()[nom]).content.decode()
                self.assertIn('aria-label="Espace propriétaires : écrans"', corps)
                self.assertIn(reverse("list_extranet"), corps)
                self.assertIn(reverse("inscription_extranet"), corps)
        self.assertNotIn("Home", self.client.get(reverse("list_extranet")).content.decode())

    def test_the_local_navigation_marks_the_current_screen_and_is_styled_as_a_component(self):
        liste = self.client.get(reverse("list_extranet")).content.decode()
        inscriptions = self.client.get(reverse("inscription_extranet")).content.decode()
        self.assertRegex(liste, r'aria-current="page" href="%s">Extranets</a>' % reverse("list_extranet"))
        self.assertRegex(inscriptions, r'aria-current="page" href="%s">Inscriptions' % reverse("inscription_extranet"))
        css = (RACINE / "static" / "css" / "serenity.css").read_text(encoding="utf-8")
        self.assertIn('.nav-locale a[aria-current="page"]', css)

    def test_the_list_shows_the_extranet_and_its_actions(self):
        page = self.client.get(reverse("list_extranet"))
        self.assertContains(page, self.extranet.nom_enseigne)
        self.assertContains(page, reverse("update_extranet", args=[self.extranet.pk]))
        self.assertContains(page, reverse("supprimer_extranet", args=[self.extranet.pk]))
        self.assertContains(page, 'class="tableau"')

    def test_adding_stays_offered_only_while_the_agency_has_no_extranet(self):
        self.assertNotContains(self.client.get(reverse("list_extranet")), reverse("add_extranet"))
        FICHE_EXTRANET.objects.all().delete()
        page = self.client.get(reverse("list_extranet"))
        self.assertContains(page, "Aucun extranet")
        self.assertContains(page, reverse("add_extranet"))

    def test_a_non_manager_does_not_get_the_delete_link(self):
        collaborateur = User.objects.create_user("collab-extranet", "c@extranet.fr", "x")
        Membre.objects.filter(user=collaborateur).update(organisation=self.gerant.membre.organisation, role=Role.COLLABORATEUR)
        self.client.force_login(collaborateur)
        self.assertNotContains(self.client.get(reverse("list_extranet")), reverse("supprimer_extranet", args=[self.extranet.pk]))

    def test_the_signup_page_keeps_its_two_states_without_offering_signup(self):
        page = self.client.get(reverse("inscription_extranet"))
        self.assertContains(page, self.inscrit.name)
        self.assertContains(page, self.non_inscrit.name)
        self.assertContains(page, reverse("desinscrireExtranet", args=[self.inscrit.pk]))
        self.assertNotContains(page, reverse("desinscrireExtranet", args=[self.non_inscrit.pk]))
        self.assertContains(page, "Inscription indisponible pour le moment")
        self.assertContains(page, 'aria-label="Se désinscrire : ')

    def test_the_form_pages_are_accessible_forms_with_csrf_and_file_upload(self):
        for nom in ("ajout", "modification"):
            with self.subTest(nom):
                corps = self.client.get(self.pages()[nom]).content.decode()
                self.assertIn("novalidate", corps)
                self.assertIn("csrfmiddlewaretoken", corps)
                self.assertIn('enctype="multipart/form-data"', corps)

    def test_an_invalid_submission_redisplays_the_form_with_accessible_errors(self):
        page = self.client.post(reverse("add_extranet"), {})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'data-resume-erreurs')
        self.assertContains(page, 'class="erreur"')
        self.assertContains(page, 'aria-invalid="true"')

    def test_every_input_carries_the_design_system_class_and_a_label(self):
        corps = self.client.get(reverse("add_extranet")).content.decode()
        formulaire = re.search(r'<form method="post".*?</form>', corps, re.S).group(0)
        saisies = [b for b in re.findall(r'<(?:input|select|textarea)\b[^>]*>', formulaire) if 'type="hidden"' not in b]
        self.assertTrue(saisies)
        for balise in saisies:
            with self.subTest(balise[:70]):
                self.assertRegex(balise, r'class="[^"]*\b(champ|case)\b')
        for identifiant in re.findall(r'<(?:input|select|textarea)[^>]*\sid="([^"]+)"', formulaire):
            self.assertIn(f'for="{identifiant}"', corps)
