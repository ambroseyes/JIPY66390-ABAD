"""Simulation d'un prêt à taux fixe et mensualités constantes (lot G2) : le calcul pur, puis la page « Simuler un prêt »."""
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_finance.simulation import DUREE_MAXIMALE, simuler_pret

D = Decimal
PREMIERE = date(2027, 1, 15)


class CalculTests(SimpleTestCase):
    def test_it_matches_reference_figures_of_the_constant_payment_formula(self):
        # mensualité = P·r / (1 − (1 + r)^−n), r = taux annuel / 12 ; valeurs usuelles des tableaux de prêt
        self.assertEqual(simuler_pret(D("200000"), D("3"), 240, PREMIERE).mensualite, D("1109.20"))
        self.assertEqual(simuler_pret(D("100000"), D("5"), 120, PREMIERE).mensualite, D("1060.66"))
        self.assertEqual(simuler_pret(D("150000"), D("1.5"), 180, PREMIERE).mensualite, D("931.11"))

    def test_a_zero_rate_spreads_the_capital_evenly_without_interest(self):
        simulation = simuler_pret(D("12000"), D("0"), 12, PREMIERE)
        self.assertEqual(simulation.mensualite, D("1000.00"))
        self.assertEqual(simulation.total_interets, D("0.00"))
        self.assertEqual(simulation.cout_total, D("12000.00"))

    def test_the_capital_repaid_adds_up_exactly_and_nothing_is_owed_at_the_end(self):
        for montant, taux, mois in ((D("200000"), D("3"), 240), (D("99999.99"), D("4.375"), 97), (D("1000"), D("12.5"), 7), (D("5000"), D("0"), 3)):
            with self.subTest(montant=montant, taux=taux, mois=mois):
                s = simuler_pret(montant, taux, mois, PREMIERE)
                self.assertEqual(sum(l.capital for l in s.lignes), montant)
                self.assertEqual(s.lignes[-1].restant, D("0.00"))
                self.assertEqual(len(s.lignes), mois)
                self.assertEqual(s.total_interets, sum(l.interets for l in s.lignes))
                self.assertEqual(s.cout_total, montant + s.total_interets)
                for l in s.lignes:
                    self.assertEqual(l.mensualite, l.capital + l.interets)

    def test_every_payment_equals_the_constant_one_except_the_last_that_absorbs_the_rounding(self):
        s = simuler_pret(D("200000"), D("3"), 240, PREMIERE)
        self.assertTrue(all(l.mensualite == s.mensualite for l in s.lignes[:-1]))
        # l'écart est l'accumulation des arrondis au centime (mensualité et intérêts) : au plus un centime par mensualité
        self.assertLess(abs(s.lignes[-1].mensualite - s.mensualite), D("0.01") * 240)

    def test_interest_falls_and_capital_rises_over_time(self):
        s = simuler_pret(D("200000"), D("3"), 240, PREMIERE)
        self.assertGreater(s.lignes[0].interets, s.lignes[-2].interets)
        self.assertLess(s.lignes[0].capital, s.lignes[-2].capital)
        self.assertEqual(s.lignes[0].interets, D("500.00"))        # 200 000 × 3 % / 12

    def test_dates_follow_the_calendar_and_keep_the_day_clipped_to_the_end_of_the_month(self):
        s = simuler_pret(D("1000"), D("2"), 5, date(2027, 1, 31))
        self.assertEqual([l.date for l in s.lignes], [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30), date(2027, 5, 31)])
        bissextile = simuler_pret(D("1000"), D("2"), 2, date(2028, 1, 31))
        self.assertEqual(bissextile.lignes[1].date, date(2028, 2, 29))
        annee = simuler_pret(D("1000"), D("2"), 3, date(2027, 11, 5))
        self.assertEqual([l.date for l in annee.lignes], [date(2027, 11, 5), date(2027, 12, 5), date(2028, 1, 5)])

    def test_one_single_payment_repays_everything_with_one_month_of_interest(self):
        s = simuler_pret(D("1200"), D("12"), 1, PREMIERE)
        self.assertEqual(len(s.lignes), 1)
        self.assertEqual(s.lignes[0].capital, D("1200.00"))
        self.assertEqual(s.lignes[0].interets, D("12.00"))
        self.assertEqual(s.lignes[0].restant, D("0.00"))

    def test_a_tiny_amount_over_many_months_never_goes_negative(self):
        s = simuler_pret(D("0.01"), D("0"), 24, PREMIERE)
        self.assertTrue(all(l.capital >= 0 and l.restant >= 0 for l in s.lignes))
        self.assertEqual(sum(l.capital for l in s.lignes), D("0.01"))

    def test_the_longest_allowed_duration_is_computed(self):
        s = simuler_pret(D("300000"), D("4"), DUREE_MAXIMALE, PREMIERE)
        self.assertEqual(len(s.lignes), DUREE_MAXIMALE)
        self.assertEqual(s.lignes[-1].restant, D("0.00"))

    def test_invalid_inputs_are_refused_without_echoing_the_values(self):
        cas = [(D("0"), D("3"), 12), (D("-5"), D("3"), 12), (D("1000"), D("-1"), 12), (D("1000"), D("100.001"), 12),
               (D("1000"), D("3"), 0), (D("1000"), D("3"), -4), (D("1000"), D("3"), DUREE_MAXIMALE + 1)]
        for montant, taux, mois in cas:
            with self.subTest(montant=montant, taux=taux, mois=mois):
                with self.assertRaises(ValueError) as erreur:
                    simuler_pret(montant, taux, mois, PREMIERE)
                for valeur in (str(montant), str(taux), str(mois)):
                    if len(valeur) > 2:
                        self.assertNotIn(valeur, str(erreur.exception))

    def test_the_result_is_immutable(self):
        s = simuler_pret(D("1000"), D("2"), 3, PREMIERE)
        with self.assertRaises(Exception):
            s.mensualite = D("1")
        self.assertIsInstance(s.lignes, tuple)


def utilisateur(nom, role):
    cree = User.objects.create_user(nom, f"{nom}@simul.fr", "x")
    Membre.objects.filter(user=cree).update(organisation=Organisation.objects.create(nom=f"Agence {nom}"), role=role)
    return User.objects.get(pk=cree.pk)


PARAMETRES = {"montant": "200000", "taux": "3", "nb_mois": "240", "echeance_1er": "2027-02-01"}
MILLE = r"1[\s  ]?109,20"        # 1 109,20 selon l'espace de milliers de la langue


class PageSimulationTests(TestCase):
    def setUp(self):
        self.gerant = utilisateur("gerant-simul", Role.GERANT)
        self.client.force_login(self.gerant)
        self.url = reverse("index_md_finance")

    def erreurs(self, page):
        import re
        html = page.content.decode()
        resume = re.search(r"data-resume-erreurs.*?</div>", html, re.S)          # les erreurs globales ne sont plus répétées en ligne : le résumé les porte
        return re.findall(r'class="erreur"[^>]*>(.*?)</', html, re.S) + (re.findall(r"<li>(.*?)</li>", resume.group(0), re.S) if resume else [])

    def test_the_page_opens_on_an_empty_form_without_any_result(self):
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="montant"')
        self.assertNotContains(page, 'id="resultat-simulation"')
        self.assertEqual(self.erreurs(page), [])

    def test_the_form_is_submitted_by_get_so_it_changes_nothing_and_needs_no_write_right(self):
        self.assertContains(self.client.get(self.url), '<form method="get"')

    def test_a_valid_request_shows_the_payment_the_totals_and_the_table(self):
        page = self.client.get(self.url, PARAMETRES)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'id="resultat-simulation"')
        self.assertRegex(page.content.decode(), MILLE)
        self.assertEqual(page.content.decode().count('<tr class="ligne-amortissement"'), 240)
        self.assertContains(page, "hors assurance")                       # les hypothèses sont dites avec le résultat
        self.assertEqual(self.erreurs(page), [])

    def test_a_french_decimal_comma_and_unit_signs_are_accepted(self):
        page = self.client.get(self.url, {**PARAMETRES, "montant": "200 000 €", "taux": "3,0 %"})
        self.assertRegex(page.content.decode(), MILLE)

    def test_invalid_values_show_explained_errors_and_no_result(self):
        cas = {"montant": ("abc", "0", "-5", "12345678901", ""), "taux": ("x", "100,5", "-1", ""), "nb_mois": ("0", "601", "x", "1,5", ""),
               "echeance_1er": ("", "pas-une-date", "2027-13-45")}
        for champ, valeurs in cas.items():
            for valeur in valeurs:
                with self.subTest(champ=champ, valeur=valeur):
                    page = self.client.get(self.url, {**PARAMETRES, champ: valeur})
                    self.assertEqual(page.status_code, 200)
                    self.assertNotContains(page, 'id="resultat-simulation"')
                    self.assertTrue(self.erreurs(page))

    def test_an_error_message_never_repeats_the_typed_value(self):
        page = self.client.get(self.url, {**PARAMETRES, "montant": "SAISIE-UNIQUE-42"})
        self.assertTrue(self.erreurs(page))
        self.assertNotIn("SAISIE-UNIQUE-42", " ".join(self.erreurs(page)))

    def test_typed_markup_is_escaped(self):
        page = self.client.get(self.url, {**PARAMETRES, "montant": "<script>alert(1)</script>"})
        self.assertNotContains(page, "<script>alert(1)</script>")

    def test_a_too_distant_first_payment_date_is_refused(self):
        page = self.client.get(self.url, {**PARAMETRES, "echeance_1er": "2199-12-01", "nb_mois": "600"})
        self.assertNotContains(page, 'id="resultat-simulation"')
        self.assertTrue(self.erreurs(page))

    def test_a_read_only_member_can_simulate_since_nothing_is_written(self):
        self.client.force_login(utilisateur("lecteur-simul", Role.LECTURE_SEULE))
        self.assertContains(self.client.get(self.url, PARAMETRES), 'id="resultat-simulation"')

    def test_an_anonymous_visitor_is_sent_to_the_login(self):
        self.client.logout()
        page = self.client.get(self.url, PARAMETRES)
        self.assertEqual(page.status_code, 302)
        self.assertTrue(page["Location"].startswith(reverse("accounts_login")))

    def test_simulating_creates_no_loan(self):
        avant = FICHE_PRET_IMMOBILIER.objects.count()
        self.client.get(self.url, PARAMETRES)
        self.assertEqual(FICHE_PRET_IMMOBILIER.objects.count(), avant)
