"""MAINT-1 : maintenance prédictive honnête. Quatre natures d'information, jamais mélangées : règle (condition vraie ou fausse), statistique
(refusée sous un échantillon minimal), hypothèse (reconduction d'une moyenne, refusée sous un historique minimal), modèle prédictif (non fourni :
aucune donnée pour l'entraîner). Aucun score chiffré : un niveau ordinal et des facteurs lisibles. Chaque alerte s'explique et se vérifie.
"""
import datetime
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser

from core.maintenance import (ATTENTION, ELEVE, HYPOTHESE, INFORMATION, MINIMUM_ANNEES, MINIMUM_ECHANTILLON, NON_EVALUABLE, REGLE, STATISTIQUE,
                              Insuffisant, evaluer, niveau_par_bien, prevision_budget)
from md_locative.models import FICHE_BIEN_LOCATIVE_locat
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_TYPE_TRAVAUX
from tests.factories import make
from tests.support_graphe import AUJOURDHUI, BaseGraphe, jour


class Base(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.plomberie, self.toiture = self.type_incident("Plomberie"), self.type_incident("Toiture")

    def alertes(self, user=None, code=None):
        evaluation = evaluer(user or self.moi, AUJOURDHUI)
        return [a for a in evaluation.alertes if code is None or a.code == code]

    def fuite(self, date, type_=None, bien=None, owner=None):
        return self.sinistre(owner=owner, bien=bien, date=date, type_incident=type_ or self.plomberie)

    def ordre_de(self, montant, date=None, dossier=None, sinistre=None):
        return self.ordre(dossier or self.dossier(), sinistre or self.sinistre(), montant_os=Decimal(montant), date_creation=date or jour(3, 1))


class IncidentsRepetitifsTests(Base):
    def test_two_incidents_of_the_same_type_on_a_property_inside_the_window_raise_an_attention_alert(self):
        a, b = self.fuite(jour(3, 1)), self.fuite(jour(9, 1))
        (alerte,) = self.alertes(code="incidents_repetitifs")
        self.assertEqual((alerte.niveau, alerte.methode, alerte.bien, alerte.categorie), (ATTENTION, REGLE, self.bien, "Plomberie"))
        self.assertEqual(set(alerte.donnees), {f"md_travaux.fiche_sinistre:{a.pk}", f"md_travaux.fiche_sinistre:{b.pk}"})

    def test_four_or_more_incidents_are_high(self):
        for mois in (2, 4, 6, 8):
            self.fuite(jour(mois, 1))
        self.assertEqual(self.alertes(code="incidents_repetitifs")[0].niveau, ELEVE)

    def test_different_types_other_properties_old_incidents_and_one_off_incidents_do_not_alert(self):
        self.fuite(jour(3, 1))
        self.fuite(jour(9, 1), type_=self.toiture)
        self.fuite(jour(9, 2), bien=make(FICHE_BIEN_LOCATIVE_locat, self.moi))
        self.fuite(AUJOURDHUI - datetime.timedelta(days=500))
        self.assertEqual(self.alertes(code="incidents_repetitifs"), [])

    def test_incidents_of_another_agency_never_count(self):
        self.fuite(jour(3, 1))
        self.fuite(jour(9, 1), owner=self.etranger)
        self.assertEqual(self.alertes(code="incidents_repetitifs"), [])


class ReparationsRecurrentesTests(Base):
    def test_works_of_the_same_type_repeated_on_a_property_are_a_recurring_repair(self):
        type_travaux = make(FICHE_TYPE_TRAVAUX, self.moi, designation="Étanchéité")
        self.dossier(type_travaux=type_travaux, date_deb=jour(2, 1), date_fin=jour(2, 20))
        self.dossier(type_travaux=type_travaux, date_deb=jour(8, 1), date_fin=jour(8, 20))
        (alerte,) = self.alertes(code="reparations_recurrentes")
        self.assertEqual((alerte.methode, alerte.categorie, alerte.niveau), (REGLE, "Étanchéité", ATTENTION))


class RetardsTests(Base):
    def test_overdue_works_are_attention_then_high_after_thirty_days(self):
        recent = self.dossier(statut="en_cours", date_deb=jour(10, 1), date_fin=AUJOURDHUI - datetime.timedelta(days=30))
        ancien = self.dossier(statut="en_attente", date_deb=jour(1, 1), date_fin=AUJOURDHUI - datetime.timedelta(days=31))
        niveaux = {a.objet.pk: a.niveau for a in self.alertes(code="travaux_en_retard")}
        self.assertEqual(niveaux, {recent.pk: ATTENTION, ancien.pk: ELEVE})

    def test_finished_and_not_yet_due_works_are_not_overdue_and_the_due_day_itself_is_not_late(self):
        self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=jour(2, 1))
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=AUJOURDHUI)
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=AUJOURDHUI + datetime.timedelta(days=1))
        self.assertEqual(self.alertes(code="travaux_en_retard"), [])

    def test_open_interventions_past_their_date_are_late_but_finished_or_cancelled_ones_are_not(self):
        d, s = self.dossier(), self.sinistre()
        retard = self.intervention(d, s, date_interv=jour(10, 1), statut="planifie")
        self.intervention(d, s, date_interv=jour(10, 1), statut="terminee")
        self.intervention(d, s, date_interv=jour(10, 1), statut="annulee")
        self.intervention(d, s, date_interv=AUJOURDHUI, statut="planifie")
        self.assertEqual([a.objet.pk for a in self.alertes(code="intervention_en_retard")], [retard.pk])

    def test_a_works_file_without_property_still_alerts_with_no_property(self):
        make(FICHE_DOSSIER_TRAVAUX, self.moi, bien=None, statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
        (alerte,) = self.alertes(code="travaux_en_retard")
        self.assertIsNone(alerte.bien)


class StatistiqueTests(Base):
    def remplir(self, montants):
        d, s = self.dossier(), self.sinistre()
        for i, m in enumerate(montants):
            self.ordre(d, s, montant_os=Decimal(m), date_creation=jour(1 + i % 11, 1))

    def test_below_the_minimum_sample_nothing_is_computed_and_the_gap_is_said(self):
        self.remplir(["100"] * (MINIMUM_ECHANTILLON - 1))
        evaluation = evaluer(self.moi, AUJOURDHUI)
        self.assertEqual([a for a in evaluation.alertes if a.code == "depense_anormale"], [])
        (manque,) = [i for i in evaluation.insuffisants if i.sujet == "dépenses anormales"]
        self.assertEqual((manque.observe, manque.requis), (MINIMUM_ECHANTILLON - 1, MINIMUM_ECHANTILLON))
        self.assertIn("insuffisant", manque.message.lower())

    def test_an_amount_far_above_the_rest_is_flagged_with_its_method_and_sample_size(self):
        self.remplir([str(100 + 10 * i) for i in range(11)] + ["5000"])
        (alerte,) = self.alertes(code="depense_anormale")
        self.assertEqual((alerte.methode, alerte.niveau), (STATISTIQUE, ATTENTION))
        self.assertEqual(alerte.objet.montant_os, Decimal("5000"))
        self.assertIn("12", alerte.confiance)
        self.assertIn("Tukey", alerte.confiance)

    def test_similar_amounts_raise_nothing(self):
        self.remplir([str(100 + 10 * i) for i in range(12)])
        self.assertEqual(self.alertes(code="depense_anormale"), [])

    def test_identical_amounts_report_insufficient_variability_instead_of_a_threshold(self):
        self.remplir(["100"] * MINIMUM_ECHANTILLON)
        evaluation = evaluer(self.moi, AUJOURDHUI)
        self.assertEqual([a for a in evaluation.alertes if a.code == "depense_anormale"], [])
        self.assertTrue([i for i in evaluation.insuffisants if i.sujet == "dépenses anormales" and "variabilité" in i.message.lower()])

    def test_the_sample_is_the_agency_only(self):
        self.remplir(["100"] * 6)
        d, s = self.dossier(owner=self.etranger), self.sinistre(owner=self.etranger)
        for i in range(8):
            self.ordre_de("100", dossier=d, sinistre=s)
        self.assertEqual([i.observe for i in evaluer(self.moi, AUJOURDHUI).insuffisants if i.sujet == "dépenses anormales"], [6])

    def test_a_work_order_is_excluded_from_the_sample_when_either_of_its_parents_belongs_to_another_agency(self):
        self.remplir(["100"] * 6)
        self.ordre_de("100", dossier=self.dossier(owner=self.etranger), sinistre=self.sinistre())
        self.ordre_de("100", dossier=self.dossier(), sinistre=self.sinistre(owner=self.etranger))
        self.assertEqual([i.observe for i in evaluer(self.moi, AUJOURDHUI).insuffisants if i.sujet == "dépenses anormales"], [6])

    def test_unfinished_works_files_are_not_part_of_the_duration_sample(self):
        for jours_en_plus in range(MINIMUM_ECHANTILLON - 1):
            self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=jour(1, 10 + jours_en_plus))
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=datetime.date(2027, 6, 1))
        (manque,) = [i for i in evaluer(self.moi, AUJOURDHUI).insuffisants if i.sujet == "délais anormaux"]
        self.assertEqual(manque.observe, MINIMUM_ECHANTILLON - 1)

    def test_an_abnormally_long_finished_works_file_is_flagged_only_with_enough_history(self):
        for jours_en_plus in range(11):
            self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=jour(1, 10 + jours_en_plus))
        self.assertTrue([x for x in evaluer(self.moi, AUJOURDHUI).insuffisants if x.sujet == "délais anormaux"])
        long = self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=datetime.date(2026, 11, 30))
        (alerte,) = self.alertes(code="delai_anormal")
        self.assertEqual((alerte.objet.pk, alerte.methode, alerte.niveau), (long.pk, STATISTIQUE, INFORMATION))


class ExplicabiliteTests(Base):
    def test_every_alert_explains_itself_and_never_carries_a_numeric_score(self):
        self.fuite(jour(3, 1))
        self.fuite(jour(9, 1))
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
        alertes = self.alertes()
        self.assertGreaterEqual(len(alertes), 2)
        for a in alertes:
            with self.subTest(code=a.code):
                self.assertTrue(a.facteurs and a.donnees and a.limites and a.action and a.confiance and a.titre and a.cle)
                self.assertIn(a.methode, {REGLE, STATISTIQUE, HYPOTHESE})
                self.assertIn(a.niveau, {INFORMATION, ATTENTION, ELEVE})
                self.assertFalse(hasattr(a, "score") or hasattr(a, "probabilite"))
                self.assertIsNotNone(a.periode)

    def test_a_rule_says_it_computes_no_probability(self):
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
        self.assertIn("aucune probabilité", self.alertes()[0].confiance)

    def test_what_cannot_be_assessed_is_listed_with_the_reason_including_the_absent_model(self):
        sujets = {sujet for sujet, _ in NON_EVALUABLE}
        for attendu in ("Âge du bâtiment", "Garanties", "Factures", "Inspections", "Budgets", "Modèle prédictif"):
            self.assertIn(attendu, sujets)
        self.assertEqual(evaluer(self.moi, AUJOURDHUI).non_evaluables, NON_EVALUABLE)

    def test_alert_keys_are_stable_and_unique(self):
        self.fuite(jour(3, 1))
        self.fuite(jour(9, 1))
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
        premieres = [a.cle for a in self.alertes()]
        self.assertEqual(premieres, [a.cle for a in self.alertes()])
        self.assertEqual(len(premieres), len(set(premieres)))


class NiveauParBienTests(Base):
    def test_the_level_of_a_property_is_the_highest_alert_level_with_no_numeric_score(self):
        autre = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=AUJOURDHUI - datetime.timedelta(days=10))
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(1, 15))
        self.dossier(bien=autre, statut="en_cours", date_deb=jour(10, 1), date_fin=AUJOURDHUI - datetime.timedelta(days=5))
        niveaux = niveau_par_bien(evaluer(self.moi, AUJOURDHUI).alertes)
        self.assertEqual(niveaux, {self.bien.pk: ELEVE, autre.pk: ATTENTION})

    def test_a_property_without_alert_has_no_level_rather_than_a_reassuring_one(self):
        self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=jour(2, 1))
        self.assertEqual(niveau_par_bien(evaluer(self.moi, AUJOURDHUI).alertes), {})


class PerimetreTests(Base):
    def test_another_agency_anonymous_and_missing_users_see_nothing_of_mine(self):
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
        for qui in (self.etranger, AnonymousUser(), None):
            evaluation = evaluer(qui, AUJOURDHUI)
            self.assertEqual(evaluation.alertes, ())
        self.assertEqual(len(evaluer(self.collegue, AUJOURDHUI).alertes), 1)


class PrevisionTests(Base):
    def depenses(self, par_annee, bien=None):
        d, s = self.dossier(bien=bien), self.sinistre(bien=bien)
        for annee, montants in par_annee.items():
            for m in montants:
                self.ordre(d, s, montant_os=Decimal(m), date_creation=datetime.date(annee, 6, 1))

    def test_with_too_few_years_no_forecast_is_given_and_the_gap_is_stated(self):
        self.depenses({2024: ["100", "200", "300"], 2025: ["100", "200", "300"]})
        resultat = prevision_budget(self.moi, self.bien, AUJOURDHUI)
        self.assertIsInstance(resultat, Insuffisant)
        self.assertEqual((resultat.observe, resultat.requis), (2, MINIMUM_ANNEES))

    def test_with_enough_history_the_average_is_labelled_a_hypothesis_and_uses_exact_decimals(self):
        self.depenses({2023: ["100.10", "200.20"], 2024: ["300.30", "100.00"], 2025: ["50.05", "50.05"]})
        resultat = prevision_budget(self.moi, self.bien, AUJOURDHUI)
        self.assertEqual(resultat.methode, HYPOTHESE)
        self.assertEqual(resultat.annees, (2023, 2024, 2025))
        self.assertEqual((resultat.minimum, resultat.maximum), (Decimal("100.10"), Decimal("400.30")))
        # totaux annuels : 300,30 + 400,30 + 100,10 = 800,70 ; 800,70 / 3 = 266,90
        self.assertEqual(resultat.moyenne, Decimal("266.90"))
        self.assertIn("pas une prédiction", resultat.texte)

    def test_the_current_incomplete_year_and_other_properties_and_agencies_are_ignored(self):
        autre = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.depenses({2023: ["100", "100"], 2024: ["100", "100"], 2025: ["100", "100"], 2026: ["99999"]})
        self.depenses({2023: ["5000"]}, bien=autre)
        d, s = self.dossier(owner=self.etranger), self.sinistre(owner=self.etranger)
        self.ordre(d, s, montant_os=Decimal("7000"), date_creation=jour(1, 1, 2025))
        resultat = prevision_budget(self.moi, self.bien, AUJOURDHUI)
        self.assertEqual((resultat.moyenne, resultat.maximum), (Decimal("200.00"), Decimal("200.00")))

    def test_anonymous_and_unknown_property_give_no_forecast(self):
        self.assertIsInstance(prevision_budget(AnonymousUser(), self.bien, AUJOURDHUI), Insuffisant)
        self.assertIsInstance(prevision_budget(self.moi, None, AUJOURDHUI), Insuffisant)


class VolumeTests(Base):
    def _requetes(self, n):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        for i in range(n):
            bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation=f"Immeuble {n}-{i}")
            self.dossier(bien=bien, statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
            self.fuite(jour(3, 1), bien=bien)
            self.fuite(jour(9, 1), bien=bien)
        with CaptureQueriesContext(connection) as c:
            evaluation = evaluer(self.moi, AUJOURDHUI)
        return len(c), len(evaluation.alertes)

    def test_queries_do_not_grow_with_the_amount_of_data(self):
        petit, nb_petit = self._requetes(3)
        grand, nb_grand = self._requetes(80)
        self.assertEqual(petit, grand)
        self.assertGreater(nb_grand, nb_petit * 10)
