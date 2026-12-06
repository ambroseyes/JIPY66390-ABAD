"""Phase E, lot E2 : petits écrans. La preuve de rendu est une mesure en navigateur (docs/ux/verification/mesure_mobile.py) ;
ces tests gardent les causes trouvées par cette mesure, pour qu'un retour en arrière soit vu sans navigateur."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role

CSS = (Path(settings.BASE_DIR) / "static" / "css" / "serenity.css").read_text()
JS_COQUE = Path(settings.BASE_DIR) / "static" / "js" / "coque.js"


def regle(selecteur: str, css: str = CSS) -> str:
    """Corps de la première règle dont le sélecteur est exactement `selecteur` (hors media query imbriquée)."""
    trouve = re.search(r"^\s*" + re.escape(selecteur) + r"\s*\{([^}]*)\}", css, re.M)
    return trouve.group(1) if trouve else ""


def bloc_petit_ecran() -> str:
    """Règles des écrans de moins de 48 rem : la barre latérale devient un panneau escamotable."""
    debut = CSS.index("@media (max-width: 47.99rem)")
    return CSS[debut:CSS.index("@media (max-width: 40rem)", debut)]


def bloc_mobile() -> str:
    debut = CSS.index("@media (max-width: 40rem)")
    return CSS[debut:CSS.index("@media (prefers-reduced-motion", debut)]


class CausesDeDebordementTests(SimpleTestCase):
    def test_the_scroll_container_of_a_table_clips_absolutely_positioned_hidden_text(self):
        """Le texte caché des en-têtes triables est en `position: absolute` : sans conteneur positionné, il échappe au `overflow-x`
        du tableau et élargit toute la page (mesuré : 777 px de défilement à 375 px)."""
        self.assertIn("position: relative", regle(".tableau-defilant"))

    def test_the_summary_list_can_shrink_and_breaks_long_words(self):
        self.assertIn("minmax(0, 1fr)", regle(".resume"))
        self.assertIn("overflow-wrap: anywhere", regle(".resume dd"))

    def test_the_summary_list_is_a_single_column_on_small_screens(self):
        self.assertRegex(regle(".resume", bloc_mobile()), r"grid-template-columns:\s*minmax\(0,\s*1fr\)")


class CiblesTactilesTests(SimpleTestCase):
    def test_sort_links_and_the_skip_link_reach_the_minimum_target_size(self):
        for selecteur in (".lien-tri", ".lien-evitement"):
            with self.subTest(selecteur):
                self.assertIn("min-height: var(--cible-min)", regle(selecteur))


class NavigationMobileTests(SimpleTestCase):
    def test_the_sidebar_becomes_a_slide_in_panel_only_when_the_script_runs_and_the_local_navigation_scrolls_in_one_row(self):
        petit = bloc_petit_ecran()
        self.assertIn("transform:", regle(".js .barre-laterale", petit))             # panneau escamoté seulement avec script : sans lui, la barre reste en haut de page
        self.assertIn("visibility: visible", regle(".js[data-menu-ouvert] .barre-laterale", petit))
        self.assertIn("flex-wrap: nowrap", regle(".nav-locale ul", petit))
        self.assertIn("overflow-x: auto", regle(".nav-locale", petit))

    def test_the_script_manages_the_panel_without_any_network_or_cookie_and_stores_only_the_sidebar_width(self):
        source = JS_COQUE.read_text()
        self.assertIn("aria-current", source)
        self.assertNotRegex(source, r"fetch\(|XMLHttpRequest|sessionStorage|document\.cookie")
        self.assertEqual(re.findall(r"localStorage\.(\w+)", source), ["setItem"])
        self.assertIn("inert", source)                                                # le fond n'est plus atteignable pendant que le panneau est ouvert
        self.assertIn("Escape", source)


class PageEquipeTests(TestCase):
    def test_every_field_of_the_team_page_uses_the_field_style_so_it_is_tall_enough_to_tap(self):
        agence = Organisation.objects.create(nom="Agence mobile")
        chef = User.objects.create_user("chef-mobile", "chef@mobile.fr", "x")
        Membre.objects.filter(user=chef).update(organisation=agence, role=Role.GERANT)
        self.client.force_login(chef)
        html = self.client.get(reverse("equipe_membres")).content.decode()
        champs = re.findall(r"<(?:select|input|textarea)\b[^>]*>", html)
        champs = [c for c in champs if 'type="hidden"' not in c and 'type="search"' not in c and "recherche-globale" not in c]
        self.assertGreaterEqual(len(champs), 3)
        sans_style = [c for c in champs if 'class="' not in c or "champ" not in c]
        self.assertEqual(sans_style, [])


class ChampsSansStyleTests(SimpleTestCase):
    """Les trois écrans qui avaient des champs bruts (hauteur de 21 px) : période du grand livre, relevé des règlements, recherche du graphe."""
    GABARITS = ("md_cptable/templates/md_cptable/pages/grand_livre/_periode.html", "md_locative/templates/md_locative/releve_reglements.html",
                "core/templates/core/graphe_recherche.html")

    def test_no_raw_field_is_left_without_the_field_style(self):
        for chemin in self.GABARITS:
            with self.subTest(chemin):
                champs = re.findall(r"<input\b[^>]*>", (Path(settings.BASE_DIR) / chemin).read_text())
                self.assertTrue(champs)
                self.assertEqual([c for c in champs if 'type="hidden"' not in c and 'class="champ' not in c], [])


class CiblesTactilesPagesAccesTests(SimpleTestCase):
    """Les pages d'accès partagent la feuille de l'application : leurs liens et boutons atteignent aussi 44 px (mesuré par docs/ux/verification/mesure_mobile.py)."""

    ELEMENTS = (".marque", ".acces-barre a", ".lien-seul", ".bouton", ".acceptation__liens a", ".lien-evitement")

    def test_every_small_interactive_element_of_the_access_pages_has_a_minimum_height(self):
        trouve = set()
        sans_commentaires = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
        for corps in re.finditer(r"([^{}]+)\{([^}]*)\}", sans_commentaires):
            if re.search(r"min-height:\s*(var\(--cible-min\)|2\.75rem)", corps.group(2)):
                trouve |= {s.strip() for s in corps.group(1).split(",")}
        # `.acces-barre a` est couvert par `.lien-seul` : les liens de la barre portent cette classe
        self.assertEqual([e for e in self.ELEMENTS if e not in trouve and e != ".acces-barre a"], [])
        gabarit = (Path(settings.BASE_DIR) / "templates" / "base_acces.html").read_text()
        liens_barre = re.search(r'<nav class="acces-barre__liens".*?</nav>', gabarit, re.S).group(0)
        self.assertEqual(len(re.findall(r"<a class=\"lien-seul\"", liens_barre)), len(re.findall(r"<a ", liens_barre)))


class DocumentsJuridiquesPetitsEcransTests(SimpleTestCase):
    """Les textes juridiques citent de longues adresses (sources officielles) : sans césure, elles élargissent la page (mesuré : CGV à 375 px, cookies à 320 px)."""

    def test_the_legal_text_breaks_long_addresses(self):
        sans_commentaires = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
        regle_trouvee = re.search(r"\.acces--document \.acces__carte\s*\{([^}]*)\}", sans_commentaires)
        self.assertIsNotNone(regle_trouvee)
        self.assertIn("overflow-wrap: anywhere", regle_trouvee.group(1))

    def test_the_legal_page_uses_that_class(self):
        gabarit = (Path(settings.BASE_DIR) / "core" / "templates" / "core" / "document_juridique.html").read_text()
        self.assertIn("acces--document", gabarit)
