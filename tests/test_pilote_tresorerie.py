"""L1 pilote, INV-04 : trésorerie prévisionnelle en lecture seule — encaissé, attendu et arriéré SÉPARÉS, hypothèse explicite, aucun double compte.

Chaque euro d'une échéance est soit déjà encaissé (mouvement du journal), soit attendu (échéance non échue), soit arriéré (échue, non soldée) :
encaissé + attendu/arriéré d'une même échéance = son montant. L'hypothèse de recouvrement ne change jamais l'arriéré lui-même, seulement la projection.
"""
import datetime
from decimal import Decimal

from unittest import mock

from django.urls import reverse

from core.models import Membre, Organisation, Role
from md_locative.models import EcheanceLoyer, MouvementLoyer
from md_locative.reglements import ReglementRefuseError, enregistrer_reglement, releve
from md_locative.tresorerie import previsionnel
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour, membre

AUJOURDHUI = datetime.date(2026, 12, 15)
DEBUT, FIN = jour(10, 1), jour(12, 31)


class BaseTreso(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.bail_a = self.bail()
        self.octobre = self.echeance(self.bail_a, 1, jour(10, 1))
        self.decembre = self.echeance(self.bail_a, 2, jour(12, 20))
        self.janvier = self.echeance(self.bail_a, 3, jour(1, 5, 2027))
        enregistrer_reglement(self.octobre.pk, Decimal("800.00"), jour(11, 5), "banque-001", self.moi, AUJOURDHUI)

    def echeance(self, bail, numero, date, montant="1250.00", owner=None):
        return make(EcheanceLoyer, owner or self.moi, bail=bail, numero=numero, montant=Decimal(montant), montant_regle=Decimal("0.00"), date_echeance=date)

    def calcul(self, **filtres):
        return previsionnel(self.moi, DEBUT, FIN, AUJOURDHUI, **filtres)


class CalculTests(BaseTreso):
    def test_cashed_expected_and_arrears_are_three_separate_figures(self):
        t = self.calcul()
        self.assertEqual((t.encaisse, t.attendu, t.arriere), (Decimal("800.00"), Decimal("1250.00"), Decimal("450.00")))

    def test_no_double_count_each_due_date_is_split_exactly_once(self):
        t = self.calcul()
        du = sum((e.montant for e in (self.octobre, self.decembre)), Decimal("0"))
        self.assertEqual(t.encaisse + t.attendu + t.arriere, du)

    def test_the_hypothesis_only_changes_the_projection_never_the_arrears(self):
        sans = self.calcul()
        avec = self.calcul(hypothese_recouvrement=Decimal("50"))
        self.assertEqual(avec.arriere, sans.arriere)
        self.assertEqual((sans.arriere_suppose, avec.arriere_suppose), (Decimal("0.00"), Decimal("225.00")))
        self.assertEqual((sans.projection, avec.projection), (Decimal("2050.00"), Decimal("2275.00")))

    def test_an_invalid_hypothesis_is_refused(self):
        for valeur in (Decimal("-1"), Decimal("101"), Decimal("NaN")):
            with self.assertRaises(ReglementRefuseError):
                self.calcul(hypothese_recouvrement=valeur)

    def test_the_period_filters_the_due_dates_and_the_value_dates(self):
        t = previsionnel(self.moi, jour(12, 1), jour(12, 31), AUJOURDHUI)
        self.assertEqual((t.encaisse, t.attendu, t.arriere), (Decimal("0.00"), Decimal("1250.00"), Decimal("0.00")))

    def test_the_cashed_amount_matches_the_existing_statement_for_the_same_period(self):
        t = self.calcul()
        self.assertEqual(t.encaisse, releve(self.moi, DEBUT, FIN).net)

    def test_a_cancellation_lowers_the_cashed_amount_and_raises_the_arrears(self):
        from md_locative.reglements import annuler_reglement
        mouvement = MouvementLoyer.objects.get(cle_idempotence="banque-001")
        annuler_reglement(mouvement.pk, "rejet", self.moi)
        t = self.calcul()
        self.assertEqual((t.encaisse, t.arriere), (Decimal("0.00"), Decimal("1250.00")))

    def test_the_other_agency_amounts_never_enter_the_figures(self):
        bail_b = self.bail(self.etranger, adresse="9 avenue B")
        self.echeance(bail_b, 1, jour(10, 1), "999.00", owner=self.etranger)
        t = self.calcul()
        self.assertEqual(t.arriere, Decimal("450.00"))

    def test_filtering_on_a_property_keeps_only_the_leases_matching_its_address(self):
        autre_bail = self.bail(adresse="3 rue Autre", designation="autre bail")
        self.echeance(autre_bail, 1, jour(11, 1), "700.00")
        self.assertEqual(self.calcul().arriere, Decimal("1150.00"))
        t = self.calcul(bien=self.bien)
        self.assertEqual(t.arriere, Decimal("450.00"))
        self.assertTrue(t.bien_par_adresse)       # relation par adresse : annoncée comme suggérée, jamais comme un fait

    def test_a_property_of_another_agency_is_refused(self):
        with self.assertRaises(ReglementRefuseError):
            previsionnel(self.etranger, DEBUT, FIN, AUJOURDHUI, bien=self.bien)

    def test_the_monthly_detail_adds_up_to_the_totals(self):
        t = self.calcul()
        self.assertEqual(sum((m.encaisse for m in t.mois), Decimal("0")), t.encaisse)
        self.assertEqual(sum((m.attendu for m in t.mois), Decimal("0")), t.attendu)
        self.assertEqual(sum((m.arriere for m in t.mois), Decimal("0")), t.arriere)

    def test_a_balance_settled_before_the_journal_is_reported_apart_not_as_cash(self):
        EcheanceLoyer.objects.filter(pk=self.decembre.pk).update(montant_regle=Decimal("100.00"))
        t = self.calcul()
        self.assertEqual(t.anterieur_non_journalise, Decimal("100.00"))
        self.assertEqual(t.encaisse, Decimal("800.00"))
        self.assertEqual(t.attendu, Decimal("1150.00"))

    def test_the_agency_filter_only_accepts_an_agency_the_user_belongs_to(self):
        with self.assertRaises(ReglementRefuseError):
            self.calcul(organisation=self.autre_agence)

    def test_a_second_agency_of_the_user_can_be_chosen_with_its_own_figures(self):
        seconde = Organisation.objects.create(nom="Agence C")
        Membre.objects.create(user=self.moi, organisation=seconde, role=Role.GERANT)
        t = self.calcul(organisation=seconde)
        self.assertEqual((t.encaisse, t.attendu, t.arriere), (Decimal("0.00"),) * 3)
        self.assertEqual(t.organisation, seconde)


class VueTests(BaseTreso):
    def setUp(self):
        super().setUp()
        horloge = mock.patch("md_locative.views_finance.timezone.localdate", return_value=AUJOURDHUI)
        horloge.start()
        self.addCleanup(horloge.stop)

    def url(self, **q):
        base = reverse("tresorerie_previsionnelle")
        return base + ("?" + "&".join(f"{k}={v}" for k, v in {"debut": "2026-10-01", "fin": "2026-12-31", **q}.items()))

    def test_the_page_shows_the_three_figures_and_the_assumption(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(self.url(hypothese="50")).content.decode()
        for attendu in ("800,00", "1250,00", "450,00", "225,00", "hypothèse"):
            self.assertIn(attendu, contenu)

    def test_a_reader_can_read_the_forecast(self):
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_another_agency_sees_none_of_the_amounts(self):
        self.client.force_login(self.etranger)
        contenu = self.client.get(self.url()).content.decode()
        self.assertNotIn("800,00", contenu)
        self.assertNotIn("450,00", contenu)

    def test_the_agency_filter_with_a_foreign_agency_is_a_visible_error_without_amounts(self):
        self.client.force_login(self.moi)
        reponse = self.client.get(self.url(agence=self.autre_agence.pk))
        self.assertNotIn("800,00", reponse.content.decode())

    def test_an_inverted_period_is_a_visible_error(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(self.url(debut="2026-12-31", fin="2026-10-01")).content.decode()
        self.assertIn("inversée", contenu)

    def test_the_page_is_read_only(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.post(self.url()).status_code, 405)
        self.assertEqual(MouvementLoyer.objects.count(), 1)

    def test_anonymous_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(self.url()).status_code, 302)

    def test_the_page_is_reachable_from_the_finance_and_location_menus(self):
        from core.navigation import GROUPES
        cibles = {g.cle for g in GROUPES for e in g.entrees if e.url_name == "tresorerie_previsionnelle"}
        self.assertEqual(cibles, {"finance", "location"})
