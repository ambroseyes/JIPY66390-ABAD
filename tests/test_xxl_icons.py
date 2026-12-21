"""Catalogue d'icônes XXL-Lockimmo : identifiants uniques, fichiers présents pour les trois variantes, sprite local, alias, composant."""
import json
import re
from pathlib import Path

from django.contrib.staticfiles import finders
from unittest import mock

from django.template import Context, Template, TemplateSyntaxError
from django.template.loader import render_to_string
from django.test import SimpleTestCase, override_settings

from core.icones import ALIAS, CATALOGUE, ICONES, svg
from core.navigation import GROUPES, UTILITAIRES

RACINE = Path(__file__).resolve().parent.parent
CATALOGUE_JSON = RACINE / "design" / "xxl-icons" / "catalogue.json"
NOUVELLES = ("types-travaux", "utilisateur", "equipe", "agence", "changer-agence", "reduire")
NB_ICONES = 62  # 56 de Façades 2.0 + 6 ajoutées


class CatalogueIconesTests(SimpleTestCase):
    def test_identifiants_uniques_et_formes(self):
        ids = [fiche["id"] for fiche in json.loads(CATALOGUE_JSON.read_text(encoding="utf-8"))]
        self.assertEqual(len(ids), len(set(ids)))
        for identifiant in ids:
            self.assertRegex(identifiant, r"^[a-z]+(-[a-z]+)*$")
        self.assertEqual(set(ids), set(CATALOGUE))

    def test_trois_variantes_servies_par_les_statiques(self):
        for identifiant in CATALOGUE:
            for variante in ("clair", "sombre", "mono"):
                self.assertIsNotNone(finders.find(f"xxl-icons/{variante}/{identifiant}.svg"), (variante, identifiant))

    def test_sprite_local_complet_et_sans_ressource_distante(self):
        sprite = Path(finders.find("xxl-icons/sprite.svg")).read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'<symbol id="xxl-([a-z-]+)"', sprite)), set(CATALOGUE))
        self.assertNotRegex(sprite.replace("http://www.w3.org/2000/svg", ""), r"https?:|<script|<image|<text|href=")

    def test_aucun_svg_ne_porte_police_script_ou_image(self):
        for fichier in (RACINE / "static" / "xxl-icons").rglob("*.svg"):
            contenu = fichier.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
            self.assertNotRegex(contenu, r"https?:|<script|<image|<text|<style|font", fichier.name)

    def test_taille_du_catalogue(self):
        self.assertEqual(len(CATALOGUE), NB_ICONES)

    def test_lieux_est_un_alias_de_carte(self):
        self.assertNotIn("lieux", CATALOGUE)
        self.assertEqual(ICONES["lieux"], CATALOGUE["carte"])

    def test_nouvelles_icones_presentes(self):
        for identifiant in NOUVELLES:
            self.assertIn(identifiant, CATALOGUE)

    def test_anciens_identifiants_gardes_en_alias(self):
        for ancien, nouveau in ALIAS.items():
            self.assertEqual(ICONES[ancien], CATALOGUE[nouveau])
        self.assertIn("marque", ICONES)
        self.assertNotIn("marque", CATALOGUE)

    def test_navigation_n_utilise_que_des_icones_du_catalogue(self):
        noms = {groupe.icone for groupe in GROUPES} | {entree.icone for entree in UTILITAIRES}
        self.assertLessEqual(noms, set(CATALOGUE))

    def test_svg_en_ligne_decoratif_et_nom_inconnu_leve(self):
        self.assertIn('aria-hidden="true"', svg("bail"))
        with self.assertRaises(KeyError):
            svg("inconnue")


class ComposantIconeTests(SimpleTestCase):
    def rendre(self, **contexte):
        return render_to_string("xxl_icon.html", {"size": 24, **contexte})

    def test_mono_decoratif_ou_nomme(self):
        self.assertIn('aria-hidden="true"', self.rendre(icon="bail", variant="mono"))
        nomme = self.rendre(icon="rechercher", variant="mono", label="Rechercher")
        self.assertIn('role="img" aria-label="Rechercher"', nomme)
        self.assertIn("xxl-icons/sprite.svg#xxl-rechercher", nomme)

    def test_clair_et_sombre_pointent_vers_le_bon_dossier(self):
        self.assertIn("xxl-icons/clair/bail.svg", self.rendre(icon="bail"))
        self.assertIn("xxl-icons/sombre/bail.svg", self.rendre(icon="bail", variant="sombre"))

    @override_settings(STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                                 "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
    def test_sans_stockage_versionne(self):
        self.assertIn("/static/xxl-icons/clair/agence.svg", self.rendre(icon="agence"))


class BaliseXxlIconTests(SimpleTestCase):
    def rendre(self, source):
        return Template("{% load xxl_icons %}" + source).render(Context())

    def test_rend_le_sprite_mono_par_defaut_decoratif(self):
        html = self.rendre('{% xxl_icon "immeuble" size=24 %}')
        self.assertIn("xxl-icons/sprite.svg#xxl-immeuble", html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('width="24"', html)

    def test_icone_seule_a_un_nom_accessible(self):
        self.assertIn('aria-label="Rechercher"', self.rendre('{% xxl_icon "rechercher" label="Rechercher" %}'))
        self.assertIn('alt="Aide"', self.rendre('{% xxl_icon "aide" variant="clair" label="Aide" %}'))

    def test_identifiant_inconnu_erreur_explicite_en_test(self):
        with self.assertRaisesMessage(TemplateSyntaxError, "identifiant inconnu"):
            self.rendre('{% xxl_icon "nexistepas" %}')

    @override_settings(XXL_ICONS_STRICT=False, DEBUG=False)
    def test_identifiant_inconnu_rien_en_production(self):
        with mock.patch("core.templatetags.xxl_icons.sys.argv", ["gunicorn"]):
            self.assertEqual(self.rendre('{% xxl_icon "nexistepas" %}').strip(), "")
            self.assertEqual(self.rendre('{% xxl_icon "bail" variant="rose" %}').strip(), "")
            self.assertEqual(self.rendre('{% xxl_icon "bail" size=500 %}').strip(), "")
            self.assertIn("xxl-icon", self.rendre('{% xxl_icon "bail" %}'))

    def test_taille_et_variante_validees(self):
        for source in ('{% xxl_icon "bail" size="abc" %}', '{% xxl_icon "bail" size=2 %}', '{% xxl_icon "bail" variant="rose" %}'):
            with self.assertRaises(TemplateSyntaxError):
                self.rendre(source)

    def test_inclusion_compat_du_kit(self):
        self.assertIn("xxl-icons/clair/bail.svg", Template('{% include "xxl_icon.html" with icon="bail" size=24 variant="clair" only %}').render(Context()))

    def test_css_dedie_declare_les_classes_et_tailles(self):
        css = (RACINE / "static" / "css" / "design-system" / "icons.css").read_text(encoding="utf-8")
        for attendu in (".xxl-icon ", ".xxl-icon-label", ".xxl-icon-container", "--xxl-icon-xs", "--xxl-icon-xxl", "prefers-reduced-motion"):
            self.assertIn(attendu, css)
