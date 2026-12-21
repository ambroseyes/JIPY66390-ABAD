"""Lot L3 : connexion et inscription sur les composants communs de Sérénité (une seule feuille, un seul système de formulaire).

Garde ce que le lot ajoute : bascule du mot de passe, saisie assistée (`autocomplete`), intitulés orientés tâche, acceptation des CGU non précochée,
panneau d'accroche réservé aux grands écrans, et l'absence de reste de l'ancienne identité « xi »."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from tests.juridique import cgu_publiee

TYPES = {"accounts_register_particulier": "Créez votre compte particulier", "accounts_register_pro": "Créez votre compte professionnel",
         "accounts_register_entrep": "Créez votre compte entreprise"}
RACINE = Path(settings.BASE_DIR)


@override_settings(PUBLIC_SIGNUP=True)
class ComposantsCommunsTests(TestCase):
    def setUp(self):
        cgu_publiee()
        user = User.objects.create_user("l3", "l3@example.com", "x")
        uid, jeton = urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)
        lien = self.client.get(reverse("password_reset_confirm", args=[uid, jeton]), follow=True)
        self.url_nouveau_mot_de_passe = lien.redirect_chain[-1][0]

    def test_every_password_field_of_the_access_pages_has_the_show_hide_toggle(self):
        pages = {reverse("accounts_login"): 1, self.url_nouveau_mot_de_passe: 2, **{reverse(nom): 2 for nom in TYPES}}
        for url, attendu in pages.items():
            with self.subTest(url):
                corps = self.client.get(url, follow=True).content.decode()
                self.assertEqual(corps.count('class="champ-mdp__bascule"'), attendu)
                self.assertEqual(corps.count('type="password"'), attendu)
                self.assertIn("js/formulaire.js", corps)             # sans ce script la bascule reste cachée : le champ fonctionne quand même

    def test_the_task_oriented_headings_and_submit_buttons(self):
        for nom, titre in TYPES.items():
            with self.subTest(nom):
                corps = self.client.get(reverse(nom)).content.decode()
                self.assertIn(f"<h1>{titre}</h1>", corps)
                self.assertIn(">Créer mon compte</button>", corps)
                self.assertNotIn(">Terminer</button>", corps)
                self.assertNotIn("étape 02", corps.lower())
        self.assertIn(">Se connecter</button>", self.client.get(reverse("accounts_login")).content.decode())

    def test_the_browser_is_told_what_each_signup_field_expects(self):
        corps = self.client.get(reverse("accounts_register_particulier")).content.decode()
        attendus = {"prenom": "given-name", "nom": "family-name", "email": "email", "password": "new-password", "password2": "new-password",
                    "numero_tel1": "tel", "code_postal": "postal-code", "adresse": "address-line1", "cplt_adresse": "address-line2"}
        for champ, valeur in attendus.items():
            with self.subTest(champ):
                balise = re.search(r'<(?:input|textarea)\b[^>]*\bname="%s"[^>]*>' % champ, corps).group(0)
                self.assertIn(f'autocomplete="{valeur}"', balise)
        login = self.client.get(reverse("accounts_login")).content.decode()
        self.assertIn('autocomplete="username"', login)
        self.assertIn('autocomplete="current-password"', login)

    def test_the_terms_box_is_not_ticked_and_carries_the_version_and_fingerprint_shown(self):
        for nom in TYPES:
            with self.subTest(nom):
                corps = self.client.get(reverse(nom)).content.decode()
                case = re.search(r'<input type="checkbox"[^>]*name="accepte_cgu"[^>]*>', corps).group(0)
                self.assertNotIn("checked", case)
                self.assertIn('name="version_cgu"', corps)
                self.assertIn('name="empreinte_cgu"', corps)
                self.assertRegex(corps, r'<label class="case-label" for="accepte-cgu">')

    def test_a_refused_signup_keeps_what_was_typed_and_explains_the_missing_acceptance(self):
        donnees = {"email": "nouveau@example.com", "password": "UnMotDePasse!2026x", "password2": "UnMotDePasse!2026x", "prenom": "Camille", "nom": "Durand"}
        page = self.client.post(reverse("accounts_register_particulier"), donnees)
        self.assertEqual(page.status_code, 200)
        corps = page.content.decode()
        self.assertIn('value="Camille"', corps)
        self.assertIn('value="nouveau@example.com"', corps)
        self.assertIn('data-resume-erreurs', corps)
        self.assertFalse(User.objects.filter(email="nouveau@example.com").exists())

    def test_the_marketing_panel_is_a_big_screen_only_aside_and_the_form_comes_first_in_the_source_of_a_small_screen(self):
        corps = self.client.get(reverse("accounts_login")).content.decode()
        self.assertIn('<aside class="acces__panneau">', corps)
        css = (RACINE / "static" / "css" / "serenity.css").read_text()
        self.assertRegex(css, r"\.acces__panneau \{ display: none; \}")                    # masqué par défaut : petit écran sans illustration
        self.assertRegex(css, r"@media \(min-width: 48rem\) \{[^@]*\.acces__panneau \{ display: block;")

    def test_the_legal_documents_use_the_single_column_layout_without_the_panel(self):
        corps = self.client.get(reverse("conditions_generales")).content.decode()
        self.assertNotIn("acces__panneau", corps)
        self.assertIn("acces--seul", corps)

    def test_the_type_choice_hides_the_panel_to_leave_room_for_the_three_cards(self):
        corps = self.client.get(reverse("accounts_register_index")).content.decode()
        self.assertIn("acces--large", corps)
        self.assertEqual(corps.count('class="carte types-compte__type"'), 3)

    def test_a_new_password_shows_its_rules_as_readable_text_not_escaped_markup(self):
        corps = self.client.get(self.url_nouveau_mot_de_passe, follow=True).content.decode()
        self.assertNotIn("&lt;ul&gt;", corps)
        self.assertNotIn("&lt;li&gt;", corps)
        self.assertRegex(corps, r'<p class="aide-champ" id="aide-new_password1">[^<]*\w')


class AucunResteDeLAncienneIdentiteTests(SimpleTestCase):
    def test_no_template_or_script_refers_to_the_retired_xi_system(self):
        fichiers = [*RACINE.glob("**/templates/**/*.html"), *(RACINE / "static" / "js").glob("*.js"), *(RACINE / "accounts" / "static" / "js").glob("*.js")]
        fichiers = [f for f in fichiers if ".venv" not in f.parts and "staticfiles" not in f.parts and "XXL-LOCKIMMO_UI_Premium_V2" not in f.parts]
        # La page statique de réinitialisation, non routée, est la dernière trace de l'ancien habillage : elle est signalée au lot de nettoyage.
        orphelins = {"reinitialisation-du-mot-de-passe.html"}
        trouves = [str(f.relative_to(RACINE)) for f in fichiers if f.name not in orphelins and re.search(r"\bxi-|xxl-ancien|base_accounts", f.read_text(encoding="utf-8"))]
        self.assertEqual(trouves, [])

    def test_the_access_shell_loads_only_the_application_brand_and_access_stylesheets_and_the_application_font(self):
        html = (RACINE / "templates" / "base_acces.html").read_text()
        feuilles = re.findall(r'<link rel="stylesheet" href="\{% static \'([^\']+)\' %\}"(?! media="print")', html)
        self.assertEqual(feuilles, ["css/serenity.css", "xxl/brand.css", "css/design-system/acces.css"])
        self.assertIn("inter-latin-variable.woff2", html)


class StabiliteDeLaMiseEnPageTests(SimpleTestCase):
    def test_the_password_toggle_keeps_its_place_before_the_script_enables_it(self):
        """Mesuré dans Chrome : le bouton « Afficher le mot de passe » apparaissait après le chargement et poussait le formulaire de 48 px (CLS 0,055)."""
        css = (Path(settings.BASE_DIR) / "static" / "css" / "serenity.css").read_text()
        regle = re.search(r"\.champ-mdp__bascule\[hidden\] \{([^}]*)\}", css).group(1)
        self.assertIn("visibility: hidden", regle)
        self.assertNotIn("display: none", regle)
