"""Lot L1 de la refonte V2 : composants de formulaire communs (résumé d'erreurs, section, actions, champ mot de passe).

Un seul système : ces composants s'ajoutent au composant `composants/formulaire.html` et à `champ_formulaire.html`, sans en créer un second."""
import re
from pathlib import Path

from django import forms
from django.conf import settings
from django.template import TemplateSyntaxError, engines
from django.test import SimpleTestCase

RACINE = Path(settings.BASE_DIR)


def rendre(modele: str, **contexte) -> str:
    return engines["django"].from_string(modele).render(contexte)


class Exemple(forms.Form):
    nom = forms.CharField(label="Nom du bien")
    loyer = forms.DecimalField(label="Loyer mensuel", required=False)
    cache = forms.CharField(widget=forms.HiddenInput, required=False)
    mot_de_passe = forms.CharField(label="Mot de passe", widget=forms.PasswordInput, required=False)

    def clean(self):
        donnees = super().clean()
        if donnees.get("nom") == "global":
            raise forms.ValidationError("Une erreur portant sur l'ensemble.")
        return donnees


def invalide(**donnees):
    form = Exemple({"nom": "", "loyer": "abc", **donnees})
    form.is_valid()
    return form


class ResumeDErreursTests(SimpleTestCase):
    def resume(self, form):
        return rendre('{% include "composants/resume_erreurs.html" %}', form=form)

    def test_nothing_is_shown_without_errors(self):
        form = Exemple({"nom": "Villa"})
        form.is_valid()
        self.assertEqual(self.resume(form).strip(), "")

    def test_each_field_in_error_is_listed_with_its_label_the_first_message_and_a_link_to_the_field(self):
        html = self.resume(invalide())
        self.assertIn('<a href="#id_nom">Nom du bien</a>', html)
        self.assertIn('<a href="#id_loyer">Loyer mensuel</a>', html)
        self.assertEqual(html.count("<li>"), 2)

    def test_the_title_counts_the_errors_with_the_right_plural(self):
        self.assertIn("2 erreurs à corriger", self.resume(invalide()))
        un = Exemple({"nom": ""})
        un.is_valid()
        self.assertIn("1 erreur à corriger", self.resume(un))

    def test_it_keeps_the_sentence_that_says_the_input_is_kept(self):
        self.assertIn("Le formulaire contient des erreurs. Corrigez les champs signalés : ce que vous avez saisi reste affiché.", self.resume(invalide()))

    def test_a_non_field_error_is_listed_without_a_link(self):
        form = Exemple({"nom": "global"})
        form.is_valid()
        html = self.resume(form)
        self.assertIn("Une erreur portant sur l&#x27;ensemble.", html.replace("&#39;", "&#x27;"))
        self.assertNotIn('href="#__all__', html)

    def test_it_is_an_alert_that_can_receive_the_focus(self):
        html = self.resume(invalide())
        self.assertIn('role="alert"', html)
        self.assertIn('tabindex="-1"', html)
        self.assertIn("data-resume-erreurs", html)
        self.assertRegex(html, r'aria-labelledby="titre-erreurs"')
        self.assertIn('id="titre-erreurs"', html)

    def test_the_messages_are_escaped(self):
        class Piege(forms.Form):
            champ = forms.CharField(label="<b>Champ</b>")

            def clean_champ(self):
                raise forms.ValidationError("<script>alert(1)</script>")
        form = Piege({"champ": "x"})
        form.is_valid()
        html = self.resume(form)
        self.assertNotIn("<script>", html)
        self.assertNotIn("<b>Champ</b>", html)

    def test_the_form_component_uses_it_instead_of_the_generic_banner(self):
        html = rendre('{% include "composants/formulaire.html" with bouton="Enregistrer" legende="La fiche" peut_ecrire=True %}', form=invalide())
        self.assertIn("data-resume-erreurs", html)
        self.assertIn("2 erreurs à corriger", html)
        self.assertNotIn('<div class="message message--error" role="alert">Le formulaire contient', html)
        self.assertLess(html.index("data-resume-erreurs"), html.index("<form"))             # le résumé précède le formulaire


class SectionDeFormulaireTests(SimpleTestCase):
    def section(self, parametres='titre="Identification du bien"', corps="<p id='corps'>champs</p>"):
        return rendre("{% load composants %}{% section_formulaire " + parametres + " %}" + corps + "{% endsection_formulaire %}")

    def test_it_is_a_named_group_with_a_heading_and_its_body(self):
        html = self.section('titre="Identification du bien" aide="Informations générales."')
        self.assertIn('role="group"', html)
        identifiant = re.search(r'aria-labelledby="([^"]+)"', html).group(1)
        self.assertRegex(html, r'<h2[^>]*id="%s"[^>]*>Identification du bien</h2>' % re.escape(identifiant))
        self.assertIn("Informations générales.", html)
        self.assertIn("<p id='corps'>champs</p>", html)

    def test_an_optional_section_says_so_in_text(self):
        self.assertIn("(facultatif)", self.section('titre="Conditions" facultatif=True'))
        self.assertNotIn("(facultatif)", self.section('titre="Conditions"'))

    def test_the_split_variant_puts_the_title_beside_the_fields(self):
        self.assertIn("section-form--scindee", self.section('titre="Caractéristiques" scindee=True'))
        self.assertNotIn("section-form--scindee", self.section('titre="Caractéristiques"'))

    def test_the_heading_id_follows_the_title_unless_given_and_two_sections_can_coexist(self):
        deux = rendre('{% load composants %}{% section_formulaire titre="A" id="un" %}x{% endsection_formulaire %}{% section_formulaire titre="A" id="deux" %}y{% endsection_formulaire %}')
        self.assertIn('id="titre-un"', deux)
        self.assertIn('id="titre-deux"', deux)
        self.assertIn('id="titre-identification-du-bien"', self.section())

    def test_a_title_and_help_coming_from_a_variable_are_escaped(self):
        """Un littéral écrit dans le gabarit est de confiance (écrit par l'auteur) ; une valeur de variable (donnée saisie) est échappée."""
        html = rendre("{% load composants %}{% section_formulaire titre=titre aide=aide %}x{% endsection_formulaire %}", titre="<i>x</i>", aide="<b>y</b>")
        self.assertNotIn("<i>x</i>", html)
        self.assertNotIn("<b>y</b>", html)
        self.assertIn("&lt;i&gt;x&lt;/i&gt;", html)

    def test_a_malformed_call_is_refused_at_compilation(self):
        for parametres in ("", 'aide="sans titre"', 'titre="A" inconnu=1'):
            with self.subTest(parametres), self.assertRaises(TemplateSyntaxError):
                self.section(parametres)


class ActionsDeFormulaireTests(SimpleTestCase):
    def actions(self, **extra):
        contexte = {"bouton": "Enregistrer le bien", "peut_ecrire": True, **extra}
        return rendre('{% include "composants/actions_formulaire.html" %}', **contexte)

    def test_the_primary_action_is_one_submit_button_with_the_task_label(self):
        html = self.actions()
        self.assertEqual(html.count('type="submit"'), 1)
        self.assertIn(">Enregistrer le bien</button>", html)

    def test_without_the_right_to_write_there_is_no_primary_action_but_the_way_back_stays(self):
        html = self.actions(peut_ecrire=False, retour_url="/retour")
        self.assertNotIn('type="submit"', html)
        self.assertIn('href="/retour"', html)

    def test_a_get_form_always_shows_its_primary_action(self):
        self.assertIn('type="submit"', self.actions(peut_ecrire=False, methode="get"))

    def test_the_cancel_link_has_a_default_label_and_can_be_renamed(self):
        self.assertIn(">Annuler</a>", self.actions(retour_url="/x"))
        self.assertIn(">Retour à la liste</a>", self.actions(retour_url="/x", retour_libelle="Retour à la liste"))

    def test_the_destructive_action_is_a_distinct_link_shown_only_with_the_right_to_delete(self):
        html = self.actions(retour_url="/x", destructif_url="/supprimer", destructif_libelle="Supprimer ce bien", peut_supprimer=True)
        self.assertIn('class="bouton bouton--danger-discret"', html)
        self.assertIn(">Supprimer ce bien</a>", html)
        self.assertNotIn("/supprimer", self.actions(retour_url="/x", destructif_url="/supprimer", destructif_libelle="Supprimer ce bien", peut_supprimer=False))

    def test_the_order_is_primary_then_secondary_then_destructive(self):
        html = self.actions(retour_url="/x", destructif_url="/supprimer", destructif_libelle="Supprimer", peut_supprimer=True)
        self.assertLess(html.index("Enregistrer le bien"), html.index("Annuler"))
        self.assertLess(html.index("Annuler"), html.index("Supprimer"))

    def test_the_form_component_uses_the_actions_component(self):
        html = rendre('{% include "composants/formulaire.html" with bouton="Enregistrer" legende="La fiche" peut_ecrire=True retour_url="/r" %}', form=Exemple())
        self.assertIn("actions-formulaire", html)


class ChampMotDePasseTests(SimpleTestCase):
    def champ(self, nom):
        form = Exemple()
        return rendre('{% include "champ_formulaire.html" with field=field %}', field=form[nom])

    def test_a_password_field_gets_a_show_hide_button_hidden_until_the_script_runs(self):
        html = self.champ("mot_de_passe")
        self.assertIn("champ-mdp", html)
        bouton = re.search(r"<button[^>]*champ-mdp__bascule[^>]*>", html).group(0)
        self.assertIn('type="button"', bouton)
        self.assertIn('aria-pressed="false"', bouton)
        self.assertIn('aria-controls="id_mot_de_passe"', bouton)
        self.assertIn("hidden", bouton)                                  # sans script, aucun bouton inutile
        self.assertIn("Afficher le mot de passe", html)

    def test_other_fields_are_unchanged(self):
        self.assertNotIn("champ-mdp", self.champ("nom"))

    def test_the_password_value_is_never_rendered(self):
        form = Exemple({"nom": "x", "mot_de_passe": "SECRET-A-NE-PAS-AFFICHER"})
        html = rendre('{% include "champ_formulaire.html" with field=field %}', field=form["mot_de_passe"])
        self.assertNotIn("SECRET-A-NE-PAS-AFFICHER", html)


class ScriptEtStylesTests(SimpleTestCase):
    SCRIPT = RACINE / "static" / "js" / "formulaire.js"
    CSS = (RACINE / "static" / "css" / "serenity.css").read_text()

    def test_the_script_focuses_the_error_summary_and_toggles_passwords_without_any_network_or_storage(self):
        source = self.SCRIPT.read_text()
        for attendu in ("data-resume-erreurs", "focus(", "champ-mdp", "aria-pressed"):
            self.assertIn(attendu, source)
        self.assertNotRegex(source, r"fetch\(|XMLHttpRequest|localStorage|sessionStorage|document\.cookie|innerHTML")

    def test_the_application_base_template_loads_it_deferred(self):
        html = (RACINE / "templates" / "base_app.html").read_text()
        self.assertRegex(html, r"<script src=\"\{% static 'js/formulaire\.js' %\}\" defer></script>")

    def test_a_checkbox_has_a_visible_box_at_the_field_border_contrast_and_a_checked_state(self):
        bloc = re.search(r"(?m)^\.case \{([^}]*)\}", self.CSS).group(1)
        self.assertIn("appearance: none", bloc)
        self.assertIn("var(--couleur-bordure-champ)", bloc)                              # le contour 3:1 testé dans les deux palettes
        self.assertRegex(self.CSS, r"(?m)^\.case:checked \{[^}]*var\(--couleur-primaire\)")
        self.assertRegex(self.CSS, r"(?m)^\.case:checked::after \{[^}]*var\(--couleur-sur-primaire\)")
        self.assertRegex(self.CSS, r"(?m)^\.case:focus-visible \{")

    def test_the_styles_exist_and_use_tokens_only(self):
        css = re.sub(r"/\*.*?\*/", "", self.CSS, flags=re.S)
        for classe in (".resume-erreurs", ".section-form", ".section-form--scindee", ".actions-formulaire", ".champ-mdp", ".bouton--danger-discret"):
            with self.subTest(classe):
                self.assertRegex(css, r"(?m)^\s*" + re.escape(classe) + r"[\s,{:]")
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", self.CSS.split("/* FIN DES JETONS */")[-1]), [])           # aucune couleur isolée dans les composants
