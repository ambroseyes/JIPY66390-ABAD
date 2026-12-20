"""UI-1 : la navigation est organisée autour des activités, pas d'une liste de modèles.

Six groupes d'activité et trois liens d'usage (compte, équipe pour le gérant, aide), au lieu de quatorze liens plats. Les écrans du groupe actif s'imbriquent
sous lui dans la barre latérale. Tout écran d'avant reste atteignable. La structure est une donnée testée : un écran qui utiliserait une clé de menu inconnue fait échouer
le test de dérive.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import AnonymousUser, User
from django.template import Context, Template
from django.test import RequestFactory, TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from core.navigation import CLES_CONNUES, GROUPES, UTILITAIRES, construire_navigation

# Les quatorze destinations de l'ancien menu plat : aucune ne doit devenir inatteignable.
ANCIENNES_DESTINATIONS = ("index_annones", "index_reg", "index_TRAVAUX", "index_GED", "liste_locataires", "graphe_recherche", "liste_baux",
                          "liste_echeances_conformite", "list_prets", "index_md_comptable", "index_EXTRANET", "accounts_mon_compte",
                          "equipe_membres", "aide")


class Liens(HTMLParser):
    """Liens (href, texte, aria-current) d'un fragment, regroupés par zone <nav aria-label=...>."""

    def __init__(self):
        super().__init__()
        self.zones, self._zone, self._lien = {}, None, None
        self._pile = []     # une entrée par <ul> ouvert : la zone à rétablir à sa fermeture (None s'il n'ouvre pas de zone)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "ul":
            etiquette = attrs.get("aria-label")
            self._pile.append((self._zone,) if etiquette else None)
            if etiquette:                  # écrans du groupe actif, imbriqués sous lui dans la barre latérale
                self._zone = etiquette
                self.zones.setdefault(self._zone, [])
        elif tag == "nav":
            self._zone = attrs.get("aria-label", "")
            self.zones.setdefault(self._zone, [])
        elif tag == "a" and self._zone is not None:
            self._lien = {"href": attrs.get("href"), "texte": "", "courant": attrs.get("aria-current") == "page"}
            self.zones[self._zone].append(self._lien)

    def handle_data(self, data):
        if self._lien is not None:
            self._lien["texte"] += data

    def handle_endtag(self, tag):
        if tag == "a":
            self._lien = None
        elif tag == "ul":
            precedent = self._pile.pop() if self._pile else None
            if precedent:
                self._zone = precedent[0]
        elif tag == "nav":
            self._zone = None


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.gerant = self.membre("gerant", Role.GERANT)
        self.collab = self.membre("collab", Role.COLLABORATEUR)

    def membre(self, nom, role):
        user = User.objects.create_user(nom, f"{nom}@x.fr")
        Membre.objects.filter(user=user).update(organisation=self.agence, role=role)
        return user

    def rendre(self, user, nav_actif=None):
        requete = RequestFactory().get("/")
        requete.user = user
        html = Template("{% load navigation %}{% menu_principal %}").render(Context({"request": requete, "user": user, "nav_actif": nav_actif}))
        analyseur = Liens()
        analyseur.feed(html)
        return html, analyseur.zones

    def rendre_barre_haute(self, user):
        requete = RequestFactory().get("/")
        requete.user = user
        return Template("{% load navigation %}{% barre_haute %}").render(Context({"request": requete, "user": user}))


class StructureTests(Base):
    def test_there_are_few_top_level_entries_instead_of_fourteen_flat_links(self):
        _, zones = self.rendre(self.gerant, "accueil")
        principal = zones["Navigation principale"]
        self.assertLessEqual(len(principal), 10)
        self.assertEqual(len(GROUPES), 6)
        self.assertLess(len(principal), len(ANCIENNES_DESTINATIONS) - 3)

    def test_every_former_destination_is_still_reachable_from_the_group_it_belongs_to(self):
        atteignables = set()
        for groupe in GROUPES:
            for entree in groupe.entrees or ():
                _, zones = self.rendre(self.gerant, entree.cle)
                atteignables |= {lien["href"] for lien in sum(zones.values(), [])}
        _, zones = self.rendre(self.gerant, "accueil")
        atteignables |= {lien["href"] for lien in sum(zones.values(), [])}
        for nom in ANCIENNES_DESTINATIONS:
            with self.subTest(destination=nom):
                self.assertIn(reverse(nom), atteignables)

    def test_the_secondary_bar_lists_every_screen_of_the_active_group_and_marks_the_current_one(self):
        for groupe in GROUPES:
            for entree in groupe.entrees if len(groupe.entrees) > 1 else ():
                with self.subTest(groupe=groupe.cle, ecran=entree.cle):
                    _, zones = self.rendre(self.gerant, entree.cle)
                    (secondaire,) = [liens for nom, liens in zones.items() if nom.startswith("Section")]
                    self.assertEqual([lien["href"] for lien in secondaire], [reverse(e.url_name) for e in groupe.entrees])
                    self.assertEqual([lien["texte"].strip() for lien in secondaire if lien["courant"]], [entree.libelle])

    def test_exactly_one_primary_entry_is_current_and_it_is_the_group_of_the_screen(self):
        _, zones = self.rendre(self.gerant, "baux")
        courants = [lien["texte"].strip() for lien in zones["Navigation principale"] if lien["courant"]]
        self.assertEqual(courants, ["Location"])

    def test_home_and_single_screen_groups_show_no_secondary_bar(self):
        # L'accueil est toujours sans barre secondaire ; un groupe à un seul écran aussi s'il en existe (il peut ne plus y en avoir : D-IAM-8 a ajouté un écran à « Travaux »).
        seuls = [groupe for groupe in GROUPES if len(groupe.entrees) == 1]
        for cle in ["accueil", *(groupe.entrees[0].cle for groupe in seuls)]:
            with self.subTest(ecran=cle):
                _, zones = self.rendre(self.gerant, cle)
                self.assertEqual([nom for nom in zones if nom.startswith("Section")], [])

    def test_an_unknown_or_missing_screen_key_renders_the_menu_with_nothing_current(self):
        for cle in (None, "inconnu"):
            with self.subTest(cle=cle):
                _, zones = self.rendre(self.gerant, cle)
                self.assertEqual([lien for lien in zones["Navigation principale"] if lien["courant"]], [])
                self.assertEqual([nom for nom in zones if nom.startswith("Section")], [])


class DroitsEtAccessibiliteTests(Base):
    def test_the_team_screen_is_offered_to_the_manager_only(self):
        for user, attendu in ((self.gerant, True), (self.collab, False)):
            with self.subTest(user=user.username):
                _, zones = self.rendre(user, "accueil")
                hrefs = {lien["href"] for lien in zones["Navigation principale"]}
                self.assertEqual(reverse("equipe_membres") in hrefs, attendu)

    def test_account_and_help_are_always_offered_and_nothing_is_rendered_for_a_visitor(self):
        _, zones = self.rendre(self.collab, "accueil")
        hrefs = {lien["href"] for lien in zones["Navigation principale"]}
        self.assertTrue({reverse("accounts_mon_compte"), reverse("aide")} <= hrefs)
        html, _ = self.rendre(AnonymousUser(), "accueil")
        self.assertEqual(html.strip(), "")

    def test_every_navigation_landmark_has_its_own_distinct_label_and_every_link_has_text(self):
        _, zones = self.rendre(self.gerant, "baux")
        self.assertEqual(len(zones), len(set(zones)))
        self.assertTrue(all(nom for nom in zones))
        for lien in sum(zones.values(), []):
            self.assertTrue(lien["texte"].strip(), lien)

    def test_a_global_search_form_is_labelled_and_posts_nowhere(self):
        html = self.rendre_barre_haute(self.gerant)
        self.assertIn('role="search"', html)
        self.assertIn(f'action="{reverse("graphe_recherche")}"', html)
        self.assertIn('method="get"', html)
        self.assertRegex(html, r'<label[^>]*for="recherche-globale"')
        self.assertRegex(html, r'<input[^>]*id="recherche-globale"[^>]*name="q"')

    def test_a_full_page_keeps_the_skip_link_the_main_landmark_and_the_new_menu(self):
        self.client.force_login(self.gerant)
        html = self.client.get(reverse("index_annones")).content.decode()
        self.assertIn('href="#contenu"', html)
        self.assertIn('<main id="contenu"', html)
        self.assertIn('aria-label="Navigation principale"', html)
        self.assertEqual(html.count("<nav"), 1, "accueil : un seul repère de navigation, pas de barre secondaire")
        self.assertIn('name="viewport"', html)


class DeriveTests(TestCase):
    def test_every_menu_key_used_by_a_screen_belongs_to_the_navigation(self):
        racine = Path(settings.BASE_DIR)
        utilisees = set()
        for chemin in list(racine.glob("*/views*.py")) + list(racine.glob("*/*.py")):
            if ".venv" in chemin.parts or "tests" in chemin.parts or "migrations" in chemin.parts:
                continue
            texte = chemin.read_text(encoding="utf-8")
            utilisees |= set(re.findall(r"""nav_actif["']?\s*[:=]\s*["']([a-z_]+)["']""", texte))
            utilisees |= set(re.findall(r"""\bNAV\s*=\s*["']([a-z_]+)["']""", texte))
        self.assertTrue(utilisees, "le test ne vérifierait rien")
        self.assertEqual(utilisees - CLES_CONNUES, set(), "clé de menu inconnue : l'écran n'aurait aucun repère actif")

    def test_the_known_keys_are_exactly_the_group_screens_plus_home_and_utilities(self):
        attendues = {entree.cle for groupe in GROUPES for entree in groupe.entrees} | {"accueil"} | {u.cle for u in UTILITAIRES}
        self.assertEqual(CLES_CONNUES, attendues)

    def test_a_screen_key_belongs_to_at_most_one_group_and_every_route_exists(self):
        cles = [entree.cle for groupe in GROUPES for entree in groupe.entrees]
        self.assertEqual(len(cles), len(set(cles)))
        for groupe in GROUPES:
            for entree in groupe.entrees:
                with self.subTest(ecran=entree.cle):
                    self.assertTrue(reverse(entree.url_name))

    def test_the_navigation_builder_returns_plain_data_for_the_template(self):
        navigation = construire_navigation(User.objects.create_user("x", "x@x.fr"), "baux")
        self.assertEqual(navigation.groupe_actif.cle, "location")
        self.assertEqual(navigation.entree_active.cle, "baux")


class FeuilleDeStyleTests(TestCase):
    def test_the_new_components_adapt_to_narrow_screens_and_keep_reduced_motion(self):
        css = (Path(settings.BASE_DIR) / "static" / "css" / "serenity.css").read_text(encoding="utf-8")
        etroit = css.split("@media (max-width: 47.99rem)", 1)[1].split("@media (prefers-reduced-motion", 1)[0]    # petit écran et écran étroit
        for composant in (".recherche-globale", ".indicateurs"):
            with self.subTest(composant=composant):
                self.assertIn(composant, css)
                self.assertIn(composant, etroit, f"{composant} n'a pas de règle pour les écrans étroits")
        self.assertIn("prefers-reduced-motion: reduce", css)

    def test_every_clickable_component_keeps_the_minimum_touch_target(self):
        css = (Path(settings.BASE_DIR) / "static" / "css" / "serenity.css").read_text(encoding="utf-8")
        for composant in (".lien-menu", ".nav-locale a", ".indicateur a", ".recherche-globale input"):
            with self.subTest(composant=composant):
                bloc = css.split(composant + " {", 1)[1].split("}", 1)[0]
                self.assertIn("var(--cible-min)", bloc)
