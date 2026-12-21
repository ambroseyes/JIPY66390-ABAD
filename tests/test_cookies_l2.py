"""UI-03 : cookies et traceurs. Inventaire réel : aucun traceur soumis au consentement, donc aucune bannière (voir docs/livraison/avancement/L2-ui.md).

Ce test garde cette conclusion : tant qu'il passe, une bannière serait factice. Il échoue si une page servie charge une ressource d'un autre domaine
(script, feuille de style, image, cadre, import CSS) ou pose un cookie hors de la liste strictement nécessaire (session, protection CSRF).
Si ce test doit changer, il faut d'abord inventorier le traceur, puis construire le choix Accepter / Refuser / Personnaliser (UI-03 rouvert)."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from tests.juridique import cgu_publiee

COOKIES_NECESSAIRES = {"csrftoken", "sessionid"}
RESSOURCE_EXTERNE = re.compile(r"""<(?:script|link|img|iframe|source|video|audio|embed|object)\b[^>]*\b(?:src|href|srcset|data)\s*=\s*["']\s*(?:https?:)?//""", re.I)
IMPORT_EXTERNE = re.compile(r"""@import\s+(?:url\()?["']?(?:https?:)?//""", re.I)
TRACEURS_CONNUS = re.compile(r"googletagmanager|google-analytics|gtag\(|fbq\(|hotjar|matomo|plausible|connect\.facebook|platform\.twitter|youtube\.com/embed|document\.cookie", re.I)


class AucunTraceurTests(TestCase):
    def setUp(self):
        cgu_publiee()
        self.pages_publiques = [reverse(n) for n in ("accounts_login", "accounts_register_index", "conditions_generales", "politique_cookies")]

    def pages_servies(self):
        for adresse in self.pages_publiques:
            yield adresse, self.client.get(adresse)
        self.client.force_login(User.objects.create_user("cookies-l2", "c@example.com", "x"))
        for adresse in (reverse("index_annones"), reverse("aide"), reverse("accounts_mon_compte")):
            yield adresse, self.client.get(adresse, follow=True)

    def test_no_served_page_loads_a_resource_from_another_domain_or_a_known_tracker(self):
        for adresse, reponse in self.pages_servies():
            html = reponse.content.decode()
            with self.subTest(adresse):
                self.assertEqual(reponse.status_code, 200)
                self.assertIsNone(RESSOURCE_EXTERNE.search(html))
                self.assertIsNone(TRACEURS_CONNUS.search(html))

    def test_the_stylesheets_and_scripts_the_pages_link_do_not_import_external_resources_either(self):
        racine = Path(settings.BASE_DIR) / "static"
        for fichier in [*racine.glob("css/**/*.css"), *racine.glob("xxl/*.css"), *racine.glob("js/*.js")]:
            texte = fichier.read_text(errors="ignore")
            with self.subTest(fichier.name):
                self.assertIsNone(IMPORT_EXTERNE.search(texte))
                self.assertIsNone(TRACEURS_CONNUS.search(texte))

    def test_only_strictly_necessary_cookies_are_ever_set(self):
        for adresse, reponse in self.pages_servies():
            with self.subTest(adresse):
                self.assertLessEqual(set(reponse.cookies), COOKIES_NECESSAIRES)

    def test_no_consent_banner_is_rendered_without_a_tracker(self):
        html = self.client.get(reverse("accounts_login")).content.decode().lower()
        self.assertNotIn("tout accepter", html)
        self.assertNotIn("tout refuser", html)
