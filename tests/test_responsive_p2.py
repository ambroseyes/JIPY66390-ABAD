"""P2 « responsivité réelle » : verrous non visuels des causes mesurées avec docs/ux/verification/mesure_responsive.py (Playwright).
Ces tests ne remplacent pas la mesure en navigateur : ils empêchent le retour en arrière sans navigateur."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

BASE = Path(settings.BASE_DIR)
CSS = (BASE / "static" / "css" / "serenity.css").read_text()
FEUILLES = sorted((BASE / "static" / "css").rglob("*.css"))
GABARITS_BASE = ("templates/base_app.html", "templates/base_acces.html", "templates/400.html", "templates/500.html")
LARGEUR_FIXE = re.compile(r"(?<![-\w])(?:min-)?width:\s*(\d+)px")
MAX_PX_AUTORISE = 320   # plus petit viewport visé : une largeur fixe plus grande ferait défiler


def bloc(css: str, debut: str) -> str:
    i = css.index(debut)
    j = css.find("\n}\n", i)
    return css[i:j]


class ViewportEtMediaQueries(SimpleTestCase):
    def test_every_base_template_declares_the_viewport(self):
        for chemin in GABARITS_BASE:
            self.assertIn('name="viewport" content="width=device-width, initial-scale=1"', (BASE / chemin).read_text(), chemin)

    def test_the_viewport_never_blocks_zoom(self):
        for chemin in GABARITS_BASE:
            texte = (BASE / chemin).read_text()
            self.assertNotIn("user-scalable=no", texte, chemin)
            self.assertNotIn("maximum-scale", texte, chemin)

    def test_the_stylesheet_has_a_small_screen_and_a_phone_breakpoint(self):
        self.assertIn("@media (max-width: 47.99rem)", CSS)
        self.assertIn("@media (max-width: 40rem)", CSS)

    def test_no_stylesheet_forces_a_width_wider_than_the_narrowest_phone(self):
        for feuille in FEUILLES:
            for numero, ligne in enumerate(feuille.read_text().splitlines(), 1):
                for valeur in LARGEUR_FIXE.findall(ligne):
                    if "max-width" in ligne and "@media" in ligne:
                        continue
                    with self.subTest(feuille=feuille.name, ligne=numero):
                        self.assertLessEqual(int(valeur), MAX_PX_AUTORISE, ligne.strip()[:120])


class Tableaux(SimpleTestCase):
    def test_the_table_container_scrolls_horizontally_and_is_positioned(self):
        regle = re.search(r"^\.tableau-defilant\s*\{([^}]*)\}", CSS, re.M).group(1)
        self.assertIn("overflow-x: auto", regle)
        self.assertIn("position: relative", regle)

    def test_every_table_template_is_wrapped_in_a_scrolling_container_with_a_name(self):
        for gabarit in BASE.rglob("templates/**/*.html"):
            if any(part in gabarit.parts for part in (".venv", "node_modules")):
                continue
            texte = gabarit.read_text()
            if "<table" not in texte:
                continue
            with self.subTest(gabarit=str(gabarit.relative_to(BASE))):
                self.assertIn("tableau-defilant", texte)
                self.assertRegex(texte, r'class="tableau-defilant"[^>]*role="region"[^>]*tabindex="0"[^>]*aria-label=|tableau-defilant[^>]*aria-label')


class Navigation(SimpleTestCase):
    def test_breadcrumb_wraps_instead_of_clipping_its_last_item(self):
        petit = CSS[CSS.index("@media (max-width: 47.99rem)"):CSS.index("@media (max-width: 40rem)")]
        self.assertIn(".barre-haute .fil ol { flex-wrap: wrap; }", petit)
        derniere = re.search(r"\.barre-haute \.fil li:last-child\s*\{([^}]*)\}", petit).group(1)
        self.assertNotIn("text-overflow", derniere)
        self.assertNotIn("nowrap", derniere)

    def test_agency_name_wraps_instead_of_being_truncated(self):
        regle = re.search(r"^\.agence__nom\s*\{([^}]*)\}", CSS, re.M).group(1)
        self.assertNotIn("text-overflow", regle)
        self.assertIn("overflow-wrap: anywhere", regle)

    def test_the_menu_script_closes_on_escape_restores_focus_and_marks_the_state(self):
        js = (BASE / "static" / "js" / "coque.js").read_text()
        for attendu in ('"Escape"', "aria-expanded", "inert", ".focus()"):
            self.assertIn(attendu, js)


class Formulaires(SimpleTestCase):
    def test_bare_controls_in_a_field_group_are_tall_enough_to_tap(self):
        regle = re.search(r"^\.champ-groupe > :is\(input, select, textarea\)[^{]*\{([^}]*)\}", CSS, re.M).group(1)
        self.assertIn("min-height: 2.875rem", regle)   # 46 px

    def test_inline_link_lists_have_tall_targets(self):
        self.assertIn("min-height: var(--cible-min)", re.search(r"^\.liste-inline a\s*\{([^}]*)\}", CSS, re.M).group(1))

    def test_dashboard_cards_clip_their_content(self):
        self.assertIn("overflow: hidden", re.search(r"^\.indicateur a\s*\{([^}]*)\}", CSS, re.M).group(1))


class Modales(SimpleTestCase):
    def test_dialogs_are_scrollable_and_bounded_by_the_viewport(self):
        regle = re.search(r"^\.modale, \.dialogue\s*\{([^}]*)\}", CSS, re.M).group(1)
        self.assertIn("max-height: calc(100dvh - 2rem)", regle)
        self.assertIn("overflow-y: auto", regle)

    def test_the_content_dialog_is_full_screen_on_a_phone(self):
        mobile = CSS[CSS.index("@media (max-width: 40rem)"):]
        regle = re.search(r"\.dialogue\s*\{([^}]*)\}", mobile).group(1)
        self.assertIn("height: 100%", regle)
        self.assertIn("max-width: 100%", regle)

    def test_the_dialog_script_relies_on_the_native_modal_for_focus_and_escape(self):
        self.assertIn("showModal()", (BASE / "static" / "js" / "modale.js").read_text())
