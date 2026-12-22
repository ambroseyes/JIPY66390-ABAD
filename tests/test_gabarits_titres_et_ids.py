"""UX-01 / UX-05 : garde générique sur les pages authentifiées de `comptes/` : un `<title>` ne contient que du texte,
chaque attribut `id` est unique, et la page d'organisation ne rend ses formulaires qu'une fois."""
import re
from collections import Counter

from django.http import HttpResponse
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from core.models import Role
from tests.test_balayage_inter_comptes import routes_a_parametres
from tests.test_droit_ecriture import utilisateur

TITRE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
IDENTIFIANT = re.compile(r'<[a-zA-Z][^>]*?\sid="([^"]+)"')
PAGES = ("comptes_organisation", "accounts_mon_compte", "comptes_evolution")


def titre_de(html: str) -> str:
    trouve = TITRE.search(html)
    return trouve.group(1) if trouve else ""


def identifiants_en_double(html: str) -> list[str]:
    return sorted(valeur for valeur, nombre in Counter(IDENTIFIANT.findall(html)).items() if nombre > 1)


class PagesDeComptesTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(utilisateur("gabarits", Role.GERANT))

    def corps(self, nom: str) -> str:
        reponse = self.client.get(reverse(nom))
        self.assertEqual(reponse.status_code, 200, nom)
        return reponse.content.decode()

    def test_every_title_is_plain_text(self):
        for nom in PAGES:
            with self.subTest(nom):
                titre = titre_de(self.corps(nom))
                self.assertTrue(titre.strip(), "titre vide")
                self.assertNotRegex(titre, r"[<>]")

    def test_no_id_attribute_appears_twice_in_a_page(self):
        for nom in PAGES:
            with self.subTest(nom):
                self.assertEqual(identifiants_en_double(self.corps(nom)), [])

    def test_the_organisation_page_renders_each_form_once_and_never_in_the_top_bar(self):
        corps = self.corps("comptes_organisation")
        self.assertEqual(corps.count("<h1"), 1)
        self.assertEqual(corps.count('id="depart"'), 1)
        self.assertEqual(corps.count(f'action="{reverse("comptes_quitter")}"'), 1)


# --- UX-05 étendu : TOUTES les routes GET sans paramètre qu'un gérant connecté peut afficher -----------------------------------------

FRAGMENTS_EXCLUS = ("admin", "logout", "deconnexion")   # l'administration (compte « staff »), la déconnexion (ferme la session du test)
# Anomalies connues, justifiées et datées : route -> (anomalie, raison, date). Liste FERMÉE : une anomalie nouvelle OU corrigée fait échouer le test.
ANOMALIES_CONNUES: dict[str, tuple[str, str, str]] = {}


def anomalies_de(adresse: str, reponse) -> list[str]:
    """Anomalies d'une page HTML : titre brut ou vide (document complet seulement ; un fragment n'a pas de titre) et attributs `id` en double."""
    html = reponse.content.decode("utf-8", "replace")
    trouvees = []
    if "<html" in html.lower():
        titre = titre_de(html)
        if not titre.strip():
            trouvees.append("titre vide")
        elif re.search(r"[<>]", titre):
            trouvees.append("titre brut")
    trouvees += [f"id en double {valeur}" for valeur in identifiants_en_double(html)]
    return [f"{adresse} : {anomalie}" for anomalie in trouvees]


class ToutesLesPagesDeGerantTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gerant = utilisateur("gabarits-toutes", Role.GERANT)
        cls.routes = [a for a, _ in routes_a_parametres(sans_parametre=True)[0] if not any(f in a for f in FRAGMENTS_EXCLUS)]

    def anomalies_relevees(self):
        relevees, pages = [], 0
        for adresse in self.routes:
            self.client.force_login(self.gerant)
            reponse = self.client.get("/" + adresse, follow=False)
            if reponse.status_code != 200 or "text/html" not in reponse.headers.get("Content-Type", "") or getattr(reponse, "streaming", False):
                continue
            pages += 1
            relevees += anomalies_de(adresse, reponse)
        return relevees, pages

    def test_the_extended_sweep_covers_most_routes(self):
        _, pages = self.anomalies_relevees()
        self.assertGreater(pages, 80, "trop peu de pages HTML jouées (mesuré : 92 sur 115 routes) : la garde ne prouverait rien")

    def test_every_page_has_a_plain_title_and_unique_ids_apart_from_the_dated_exceptions(self):
        relevees, _ = self.anomalies_relevees()
        connues = {f"{adresse} : {anomalie}" for adresse, (anomalie, _, _) in ANOMALIES_CONNUES.items()}
        self.assertEqual(sorted(relevees), sorted(connues), "anomalie nouvelle (à corriger) ou corrigée (à retirer de ANOMALIES_CONNUES)")


class DetecteurDAnomaliesTests(SimpleTestCase):
    """Le détecteur voit bien ce qu'il doit voir (sinon l'absence d'anomalie ne prouverait rien)."""

    @staticmethod
    def page(html):
        return HttpResponse(html)

    def test_it_reports_a_raw_title_an_empty_title_and_a_duplicated_id(self):
        self.assertEqual(anomalies_de("a", self.page("<html><title>Bien <b>1</b></title></html>")), ["a : titre brut"])
        self.assertEqual(anomalies_de("a", self.page("<html><title> </title></html>")), ["a : titre vide"])
        self.assertEqual(anomalies_de("a", self.page('<html><title>T</title><p id="x"></p><i id="x"></i></html>')), ["a : id en double x"])

    def test_it_accepts_a_clean_page_and_a_fragment_without_title(self):
        self.assertEqual(anomalies_de("a", self.page('<html><title>Ok</title><p id="x"></p></html>')), [])
        self.assertEqual(anomalies_de("a", self.page('<div id="x"></div>')), [])
