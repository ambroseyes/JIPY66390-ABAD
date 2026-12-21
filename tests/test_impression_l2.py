"""UI-05 : impression. Étant donné une page en mode sombre, Quand on l'imprime, Alors la feuille d'impression redonne un fond clair, masque la navigation et les
contrôles, et ne laisse aucun défilement local couper le contenu. Le fichier est chargé par les deux gabarits de base, pour le seul média `print`."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

RACINE = Path(settings.BASE_DIR)
CSS = (RACINE / "static" / "css" / "design-system" / "impression.css").read_text()
LIEN = re.compile(r'<link rel="stylesheet" href="\{% static \'css/design-system/impression\.css\' %\}" media="print">')


class FeuilleImpressionTests(SimpleTestCase):
    def test_both_base_templates_load_it_for_print_only(self):
        for gabarit in ("base_app.html", "base_acces.html"):
            with self.subTest(gabarit):
                self.assertRegex((RACINE / "templates" / gabarit).read_text(), LIEN)

    def test_the_dark_theme_is_overridden_by_light_neutral_tokens(self):
        self.assertIn(":root:root:root", CSS)
        for jeton in ("--couleur-fond", "--couleur-surface", "--couleur-texte", "--couleur-bordure"):
            self.assertRegex(CSS, rf"{jeton}:\s*#")
        self.assertIn("color-scheme: light", CSS)

    def test_navigation_and_controls_are_hidden(self):
        for selecteur in (".barre-laterale", ".barre-haute", ".choix-theme", ".pied-institutionnel__reseaux", ".lien-evitement", ".voile"):
            self.assertIn(selecteur, CSS)
        self.assertRegex(CSS, r"display:\s*none")

    def test_local_scroll_regions_do_not_cut_the_printed_content(self):
        self.assertRegex(CSS, r"\.texte-defilant[^}]*max-height:\s*none")
