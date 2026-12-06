"""Phase B, module finance : un seul univers visuel (Sérénité), sans Bootstrap, jQuery ni Font Awesome, sans perte de fonction."""
import re

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from tests.factories import make
from tests.ui_migration import STYLE_EN_LIGNE, classes_bootstrap, gabarits_du_module
from tests.support_coque import lien_courant

ACTIFS_HISTORIQUES = ("bootstrap.min.css", "bootstrap.min.js", "jquery.min.js", "all.min.css", "fontawesome.css", "accounts.css")
CHAMPS_PRET = ("proprio", "code", "designation", "montant", "date_pret", "taux_interet", "duree_pret",
               "cpt_comptable_capital", "cpt_comptable_interet", "cpt_comptable_frais", "cpt_comptable_assur_empr")


class GabaritsFinanceTests(TestCase):
    def test_no_template_of_the_module_uses_bootstrap_classes_or_inline_styles(self):
        fichiers = gabarits_du_module("md_finance")
        self.assertTrue(fichiers)
        for fichier in fichiers:
            with self.subTest(fichier.name):
                texte = fichier.read_text(encoding="utf-8")
                self.assertEqual(classes_bootstrap(texte), set())
                self.assertIsNone(STYLE_EN_LIGNE.search(texte), "style en ligne : utiliser le design system")

    def test_the_legacy_base_and_its_dead_script_are_gone(self):
        self.assertFalse(any(f.name == "base_finance.html" for f in gabarits_du_module("md_finance")))
        self.assertFalse(any(f.name == "md_finance.js" for f in (gabarits_du_module("md_finance")[0].parents[2] / "static").rglob("*.js")))


class PagesFinanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gerant = User.objects.create_user("gerant-finance", "g@finance.fr", "x")
        Membre.objects.filter(user=cls.gerant).update(role=Role.GERANT)
        cls.pret = make(FICHE_PRET_IMMOBILIER, cls.gerant)
        cls.echeance = make(FICHE_ECHEANCE, cls.gerant, pret_immo=cls.pret)

    def setUp(self):
        self.client.force_login(self.gerant)
        self.client.raise_request_exception = False

    def pages(self):
        return {
            "calculette": reverse("index_md_finance"),
            "ajout_pret": reverse("ajouter_pret_md_finance"),
            "modification_pret": reverse("update_pret_immo", args=[self.pret.pk]),
            "ajout_echeance": reverse("ajouter_echeance", args=[self.pret.pk]),
            "modification_echeance": reverse("update_echeance_immo", args=[self.pret.pk, self.echeance.pk]),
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
                self.assertIsNotNone(lien_courant(page.content.decode(), "Finance"))
                self.assertIsNotNone(lien_courant(page.content.decode(), "Prêts"))
                self.assertContains(page, 'aria-label="Fil d\'Ariane"')

    def test_the_hard_coded_first_name_greeting_is_gone(self):
        corps = self.client.get(reverse("index_md_finance")).content.decode()
        self.assertNotIn("Hello", corps)
        self.assertIn("Simuler un prêt", corps)

    def test_the_loan_form_shows_every_field_in_two_labelled_sections_without_tabs(self):
        for nom in ("ajout_pret", "modification_pret"):
            with self.subTest(nom):
                corps = self.client.get(self.pages()[nom]).content.decode()
                self.assertNotIn('role="tab"', corps)
                self.assertNotIn("data-toggle", corps)
                self.assertIn("<legend>Le prêt</legend>", corps)
                self.assertIn("<legend>Comptabilisation</legend>", corps)
                for champ in CHAMPS_PRET:
                    self.assertIn(f'name="{champ}"', corps)

    def test_an_error_in_the_accounting_section_is_visible_not_hidden_in_an_inactive_tab(self):
        page = self.client.post(reverse("ajouter_pret_md_finance"), {})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'data-resume-erreurs')
        self.assertContains(page, 'class="erreur"')
        self.assertNotContains(page, "tab-pane")

    def test_the_installment_edit_page_is_a_real_form_not_a_bare_title(self):
        page = self.client.get(self.pages()["modification_echeance"])
        corps = page.content.decode()
        self.assertContains(page, self.pret.code)
        self.assertIn("csrfmiddlewaretoken", corps)
        for champ in ("numero_echeance", "date_echeance", "capital", "interet", "assurance", "is_regle"):
            self.assertIn(f'name="{champ}"', corps)

    def test_the_installment_edit_form_still_saves(self):
        url = self.pages()["modification_echeance"]
        form = self.client.get(url).context["form_echeance"]
        donnees = {nom: ("" if valeur is None else valeur) for nom, valeur in form.initial.items()}
        donnees["numero_echeance"] = self.echeance.numero_echeance + 100
        donnees["date_echeance"] = self.echeance.date_echeance.isoformat()
        donnees.pop("is_regle", None)
        reponse = self.client.post(url, donnees)
        self.assertEqual(reponse.status_code, 302)
        self.echeance.refresh_from_db()
        self.assertEqual(self.echeance.numero_echeance, donnees["numero_echeance"])

    def test_forms_are_accessible_with_csrf_and_server_side_validation(self):
        for nom in ("calculette", "ajout_pret", "modification_pret", "ajout_echeance", "modification_echeance"):
            with self.subTest(nom):
                corps = self.client.get(self.pages()[nom]).content.decode()
                self.assertIn("novalidate", corps)
                if nom != "calculette":           # la simulation est un formulaire GET : il ne modifie rien, donc aucun jeton CSRF
                    self.assertIn("csrfmiddlewaretoken", corps)
                else:
                    self.assertIn('<form method="get"', corps)
                    self.assertNotIn("csrfmiddlewaretoken", corps)

    def test_every_input_carries_the_design_system_class_and_a_label(self):
        for nom in ("calculette", "ajout_pret", "modification_pret", "ajout_echeance", "modification_echeance"):
            with self.subTest(nom):
                corps = self.client.get(self.pages()[nom]).content.decode()
                formulaire = re.search(r'<form method="(?:post|get)"[^>]*class="formulaire".*?</form>', corps, re.S).group(0)
                saisies = [b for b in re.findall(r'<(?:input|select|textarea)\b[^>]*>', formulaire) if 'type="hidden"' not in b]
                self.assertTrue(saisies)
                for balise in saisies:
                    self.assertRegex(balise, r'class="[^"]*\b(champ|case)\b')
                for identifiant in re.findall(r'<(?:input|select|textarea)[^>]*\sid="([^"]+)"', formulaire):
                    self.assertIn(f'for="{identifiant}"', corps)
