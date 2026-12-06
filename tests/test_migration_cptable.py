"""Phase B, module comptabilité : caractérisation du comportement actuel, puis un seul univers visuel (Sérénité).

Première classe : le comportement à conserver (passe avant et après la migration). Suivantes : la migration elle-même.
"""
import re

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from tests.factories import make
from tests.ui_migration import RACINE, STYLE_EN_LIGNE, classes_bootstrap, gabarits_du_module
from tests.support_coque import lien_courant

ACTIFS_HISTORIQUES = ("bootstrap.min.css", "bootstrap.min.js", "jquery.min.js", "all.min.css", "fontawesome.css", "accounts.css")
CLE_PRIVEE = "SECRET-PRIVE-A-NE-JAMAIS-AFFICHER"

# nom : (modèle, route de liste, route d'ajout, route de modification, route de suppression, champ affiché dans la liste)
ENTITES = {
    "classes": (FICHE_CLASSE_COMPTABLE, "list_classe_comptable", "add_classe_comptable", "update_classe_comptable", "supprimer_classe_comptable", "designation"),
    "comptes": (FICHE_COMPTE_COMPTABLE, "list_cpt_comptable", "add_cpt_comptable", "update_cpt_comptable", "supprimer_cpt_comptable", "designation"),
    "types": (FICHE_TYPE_COMPTABILITE, "list_typCpt_comptable", "add_typCpt_comptable", "update_typCpt_comptable", "supprimer_typCpt_comptable", "designation"),
    "journaux": (FICHE_JOURNAL_COMPTABLE, "list_journalCpt_comptable", "add_journalCpt_comptable", "update_journalCpt_comptable", "supprimer_journalCpt_comptable", "designation"),
    "od": (OPERATION_DIVERSE, "list_ODCpt_comptable", "add_ODCpt_comptable", "update_ODCpt_comptable", "supprimer_ODCpt_comptable", "libelle"),
    "api": (FICHE_PAIEMENT_CARTE_BANCAIRE, "list_APIs", "add_APIs", "update_APIs", "supprimer_APIs", "cle_public"),
}


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gerant = User.objects.create_user("gerant-compta", "g@compta.fr", "x")
        Membre.objects.filter(user=cls.gerant).update(role=Role.GERANT)
        cls.objets = {nom: make(modele, cls.gerant) for nom, (modele, *_rest) in ENTITES.items()}
        FICHE_PAIEMENT_CARTE_BANCAIRE.objects.filter(pk=cls.objets["api"].pk).update(cle_privee=CLE_PRIVEE)

    def setUp(self):
        self.client.force_login(self.gerant)
        self.client.raise_request_exception = False

    def urls(self, nom):
        _modele, liste, ajout, modification, suppression, _champ = ENTITES[nom]
        pk = self.objets[nom].pk
        return {"liste": reverse(liste), "ajout": reverse(ajout), "modification": reverse(modification, args=[pk]),
                "suppression": reverse(suppression, args=[pk])}

    def toutes_les_pages(self):
        pages = {"accueil": reverse("index_md_comptable")}
        for nom in ENTITES:
            for page, url in self.urls(nom).items():
                pages[f"{nom}/{page}"] = url
        return pages


class ComportementActuelTests(Base):
    """Ce que la migration ne doit pas changer."""

    def test_every_list_shows_its_records_and_the_actions(self):
        for nom, (_m, _l, _a, _u, _s, champ) in ENTITES.items():
            with self.subTest(nom):
                page = self.client.get(self.urls(nom)["liste"])
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, str(getattr(self.objets[nom], champ)))
                self.assertContains(page, self.urls(nom)["ajout"])
                self.assertContains(page, self.urls(nom)["modification"])
                self.assertContains(page, self.urls(nom)["suppression"])

    def test_a_non_manager_does_not_get_any_delete_link(self):
        collaborateur = User.objects.create_user("collab-compta", "c@compta.fr", "x")
        Membre.objects.filter(user=collaborateur).update(organisation=self.gerant.membre.organisation, role=Role.COLLABORATEUR)
        self.client.force_login(collaborateur)
        for nom in ENTITES:
            with self.subTest(nom):
                self.assertNotContains(self.client.get(self.urls(nom)["liste"]), self.urls(nom)["suppression"])

    def test_every_form_page_opens_with_a_csrf_token_and_every_edit_page_shows_the_record(self):
        for nom, (_m, _l, _a, _u, _s, champ) in ENTITES.items():
            with self.subTest(nom):
                ajout = self.client.get(self.urls(nom)["ajout"])
                self.assertEqual(ajout.status_code, 200)
                self.assertContains(ajout, "csrfmiddlewaretoken")
                modification = self.client.get(self.urls(nom)["modification"])
                self.assertEqual(modification.status_code, 200)
                self.assertContains(modification, str(getattr(self.objets[nom], champ)))

    def test_an_invalid_creation_redisplays_the_form_and_creates_nothing(self):
        for nom, (modele, *_rest) in ENTITES.items():
            with self.subTest(nom):
                avant = modele.objects.count()
                page = self.client.post(self.urls(nom)["ajout"], {})
                self.assertEqual(page.status_code, 200)
                self.assertEqual(modele.objects.count(), avant)

    def test_a_valid_class_creation_still_works(self):
        reponse = self.client.post(reverse("add_classe_comptable"), {"designation": "Classe créée par le test"})
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(FICHE_CLASSE_COMPTABLE.objects.filter(designation="Classe créée par le test").exists())

    def test_the_bank_private_key_is_never_displayed(self):
        for page in ("liste", "ajout", "modification"):
            with self.subTest(page):
                self.assertNotContains(self.client.get(self.urls("api")[page]), CLE_PRIVEE)


class GabaritsComptabiliteTests(TestCase):
    def test_no_template_of_the_module_uses_bootstrap_classes_or_inline_styles(self):
        fichiers = gabarits_du_module("md_cptable")
        self.assertTrue(fichiers)
        for fichier in fichiers:
            with self.subTest(fichier.name):
                texte = fichier.read_text(encoding="utf-8")
                self.assertEqual(classes_bootstrap(texte), set())
                self.assertIsNone(STYLE_EN_LIGNE.search(texte), "style en ligne : utiliser le design system")

    def test_the_legacy_base_and_its_empty_script_are_gone(self):
        self.assertFalse(any(f.name == "base_cptable.html" for f in gabarits_du_module("md_cptable")))
        self.assertFalse((RACINE / "md_cptable" / "static" / "js" / "md_cptable.js").exists())


class PagesComptabiliteTests(Base):
    def test_every_page_uses_the_serenity_shell_only(self):
        for nom, url in self.toutes_les_pages().items():
            with self.subTest(nom):
                page = self.client.get(url)
                self.assertEqual(page.status_code, 200)
                corps = page.content.decode()
                self.assertIn("css/serenity.css", corps)
                for actif in ACTIFS_HISTORIQUES:
                    self.assertNotIn(actif, corps)
                self.assertNotIn("md_cptable.js", corps)
                self.assertEqual(corps.count("<main"), 1)
                self.assertEqual(corps.count("<h1"), 1)
                self.assertIsNotNone(lien_courant(page.content.decode(), "Finance"))
                self.assertIsNotNone(lien_courant(page.content.decode(), "Comptabilité"))

    def test_the_six_sections_share_one_labelled_local_navigation(self):
        sections = [self.urls(nom)["liste"] for nom in ENTITES]
        for nom, url in self.toutes_les_pages().items():
            if nom.endswith(("ajout", "modification", "suppression")):
                continue
            with self.subTest(nom):
                corps = self.client.get(url).content.decode()
                self.assertIn('class="nav-locale" aria-label="Comptabilité : écrans"', corps)
                for section in sections:
                    self.assertIn(f'href="{section}"', corps)
                self.assertNotIn(">Home<", corps)

    def test_the_current_section_is_marked_in_the_local_navigation(self):
        for nom in ENTITES:
            with self.subTest(nom):
                corps = self.client.get(self.urls(nom)["liste"]).content.decode()
                self.assertRegex(corps, r'aria-current="page" href="%s"' % re.escape(self.urls(nom)["liste"]))

    def test_every_list_is_a_labelled_table_with_an_explanatory_empty_state(self):
        for nom, (modele, *_rest) in ENTITES.items():
            with self.subTest(nom):
                self.assertContains(self.client.get(self.urls(nom)["liste"]), 'class="tableau"')
        FICHE_PAIEMENT_CARTE_BANCAIRE.objects.all().delete()
        vide = self.client.get(self.urls("api")["liste"])
        self.assertContains(vide, "Aucune API de paiement bancaire")
        self.assertContains(vide, self.urls("api")["ajout"])
        self.assertNotContains(vide, "Pas de données")

    def test_the_bank_api_columns_are_labelled_correctly(self):
        page = self.client.get(self.urls("api")["liste"])
        self.assertRegex(page.content.decode(), r'<th scope="col"><a class="lien-tri" href="[^"]*">Clé publique<')   # colonne triable depuis le lot C4b
        self.assertContains(page, ">Clé privée</th>")
        self.assertNotContains(page, "Clé privé<")
        self.assertContains(page, self.objets["api"].cle_public)
        self.assertContains(page, "Enregistrée")

    def test_the_operation_form_labels_the_account_field_as_an_account(self):
        corps = self.client.get(self.urls("od")["ajout"]).content.decode()
        self.assertRegex(corps, r'<label for="id_compte_cptable">Compte comptable')
        self.assertNotRegex(corps, r'<label for="id_compte_cptable">Opération diverse')

    def test_the_form_pages_are_accessible_forms_with_server_side_validation(self):
        for nom in ENTITES:
            for page in ("ajout", "modification"):
                with self.subTest(f"{nom}/{page}"):
                    corps = self.client.get(self.urls(nom)[page]).content.decode()
                    self.assertIn("novalidate", corps)
                    self.assertIn("csrfmiddlewaretoken", corps)

    def test_an_invalid_submission_shows_accessible_errors(self):
        for nom in ENTITES:
            with self.subTest(nom):
                page = self.client.post(self.urls(nom)["ajout"], {})
                self.assertContains(page, 'data-resume-erreurs')
                self.assertContains(page, 'class="erreur"')
                self.assertContains(page, 'aria-invalid="true"')

    def test_every_input_carries_the_design_system_class_and_a_label(self):
        for nom in ENTITES:
            for page in ("ajout", "modification"):
                with self.subTest(f"{nom}/{page}"):
                    corps = self.client.get(self.urls(nom)[page]).content.decode()
                    formulaire = re.search(r'<form method="post".*?</form>', corps, re.S).group(0)
                    saisies = [b for b in re.findall(r'<(?:input|select|textarea)\b[^>]*>', formulaire) if 'type="hidden"' not in b]
                    self.assertTrue(saisies)
                    for balise in saisies:
                        self.assertRegex(balise, r'class="[^"]*\b(champ|case)\b')
                    for identifiant in re.findall(r'<(?:input|select|textarea)[^>]*\sid="([^"]+)"', formulaire):
                        self.assertIn(f'for="{identifiant}"', corps)
