"""INV-02 : variation de rentabilité entre deux périodes (service). Chiffres attendus calculés à la main, indépendamment du service."""
from datetime import date
from decimal import Decimal
from unittest import mock

from django.db import OperationalError

from md_locative.models import EcheanceLoyer
from md_locative.reglements import enregistrer_reglement, releve
from md_locative.rentabilite import AnalyseRefuseeError, comparer, indicateurs
from tests.support_graphe import BaseGraphe, jour

LOYER, CHARGES = Decimal("700.00"), Decimal("60.00")
TOTAL = LOYER + CHARGES
T1, T2 = (jour(1, 1), jour(3, 31)), (jour(4, 1), jour(6, 30))


class Base(BaseGraphe):
    def echeance(self, bail, numero, mois, **champs):
        valeurs = {"user": self.moi, "bail": bail, "numero": numero, "date_echeance": jour(mois, 1),
                   "montant": TOTAL, "loyer": LOYER, "charges": CHARGES, **champs}
        return EcheanceLoyer.objects.create(**valeurs)

    def regler(self, echeance, montant, mois, cle):
        return enregistrer_reglement(echeance.pk, Decimal(montant), jour(mois, 5), cle, self.moi, aujourd_hui=jour(12, 1))

    def six_mois(self):
        bail = self.bail(designation="B1", date_debut=jour(1, 1), loyer_mensuel=LOYER, charges_mensuelles=CHARGES)
        return bail, [self.echeance(bail, n, n) for n in range(1, 7)]


class IndicateursTests(Base):
    def test_figures_of_a_period(self):
        _, ech = self.six_mois()
        self.regler(ech[0], "760.00", 1, "a")
        self.regler(ech[1], "300.00", 2, "b")
        i = indicateurs(self.moi, *T1)
        self.assertEqual((i.loyers_attendus, i.charges_attendues, i.attendu), (Decimal("2100.00"), Decimal("180.00"), Decimal("2280.00")))
        self.assertEqual(i.reste_a_payer, Decimal("1220.00"))
        self.assertEqual(i.encaisse, Decimal("1060.00"))
        self.assertEqual(i.encaisse, releve(self.moi, *T1).net)
        self.assertEqual(i.taux, Decimal("46.49"))

    def test_zero_expected_gives_no_rate_and_a_reason(self):
        i = indicateurs(self.moi, *T1)
        self.assertIsNone(i.taux)
        self.assertIn("division par zéro", i.motif_taux)

    def test_unsplit_due_dates_are_flagged_not_guessed(self):
        bail, _ = self.six_mois()
        autre = self.bail(designation="B2", adresse="3 allée des Roses", date_debut=jour(1, 1))
        self.echeance(autre, 1, 1, loyer=None, charges=None)
        i = indicateurs(self.moi, *T1)
        self.assertEqual(i.non_ventile, TOTAL)
        self.assertEqual(i.loyers_attendus, Decimal("2100.00"))  # les 3 échéances de B1 ; celle de B2 est à part
        self.assertEqual(i.attendu, i.loyers_attendus + i.charges_attendues + i.non_ventile)

    def test_inverted_period_is_refused(self):
        with self.assertRaisesMessage(AnalyseRefuseeError, "inversée"):
            indicateurs(self.moi, jour(12, 31), jour(1, 1))

    def test_database_outage_becomes_readable_error(self):
        with mock.patch("md_locative.rentabilite.EcheanceLoyer.objects") as objets, self.assertLogs("md_locative.rentabilite", level="ERROR"):
            objets.filter.side_effect = OperationalError("detail-de-base")
            with self.assertRaisesMessage(AnalyseRefuseeError, "momentanément indisponible") as erreur:
                indicateurs(self.moi, *T1)
        self.assertNotIn("detail-de-base", str(erreur.exception))


class VacanceTests(Base):
    def test_vacant_days_and_estimated_loss(self):
        self.bail(designation="A", date_debut=jour(1, 1), date_fin=jour(3, 31), loyer_mensuel=Decimal("700.00"))
        self.bail(designation="B", date_debut=jour(5, 1), loyer_mensuel=Decimal("730.00"))
        i = indicateurs(self.moi, jour(1, 1), jour(12, 31))
        self.assertEqual(i.jours_vacants, 30)
        self.assertEqual(i.manque_a_gagner_estime, (Decimal(30) * Decimal("730.00") * 12 / 365).quantize(Decimal("0.01")))

    def test_overlapping_leases_count_each_day_once(self):
        self.bail(designation="A", date_debut=jour(1, 1), date_fin=jour(6, 30))
        self.bail(designation="B", date_debut=jour(6, 1), date_fin=jour(12, 31))
        self.assertEqual(indicateurs(self.moi, jour(1, 1), jour(12, 31)).jours_vacants, 0)

    def test_missing_start_date_is_flagged_and_not_computed(self):
        self.bail(designation="A", date_debut=None, date_fin=jour(6, 30))
        i = indicateurs(self.moi, jour(1, 1), jour(12, 31))
        self.assertEqual((i.jours_vacants, i.logements_dates_incompletes, i.manque_a_gagner_estime), (0, 1, Decimal("0.00")))


class VariationTests(Base):
    def test_bridge_is_exact_and_explains_the_euro_change(self):
        _, ech = self.six_mois()
        self.regler(ech[0], "760.00", 1, "a")
        self.regler(ech[1], "760.00", 2, "b")           # T1 : 1520 encaissés sur 2280
        for n, mois in ((3, 4), (4, 5)):
            self.regler(ech[n], "760.00", mois, f"c{n}")  # T2 : avril, mai réglés
        # une échéance de mars réglée en avril : décalage de dates de valeur
        self.regler(ech[2], "760.00", 4, "retard")
        v = comparer(self.moi, T1, T2)
        self.assertEqual(v.delta_encaisse, v.apres.encaisse - v.avant.encaisse)
        self.assertEqual((v.avant.encaisse, v.apres.encaisse, v.delta_encaisse), (Decimal("1520.00"), Decimal("2280.00"), Decimal("760.00")))
        self.assertTrue(v.pont_exact)
        par_code = {f.code: f for f in v.facteurs}
        self.assertEqual(par_code["impayes"].effet, Decimal("-760.00"), "T1 soldé (mars réglé en avril), T2 : juin impayé")
        self.assertEqual(par_code["decalage"].effet, Decimal("1520.00"), "mars réglé en avril : encaissé de T2, échéance de T1")
        somme = sum((f.effet for f in v.facteurs if f.dans_la_somme), Decimal("0.00"))
        self.assertEqual(somme, v.delta_encaisse)
        self.assertFalse(par_code["vacance"].dans_la_somme)
        self.assertTrue(par_code["vacance"].estimation)
        self.assertEqual(v.delta_taux, v.apres.taux - v.avant.taux)

    def test_undefined_rate_gives_no_delta_and_a_reason(self):
        self.six_mois()
        v = comparer(self.moi, T1, (jour(10, 1), jour(12, 31)))
        self.assertIsNone(v.delta_taux)
        self.assertIn("division par zéro", v.motif_delta_taux)
        self.assertTrue(v.pont_exact)

    def test_formula_scope_and_sources_are_exposed(self):
        self.six_mois()
        v = comparer(self.moi, T1, T2)
        self.assertIn("÷", v.formule_taux)
        self.assertTrue(v.sources)
        self.assertEqual(v.nb_baux, 1)

    def test_amounts_are_decimals(self):
        self.six_mois()
        v = comparer(self.moi, T1, T2)
        for valeur in (v.delta_encaisse, v.avant.attendu, v.apres.encaisse, *(f.effet for f in v.facteurs)):
            self.assertIsInstance(valeur, Decimal)

    def test_another_agency_sees_none_of_these_figures(self):
        self.six_mois()
        v = comparer(self.etranger, T1, T2)
        self.assertEqual((v.avant.attendu, v.avant.encaisse, v.nb_baux, v.avant.jours_vacants), (Decimal("0.00"),) * 2 + (0, 0))


class VueTests(Base):
    def url(self, **q):
        from django.urls import reverse
        base = {"avant_debut": "2026-01-01", "avant_fin": "2026-03-31", "debut": "2026-04-01", "fin": "2026-06-30", **q}
        return reverse("variation_rentabilite") + "?" + "&".join(f"{k}={v}" for k, v in base.items())

    def test_the_page_shows_formula_scope_sources_and_bridge(self):
        _, ech = self.six_mois()
        self.regler(ech[0], "760.00", 1, "a")
        self.client.force_login(self.moi)
        contenu = self.client.get(self.url()).content.decode()
        for attendu in ("÷", "Périmètre", "Sources", "Décalage de dates de valeur", "Estimation, hors somme", "Agence A", "760,00"):
            self.assertIn(attendu, contenu)

    def test_undefined_rate_is_explained_on_the_page(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(self.url()).content.decode()
        self.assertIn("division par zéro évitée", contenu)
        self.assertIn("Aucune échéance de loyer", contenu)

    def test_invalid_period_is_a_visible_error_without_figures(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(self.url(avant_debut="2026-05-01")).content.decode()
        self.assertIn("période de référence est invalide", contenu)
        self.assertNotIn("Pont de l", contenu)

    def test_another_agency_sees_no_amount(self):
        _, ech = self.six_mois()
        self.regler(ech[0], "760.00", 1, "a")
        self.client.force_login(self.etranger)
        contenu = self.client.get(self.url()).content.decode()
        self.assertNotIn("760,00", contenu)
        self.assertNotIn("Agence A", contenu)

    def test_a_reader_can_read_and_anonymous_is_redirected(self):
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(self.url()).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(self.url()).status_code, 302)

    def test_reachable_from_the_finance_menu(self):
        from core.navigation import GROUPES
        self.assertTrue(any(e.url_name == "variation_rentabilite" for g in GROUPES if g.cle == "finance" for e in g.entrees))
