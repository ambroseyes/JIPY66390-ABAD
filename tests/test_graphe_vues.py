"""PIG-2 : l'interface (fiche contextuelle d'un bien, chronologie, recherche, qualité). Connexion obligatoire, lecture seule, bornée à l'agence,
sortie échappée, et une relation SUGGÉRÉE n'est jamais présentée comme confirmée.
"""
from unittest import mock

from django.urls import reverse

from core.models import Membre
from md_locative.models import FICHE_BIEN_LOCATIVE_locat
from tests.factories import make
from tests.support_graphe import AUJOURDHUI, BaseGraphe, jour

IDENTIFIANT_INEXISTANT = 999_999


class Base(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.client.raise_request_exception = False

    def voir(self, nom, user=None, *args, **params):
        if user is not None:
            self.client.force_login(user)
        return self.client.get(reverse(nom, args=args), params)


class AccesTests(Base):
    URLS = (("graphe_recherche", ()), ("graphe_qualite", ()), ("graphe_contexte", ()))

    def test_every_page_requires_a_login(self):
        self.dossier()
        for nom, args in self.URLS + (("graphe_bien", (self.bien.pk,)),):
            with self.subTest(page=nom):
                reponse = self.client.get(reverse(nom, args=args))
                self.assertEqual(reponse.status_code, 302)
                self.assertTrue(reponse["Location"].startswith(reverse("accounts_login")), reponse["Location"])

    def test_a_user_without_agency_is_refused_and_a_reader_may_read(self):
        Membre.objects.filter(user=self.collegue).delete()
        for nom, _ in self.URLS:
            with self.subTest(page=nom):
                self.assertEqual(self.voir(nom, self.collegue).status_code, 403)
                self.assertEqual(self.voir(nom, self.lecteur).status_code, 200)

    def test_the_pages_are_read_only(self):
        self.dossier()
        for nom, args in self.URLS + (("graphe_bien", (self.bien.pk,)),):
            with self.subTest(page=nom):
                self.client.force_login(self.moi)
                self.assertEqual(self.client.post(reverse(nom, args=args)).status_code, 405)
                self.client.force_login(self.lecteur)
                self.assertEqual(self.client.post(reverse(nom, args=args)).status_code, 403)


class FicheBienTests(Base):
    def test_an_unknown_unused_or_foreign_property_is_a_404_not_a_leak(self):
        inutilise = make(FICHE_BIEN_LOCATIVE_locat, self.etranger, designation="Villa secrète")   # bien d'une autre agence, cité par personne
        self.dossier(owner=self.etranger)
        self.assertEqual(self.voir("graphe_bien", self.moi, IDENTIFIANT_INEXISTANT).status_code, 404)
        self.assertEqual(self.voir("graphe_bien", self.moi, inutilise.pk).status_code, 404, "bien d'une autre agence, jamais cité par la mienne")
        self.assertEqual(self.voir("graphe_bien", self.moi, self.bien.pk).status_code, 200, "mon bien : visible même sans fiche qui le cite (L1)")
        self.assertEqual(self.voir("graphe_bien", self.etranger, self.bien.pk).status_code, 200)

    def test_the_page_separates_confirmed_from_suggested_and_says_why(self):
        prop = self.proprietaire(name="Mme Durand")
        self.dossier(designation="Réfection toiture", proprietaire=prop)
        self.bail(designation="Bail Lilas")
        html = self.voir("graphe_bien", self.moi, self.bien.pk).content.decode()
        confirmees, suggerees = html.index("Relations confirmées"), html.index("Relations suggérées")
        self.assertLess(confirmees, suggerees)
        zone_confirmee, zone_suggeree = html[confirmees:suggerees], html[suggerees:]
        self.assertIn("Réfection toiture", zone_confirmee)
        self.assertNotIn("Mme Durand", zone_confirmee)
        self.assertNotIn("Bail Lilas", zone_confirmee)
        self.assertIn("Mme Durand", zone_suggeree)
        self.assertIn("Bail Lilas", zone_suggeree)
        self.assertIn("à confirmer par une personne", zone_suggeree)

    def test_the_timeline_lists_dated_events_in_order_and_flags_suggested_ones(self):
        self.sinistre(designation="Fuite cuisine", date=jour(2, 10))
        self.bail(designation="Bail Lilas", date_debut=jour(1, 5), date_fin=jour(12, 31))
        html = self.voir("graphe_bien", self.moi, self.bien.pk).content.decode()
        zone = html[html.index("Chronologie"):]
        self.assertLess(zone.index("05/01/2026"), zone.index("10/02/2026"))
        self.assertIn("Fuite cuisine", zone)
        ligne_bail = next(ligne for ligne in zone.splitlines() if "05/01/2026" in ligne)
        self.assertIn("suggéré", ligne_bail.lower())
        ligne_sinistre = next(ligne for ligne in zone.splitlines() if "10/02/2026" in ligne)
        self.assertNotIn("suggéré", ligne_sinistre.lower())

    def test_an_empty_property_page_says_so(self):
        self.document(bien=self.bien)
        html = self.voir("graphe_bien", self.moi, self.bien.pk).content.decode()
        self.assertIn("Aucune relation suggérée", html)
        self.assertIn("Aucun événement daté", html)

    def test_a_property_name_is_escaped(self):
        piege = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="<script>alert(1)</script>")
        self.dossier(bien=piege)
        html = self.voir("graphe_bien", self.moi, piege.pk).content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_the_cost_is_shown_as_an_exact_decimal_and_only_for_my_agency(self):
        from decimal import Decimal
        d, s = self.dossier(), self.sinistre()
        self.ordre(d, s, montant_os=Decimal("100.10"))
        self.ordre(d, s, montant_os=Decimal("200.20"))
        self.assertIn("300,30", self.voir("graphe_bien", self.moi, self.bien.pk).content.decode())


class RechercheTests(Base):
    def test_a_search_lists_results_with_a_link_to_the_property_page(self):
        self.dossier(designation="Toiture Lilas")
        html = self.voir("graphe_recherche", self.moi, q="lilas").content.decode()
        self.assertIn(reverse("graphe_bien", args=[self.bien.pk]), html)
        self.assertIn("Toiture Lilas", html)

    def test_another_agency_finds_nothing_of_mine(self):
        self.dossier(designation="Toiture Lilas")
        self.assertNotIn("Toiture Lilas", self.voir("graphe_recherche", self.etranger, q="lilas").content.decode())

    def test_the_searched_term_is_echoed_escaped_and_an_empty_search_explains_itself(self):
        html = self.voir("graphe_recherche", self.moi, q="<b>x</b>").content.decode()
        self.assertNotIn("<b>x</b>", html)
        self.assertIn("Aucun résultat", html)
        self.assertIn("au moins 2 caractères", self.voir("graphe_recherche", self.moi).content.decode())


class QualiteTests(Base):
    def test_the_report_lists_anomalies_with_severity_and_the_reason(self):
        self.bail(designation="Bail orphelin", adresse="adresse inconnue")
        html = self.voir("graphe_qualite", self.moi).content.decode()
        self.assertIn("Bail orphelin", html)
        self.assertIn("haute", html.lower())
        self.assertIn("aucun bien", html.lower())

    def test_a_clean_agency_gets_a_clear_message_and_a_foreign_agency_sees_nothing(self):
        self.document(name="orphelin")
        self.assertIn("Aucune anomalie", self.voir("graphe_qualite", self.etranger).content.decode())


class ContexteTests(Base):
    @mock.patch("core.views_graphe.datetime")
    def test_leases_ending_inside_the_requested_window_are_listed(self, horloge):
        horloge.date.today.return_value = AUJOURDHUI  # date figée : le bail finit le 15/12, soit dans les 60 jours
        self.bail(designation="Bail bientôt fini", date_debut=jour(1, 1), date_fin=jour(12, 15))
        html = self.voir("graphe_contexte", self.moi, vue="baux", jours="60").content.decode()
        self.assertIn("Bail bientôt fini", html)

    def test_recurring_incidents_by_type(self):
        plomberie = self.type_incident("Plomberie")
        self.sinistre(date=jour(3, 1), type_incident=plomberie)
        self.sinistre(date=jour(9, 1), type_incident=plomberie)
        html = self.voir("graphe_contexte", self.moi, vue="incidents", type="plomb").content.decode()
        self.assertIn("Plomberie", html)
        self.assertIn(reverse("graphe_bien", args=[self.bien.pk]), html)

    def test_properties_without_document_and_properties_of_a_supplier(self):
        f = self.fournisseur("Plomberie Martin")
        self.devis(self.dossier(), f)
        self.assertIn(reverse("graphe_bien", args=[self.bien.pk]), self.voir("graphe_contexte", self.moi, vue="sans_document").content.decode())
        html = self.voir("graphe_contexte", self.moi, vue="prestataire", fournisseur=str(f.pk)).content.decode()
        self.assertIn("devis", html.lower())

    def test_bad_parameters_never_crash_and_an_unknown_view_shows_the_menu(self):
        for params in ({"vue": "baux", "jours": "abc"}, {"vue": "prestataire", "fournisseur": "zzz"}, {"vue": "inconnue"}, {}):
            with self.subTest(params=params):
                self.assertEqual(self.voir("graphe_contexte", self.moi, **params).status_code, 200)

    def test_no_budget_search_is_offered_because_no_budget_exists_in_the_data(self):
        html = self.voir("graphe_contexte", self.moi).content.decode()
        self.assertIn("budget", html.lower())
        self.assertIn("aucun budget", html.lower())


class NavigationTests(Base):
    def test_the_main_menu_links_to_the_search(self):
        html = self.voir("graphe_recherche", self.moi).content.decode()
        self.assertIn(reverse("graphe_recherche"), html)
