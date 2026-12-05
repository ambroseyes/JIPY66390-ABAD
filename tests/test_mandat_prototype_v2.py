"""Lot L2 : prototype de la refonte V2, le formulaire de mandat de gestion (md_reg) sur les composants communs."""
import re

from django.urls import reverse

from md_reg.models import FICHE_PROJET_MANDAT
from tests.test_mandats import MandatsBase


class FormulaireMandatV2Tests(MandatsBase):
    def page(self, nom="add_mandat_reg", **kw):
        return self.as_user(self.alice).get(reverse(nom, **kw))

    def test_the_page_is_made_of_named_sections_with_one_primary_action(self):
        html = self.page().content.decode()
        self.assertEqual(len(re.findall(r'class="section-form"', html)), 2)
        self.assertIn(">Informations principales", html)
        self.assertRegex(html, r"Conditions et honoraires\s*<span class=\"requis\">\(facultatif\)</span>")
        self.assertEqual(html.split("<main")[1].count('type="submit"'), 1)          # hors recherche globale de l'en-tête
        self.assertIn("Enregistrer le mandat", html)
        self.assertIn("actions-formulaire", html)

    def test_the_hand_written_envelope_is_gone(self):
        html = self.page().content.decode()
        self.assertNotIn('<div class="actions">', html)
        self.assertNotIn("message message--error", html)
        self.assertEqual(html.count("<h1"), 1)

    def test_an_invalid_submission_summarises_errors_of_both_forms_and_keeps_the_input(self):
        reponse = self.as_user(self.alice).post(reverse("add_mandat_reg"), {**self.valid_post(number="SAISIE-GARDEE"), "date_fin": "", "taux_ht": "abc"})
        html = reponse.content.decode()
        self.assertEqual(reponse.status_code, 200)
        resume = re.search(r"data-resume-erreurs.*?</div>", html, re.S).group(0)
        self.assertIn('href="#id_date_fin"', resume)
        self.assertIn('href="#id_taux_ht"', resume)
        self.assertRegex(resume, r"2 erreurs à corriger")
        self.assertIn('value="SAISIE-GARDEE"', html)
        self.assertEqual(FICHE_PROJET_MANDAT.objects.filter(numero_projet_mandat="SAISIE-GARDEE").count(), 0)

    def test_the_form_still_creates_a_mandate(self):
        reponse = self.as_user(self.alice).post(reverse("add_mandat_reg"), self.valid_post(number="M-V2-1"))
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(FICHE_PROJET_MANDAT.objects.filter(numero_projet_mandat="M-V2-1").exists())

    def test_the_edit_page_offers_the_way_back_with_its_label(self):
        mandat = self.mandate_of(self.alice)
        html = self.as_user(self.alice).get(reverse("modifier_mandat_reg", args=[mandat.pk])).content.decode()
        self.assertIn("Enregistrer les modifications", html)
        self.assertIn(">Annuler</a>", html)
