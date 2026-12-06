"""Phase C, lot C2 : l'état vide et l'enveloppe de formulaire sont des composants uniques (templates/composants/)."""
import re

from django import forms
from django.core.exceptions import ValidationError
from django.template import engines
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase

from tests.ui_migration import RACINE

MODULES = ("md_travaux", "md_extranet", "md_finance", "md_cptable")


class FormulaireExemple(forms.Form):
    nom = forms.CharField(label="Nom", max_length=5)
    ville = forms.CharField(label="Ville", required=False)


def rendre(gabarit: str, **contexte) -> str:
    return render_to_string(gabarit, contexte, request=RequestFactory().get("/"))


class EtatVideTests(SimpleTestCase):
    def test_it_shows_the_title_the_advice_and_the_main_action(self):
        html = rendre("composants/etat_vide.html", titre="Aucun bail pour le moment.", conseil="Ajoutez le premier.",
                      action_url="/baux/ajouter", action_libelle="Ajouter mon premier bail", peut_ecrire=True)
        self.assertIn('<div class="carte"><p><strong>Aucun bail pour le moment.</strong></p>', html)
        self.assertIn("<p>Ajoutez le premier.</p>", html)
        self.assertIn('<a class="bouton" href="/baux/ajouter">Ajouter mon premier bail</a>', html)

    def test_without_the_write_right_it_shows_a_neutral_statement_and_no_action(self):
        for droit in ({"peut_ecrire": False}, {}):            # refus par défaut : un droit absent vaut un droit refusé
            with self.subTest(droit):
                html = rendre("composants/etat_vide.html", titre="Aucun bail pour le moment.", conseil="Ajoutez le premier.",
                              action_url="/baux/ajouter", action_libelle="Ajouter mon premier bail", action2_url="/y",
                              action2_libelle="Voir", **droit)
                self.assertIn("Aucun bail pour le moment.", html)
                self.assertNotIn("Ajoutez le premier.", html)
                self.assertNotIn("/baux/ajouter", html)
                self.assertNotIn('class="bouton', html)
                self.assertIn("Rien n'a encore été enregistré ici", html)

    def test_the_advice_and_the_second_action_are_optional(self):
        html = rendre("composants/etat_vide.html", titre="Rien.", action_url="/x", action_libelle="Créer", peut_ecrire=True)
        self.assertEqual(html.count("<p>"), 1)
        self.assertNotIn("bouton--secondaire", html)

    def test_a_second_action_is_a_secondary_button(self):
        html = rendre("composants/etat_vide.html", titre="Rien.", action_url="/x", action_libelle="Créer",
                      action2_url="/y", action2_libelle="Voir les locataires", peut_ecrire=True)
        self.assertIn('<a class="bouton bouton--secondaire" href="/y">Voir les locataires</a>', html)

    def test_without_an_action_it_is_an_information_card_only(self):
        html = rendre("composants/etat_vide.html", titre="Aucune pièce jointe.", conseil="Ajoutez-en depuis la fiche.")
        self.assertNotIn("actions", html)
        self.assertNotIn("<a ", html)

    def test_an_apostrophe_in_a_literal_is_not_escaped_twice(self):
        modele = engines["django"].from_string('{% include "composants/etat_vide.html" with titre="Aucun dossier d\'agence." action_url="/x" action_libelle="Créer" %}')
        self.assertIn("Aucun dossier d'agence.", modele.render({}))


class FormulaireTests(SimpleTestCase):
    def formulaire(self, donnees=None, **extra):
        form = FormulaireExemple(donnees) if donnees is not None else FormulaireExemple()
        return rendre("composants/formulaire.html", form=form, bouton="Enregistrer", retour_url="/retour", legende="La fiche",
                      **{"peut_ecrire": True, **extra})

    def test_the_envelope_has_csrf_validation_off_and_the_form_class(self):
        html = self.formulaire()
        self.assertIn("csrfmiddlewaretoken", html)
        self.assertIn('<form method="post" novalidate class="formulaire">', html)

    def test_the_action_and_the_file_upload_are_optional(self):
        self.assertNotIn("action=", self.formulaire())
        self.assertNotIn("enctype", self.formulaire())
        html = self.formulaire(action="/envoyer", multipart=True)
        self.assertIn('<form method="post" action="/envoyer" enctype="multipart/form-data" novalidate class="formulaire">', html)

    def test_the_default_body_is_one_titled_section_with_every_field_labelled(self):
        html = self.formulaire()
        self.assertIn('<fieldset class="carte">', html)
        self.assertIn("<legend>La fiche</legend>", html)
        self.assertIn('<div class="deux-colonnes">', html)
        for champ in ("id_nom", "id_ville"):
            self.assertIn(f'<label for="{champ}">', html)

    def test_the_error_summary_and_the_field_errors_appear_only_when_the_form_is_refused(self):
        """Le bandeau générique est devenu un résumé qui liste les champs (voir test_composants_formulaire_v2) : même contrat de présence."""
        self.assertNotIn("data-resume-erreurs", self.formulaire())
        refuse = self.formulaire({"nom": "trop long"})
        self.assertIn('data-resume-erreurs', refuse)
        self.assertIn('role="alert"', refuse)
        self.assertIn('class="erreur"', refuse)
        self.assertIn('aria-invalid="true"', refuse)

    def test_the_actions_are_a_submit_button_and_a_way_back(self):
        html = self.formulaire()
        self.assertIn('<button class="bouton" type="submit">Enregistrer</button>', html)
        self.assertIn('<a class="bouton bouton--secondaire" href="/retour">Annuler</a>', html)

    def test_without_the_write_right_there_is_a_note_and_no_save_button_but_the_way_back_stays(self):
        for droit in ({"peut_ecrire": False}, {"peut_ecrire": None}):
            with self.subTest(droit):
                html = self.formulaire(**droit)
                self.assertNotIn('type="submit"', html)
                self.assertIn("lecture seule", html)
                self.assertIn('href="/retour"', html)

    def test_a_writer_sees_no_read_only_note(self):
        self.assertNotIn("lecture seule", self.formulaire())

    def test_a_get_form_has_no_csrf_token_always_shows_its_button_and_never_the_read_only_note(self):
        """Un formulaire GET ne modifie rien (recherche, simulation) : pas de jeton, et un membre en lecture seule peut l'envoyer."""
        for droit in ({"peut_ecrire": False}, {"peut_ecrire": True}, {}):
            with self.subTest(droit):
                html = self.formulaire(methode="get", **droit)
                self.assertIn('<form method="get"', html)
                self.assertNotIn("csrfmiddlewaretoken", html)
                self.assertIn('<button class="bouton" type="submit">Enregistrer</button>', html)
                self.assertNotIn("lecture seule", html)

    def test_the_default_method_is_post_with_a_csrf_token(self):
        html = self.formulaire()
        self.assertIn('<form method="post"', html)
        self.assertIn("csrfmiddlewaretoken", html)

    def test_a_non_field_error_is_shown_in_the_form(self):
        class AvecErreurGlobale(FormulaireExemple):
            def clean(self):
                raise ValidationError("Erreur portant sur l'ensemble.")
        form = AvecErreurGlobale({"nom": "x"})
        html = rendre("composants/formulaire.html", form=form, bouton="Enregistrer", legende="La fiche", peut_ecrire=True)
        self.assertIn("Erreur portant sur l&#x27;ensemble.", html.replace("&#39;", "&#x27;"))

    def test_the_way_back_is_optional(self):
        html = rendre("composants/formulaire.html", form=FormulaireExemple(), bouton="Calculer", legende="Le calcul", peut_ecrire=True)
        self.assertIn('<button class="bouton" type="submit">Calculer</button>', html)
        self.assertNotIn("Annuler", html)

    def test_a_custom_body_replaces_the_default_section(self):
        corps = engines["django"].from_string('<fieldset class="carte"><legend>Autre</legend><p id="corps-perso">{{ form.nom.label }}</p></fieldset>')
        html = self.formulaire(corps_gabarit=corps)
        self.assertIn('<p id="corps-perso">Nom</p>', html)
        self.assertNotIn("<legend>La fiche</legend>", html)
        self.assertIn('<button class="bouton" type="submit">Enregistrer</button>', html)


class UniciteDesComposantsTests(SimpleTestCase):
    def gabarits(self, motif_dossiers):
        for dossier in motif_dossiers:
            yield from (RACINE / dossier).rglob("*.html")

    def test_no_module_repeats_the_form_envelope_by_hand(self):
        for fichier in self.gabarits(MODULES):
            with self.subTest(fichier.name):
                self.assertNotIn('class="formulaire"', fichier.read_text(encoding="utf-8"))
        self.assertFalse(list((RACINE).glob("md_*/templates/md_*/_formulaire_*.html")))

    def test_no_template_repeats_the_empty_state_card_by_hand(self):
        motif = re.compile(r'<div class="carte"><p><strong>Aucun')
        for fichier in list(self.gabarits(("md_travaux", "md_extranet", "md_finance", "md_cptable", "md_GED", "md_conformite", "md_locative"))):
            with self.subTest(str(fichier.relative_to(RACINE))):
                self.assertIsNone(motif.search(fichier.read_text(encoding="utf-8")))


class CommentairesDeGabaritTests(SimpleTestCase):
    def test_no_template_has_a_multi_line_brace_hash_comment(self):
        """Django ne reconnaît `{# … #}` que sur une seule ligne : au-delà, le texte s'affiche tel quel dans la page (utiliser {% comment %})."""
        multiligne = re.compile(r"\{#((?:(?!#\}).)*?\n(?:(?!#\}).)*?)#\}", re.S)
        exclus = (".venv", "reports", "media", "staticfiles", "node_modules")
        for fichier in RACINE.rglob("*.html"):
            if any(partie in exclus for partie in fichier.relative_to(RACINE).parts):
                continue
            with self.subTest(str(fichier.relative_to(RACINE))):
                self.assertIsNone(multiligne.search(fichier.read_text(encoding="utf-8")))
