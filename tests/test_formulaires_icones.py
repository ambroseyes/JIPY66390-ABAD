"""Icônes fonctionnelles des formulaires : facultatives, décoratives, et le balisage d'origine est inchangé sans paramètre."""
from django.template import Context, Template
from django.test import SimpleTestCase


def rendre(source, **contexte):
    return Template(source).render(Context(contexte))


class IconesDeFormulaireTests(SimpleTestCase):
    def test_section_sans_icone_garde_son_balisage(self):
        html = rendre('{% load composants %}{% section_formulaire titre="A" id="a" %}x{% endsection_formulaire %}')
        self.assertIn('<h2 class="section-form__titre" id="titre-a">A</h2>', html)
        self.assertNotIn("xxl-icon", html)

    def test_section_avec_icone_decorative(self):
        html = rendre('{% load composants %}{% section_formulaire titre="A" id="a" icone="bail" %}x{% endsection_formulaire %}')
        self.assertIn("xxl-icon-label", html)
        self.assertIn("<span>A</span>", html)
        self.assertIn('aria-hidden="true"', html)

    def test_actions_sans_icones_inchangees_et_avec_icones(self):
        base = '{% include "composants/actions_formulaire.html" %}'
        sans = rendre(base, bouton="Enregistrer", retour_url="/x/", peut_ecrire=True)
        self.assertIn('type="submit">Enregistrer</button>', sans)
        self.assertIn('href="/x/">Annuler</a>', sans)
        avec = rendre(base, bouton="Enregistrer", retour_url="/x/", peut_ecrire=True, icones=True)
        self.assertIn("<span>Enregistrer</span>", avec)
        self.assertIn("<span>Annuler</span>", avec)
        self.assertEqual(avec.count('aria-hidden="true"'), 2)

    def test_icone_de_champ_facultative(self):
        from django import forms

        class F(forms.Form):
            piece = forms.FileField(label="Pièce")
        champ = F()["piece"]
        sans = rendre('{% include "champ_formulaire.html" with field=field %}', field=champ)
        avec = rendre('{% include "champ_formulaire.html" with field=field icone_champ="fichier" %}', field=champ)
        self.assertNotIn("champ-icone", sans)
        self.assertIn("champ-icone", avec)
