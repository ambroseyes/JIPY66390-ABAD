"""INV-18 : simulation de portefeuille. Chiffres calculés à la main ; aucune mutation du grand livre ni des loyers depuis la simulation."""
import ast
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from django.contrib.auth.models import User
from md_finance import simulation_portefeuille as sp
from md_finance.simulation_portefeuille import (Achat, Cession, Financement, Hypotheses, Travaux, Vacance, simuler_portefeuille)

D = Decimal
DEPART = date(2026, 1, 1)


def hyp(*scenarios, horizon=12, loyers="1000.00", charges="200.00", mensualites="300.00"):
    return Hypotheses(DEPART, horizon, D(loyers), D(charges), D(mensualites), tuple(scenarios))


class BaseEtVacance(SimpleTestCase):
    def test_base_only_is_loyers_minus_charges_minus_loans(self):
        r = simuler_portefeuille(hyp())
        self.assertEqual(r.flux_total, D("500.00") * 12)
        self.assertEqual(r.mois[0].flux_net, D("500.00"))
        self.assertEqual(r.impacts, ())
        self.assertFalse(r.ecritures_reelles)

    def test_vacancy_removes_the_rent_of_the_months_concerned(self):
        r = simuler_portefeuille(hyp(Vacance("T2 vide", 3, 2, D("600.00"))))
        self.assertEqual(r.impacts[0].flux_total, D("-1200.00"))
        self.assertEqual(r.mois[2].flux_net, D("-100.00"))
        self.assertEqual(r.mois[4].flux_net, D("500.00"))

    def test_vacancy_beyond_the_horizon_is_clipped(self):
        r = simuler_portefeuille(hyp(Vacance("Fin", 11, 6, D("600.00"))))
        self.assertEqual(r.impacts[0].flux_total, D("-1200.00"))


class Operations(SimpleTestCase):
    def test_sale_nets_price_fees_and_remaining_capital_and_stops_the_rent(self):
        c = Cession("Vente", 6, D("200000.00"), D("5"), D("120000.00"), D("700.00"), D("50.00"), D("400.00"))
        r = simuler_portefeuille(hyp(c))
        net = D("200000.00") - D("10000.00") - D("120000.00")
        self.assertEqual(r.mois[5].operations, net)
        # mois 7 à 12 : -700 (loyer) +50 (charges évitées) +400 (mensualité supprimée) = -250 par mois
        self.assertEqual(r.impacts[0].flux_total, net - D("1500.00"))

    def test_purchase_with_loan_cash_effect_equals_the_down_payment(self):
        a = Achat("Studio", 2, D("100000.00"), D("8"), D("20000.00"), D("500.00"), D("50.00"), D("0"), 120)
        r = simuler_portefeuille(hyp(a))
        self.assertEqual(r.mois[1].operations, D("-20000.00"), "prix + frais − emprunt = apport")
        # taux nul : mensualité 88000 / 120 = 733,33
        self.assertEqual(r.mois[2].mensualites, D("300.00") + D("733.33"))
        self.assertEqual(r.mois[2].loyers, D("1500.00"))
        self.assertEqual(r.mois[1].loyers, D("1000.00"), "pas de loyer le mois de l'achat")

    def test_a_down_payment_larger_than_the_cost_is_refused(self):
        a = Achat("X", 1, D("1000.00"), D("0"), D("2000.00"), D("0"), D("0"), D("1"), 12)
        with self.assertRaisesMessage(ValueError, "apport"):
            simuler_portefeuille(hyp(a))

    def test_new_financing_brings_cash_then_monthly_payments(self):
        f = Financement("Prêt relais", 1, D("12000.00"), D("0"), 12)
        r = simuler_portefeuille(hyp(f))
        self.assertEqual(r.mois[0].operations, D("12000.00"))
        self.assertEqual(r.mois[1].mensualites, D("300.00") + D("1000.00"))
        self.assertEqual(r.impacts[0].flux_total, D("12000.00") - D("11000.00"), "11 mensualités dans l'horizon")
        self.assertEqual(r.impacts[0].dette_residuelle, D("1000.00"))

    def test_works_cost_and_unavailability(self):
        t = Travaux("Toiture", 4, D("9000.00"), 2, D("700.00"))
        r = simuler_portefeuille(hyp(t))
        self.assertEqual(r.impacts[0].flux_total, D("-9000.00") - D("1400.00"))

    def test_scenario_impacts_add_up_to_the_total(self):
        scenarios = (Achat("S", 2, D("100000.00"), D("8"), D("20000.00"), D("500.00"), D("50.00"), D("2.5"), 240),
                     Cession("V", 6, D("150000.00"), D("4"), D("80000.00"), D("600.00")),
                     Travaux("T", 3, D("5000.00"), 1, D("400.00")), Vacance("Vac", 8, 3, D("500.00")),
                     Financement("F", 5, D("30000.00"), D("3"), 60))
        r = simuler_portefeuille(hyp(*scenarios))
        self.assertEqual(r.flux_total, r.flux_base_total + sum((i.flux_total for i in r.impacts), D("0.00")))
        self.assertEqual(r.mois[-1].cumul, r.flux_total)
        self.assertEqual(r.tresorerie_minimale, min(m.cumul for m in r.mois))

    def test_amounts_are_decimals_with_two_places(self):
        r = simuler_portefeuille(hyp(Financement("F", 1, D("10000.00"), D("3.3"), 36)))
        for m in r.mois:
            for v in (m.loyers, m.charges, m.mensualites, m.operations, m.flux_net, m.cumul):
                self.assertIsInstance(v, Decimal)
                self.assertEqual(v, v.quantize(D("0.01")))


class Validation(SimpleTestCase):
    def test_invalid_assumptions_have_readable_messages_without_the_value(self):
        cas = [(hyp(horizon=0), "horizon"), (hyp(horizon=121), "horizon"),
               (hyp(Vacance("V", 13, 1, D("1.00"))), "mois"), (hyp(Vacance("", 1, 1, D("1.00"))), "libellé"),
               (hyp(Financement("F", 1, D("-5.00"), D("1"), 12)), "positif"),
               (hyp(Cession("C", 1, D("100.00"), D("101"), D("0.00"), D("0.00"))), "pourcentage"),
               (hyp(Financement("F", 1, D("100.00"), D("1"), 0)), "durée")]
        for hypotheses, extrait in cas:
            with self.subTest(extrait=extrait), self.assertRaises(ValueError) as e:
                simuler_portefeuille(hypotheses)
            self.assertIn(extrait, str(e.exception).lower())

    def test_floats_are_refused(self):
        with self.assertRaises(ValueError):
            simuler_portefeuille(Hypotheses(DEPART, 12, 1000.0, D("0"), D("0")))


class AucuneEcritureReelle(TestCase):
    """Test obligatoire : aucune mutation du grand livre, des loyers ni des prêts depuis la simulation (service et écran)."""

    def compteurs(self):
        from md_cptable.models import EcritureComptable, LigneEcriture, PeriodeComptable
        from md_finance.models import FICHE_PRET_IMMOBILIER
        from md_locative.models import EcheanceLoyer, MouvementLoyer
        return tuple(m.objects.count() for m in (EcritureComptable, LigneEcriture, PeriodeComptable, MouvementLoyer, EcheanceLoyer, FICHE_PRET_IMMOBILIER))

    def test_the_service_touches_no_ledger_table(self):
        avant = self.compteurs()
        with self.assertNumQueries(0):
            simuler_portefeuille(hyp(Achat("S", 2, D("100000.00"), D("8"), D("20000.00"), D("500.00"), D("50.00"), D("2.5"), 240),
                                     Cession("V", 6, D("150000.00"), D("4"), D("80000.00"), D("600.00"))))
        self.assertEqual(self.compteurs(), avant)

    def test_the_module_does_not_import_the_ledger_or_the_orm(self):
        arbre = ast.parse(Path(sp.__file__).read_text(encoding="utf-8"))
        importes = {n.module for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(arbre) if isinstance(n, ast.Import) for a in n.names}
        self.assertFalse({m for m in importes if m and (m.startswith(("md_cptable", "django.db", "md_locative")) or m.endswith("models"))}, importes)

    def test_the_screen_with_a_complete_request_writes_nothing(self):
        agence = Organisation.objects.create(nom="Agence A")
        moi = User.objects.create_user("moi", "moi@x.fr")
        Membre.objects.filter(user=moi).update(organisation=agence, role=Role.LECTURE_SEULE)
        self.client.force_login(moi)
        avant = self.compteurs()
        reponse = self.client.get(reverse("simulation_portefeuille"), SCENARIO_COMPLET)
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode()
        self.assertIn("Aucune écriture comptable", contenu)
        self.assertIn("16\u202f800,00", contenu.replace("\xa0", "\u202f").replace(" ", "\u202f"), "28 800 − 1 600 − 9 000 − 1 400")
        self.assertEqual(self.compteurs(), avant)
        self.assertIn(self.client.post(reverse("simulation_portefeuille"), SCENARIO_COMPLET).status_code, (403, 405))
        self.assertEqual(self.compteurs(), avant)


SCENARIO_COMPLET = {"depart": "2027-01-01", "horizon": "24", "loyers": "2 000,00", "charges": "300,00", "mensualites": "500,00",
                    "vac_mois": "3", "vac_nb": "2", "vac_loyer": "800,00",
                    "tra_mois": "6", "tra_cout": "9 000,00", "tra_indispo": "2", "tra_loyer": "700,00"}


class EcranTests(TestCase):
    def setUp(self):
        agence = Organisation.objects.create(nom="Agence A")
        self.moi = User.objects.create_user("moi", "moi@x.fr")
        Membre.objects.filter(user=self.moi).update(organisation=agence, role=Role.COLLABORATEUR)
        self.client.force_login(self.moi)

    def get(self, **q):
        return self.client.get(reverse("simulation_portefeuille"), {**SCENARIO_COMPLET, **q}).content.decode()

    def test_an_incomplete_scenario_block_is_a_visible_error_without_results(self):
        contenu = self.get(ach_mois="2", ach_prix="100000")
        self.assertIn("scénario « Achat »", contenu)
        self.assertNotIn("Impact de chaque scénario", contenu)

    def test_an_invalid_amount_is_a_visible_error(self):
        self.assertIn("Saisissez un montant en euros", self.get(loyers="abc"))

    def test_an_assumption_out_of_bounds_is_a_visible_error(self):
        self.assertTrue("doit être compris entre 1 et 24" in self.get(vac_mois="30"))

    def test_the_empty_page_shows_the_form_and_no_result(self):
        contenu = self.client.get(reverse("simulation_portefeuille")).content.decode()
        self.assertIn("Hypothèses de la simulation", contenu)
        self.assertNotIn("Résultats", contenu)

    def test_anonymous_is_redirected_and_the_menu_reaches_the_page(self):
        from core.navigation import GROUPES
        self.assertTrue(any(e.url_name == "simulation_portefeuille" for g in GROUPES if g.cle == "finance" for e in g.entrees))
        self.client.logout()
        self.assertEqual(self.client.get(reverse("simulation_portefeuille")).status_code, 302)
