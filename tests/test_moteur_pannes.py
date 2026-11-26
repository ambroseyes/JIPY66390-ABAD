"""evaluer() sous panne et en limite : le moteur échoue FERMÉ (jamais une date inventée) et ne répond jamais « conforme ».

Règles FICTIVES seulement (aucune règle légale). La seule entrée-sortie du moteur est la lecture des règles en base.
"""
import datetime
from unittest import mock

from django.db import DatabaseError, IntegrityError, OperationalError, transaction
from django.test import TestCase, override_settings

from md_conformite.models import PERIODICITE_MAXIMALE_EN_MOIS, RegleConformite
from md_conformite.moteur import Etat, ajouter_mois, evaluer
from tests.test_conformite_regle import regle

D = datetime.date
AUJOURD_HUI = D(2026, 11, 26)
PANNE = "base indisponible /var/interne/secret-disque"


@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class PanneDeLectureTests(TestCase):
    def setUp(self):
        self.regle = regle()

    def evaluer(self, depart=D(2025, 1, 31)):
        return evaluer(self.regle.code, self.regle.profil, depart, AUJOURD_HUI)

    def test_a_database_failure_while_reading_the_rules_propagates_and_never_answers(self):
        with mock.patch.object(RegleConformite.objects, "filter", side_effect=OperationalError(PANNE)), \
                self.assertRaises(OperationalError):
            self.evaluer()

    def test_any_database_error_family_propagates_the_same_way(self):
        for erreur in (OperationalError(PANNE), DatabaseError(PANNE)):
            with self.subTest(erreur=type(erreur).__name__), \
                    mock.patch.object(RegleConformite.objects, "filter", side_effect=erreur), self.assertRaises(DatabaseError):
                self.evaluer()

    def test_the_engine_does_not_swallow_a_failure_into_an_undetermined_answer_either(self):
        with mock.patch.object(RegleConformite.objects, "filter", side_effect=OperationalError(PANNE)):
            try:
                resultat = self.evaluer()
            except OperationalError:
                return
        self.fail(f"une panne ne doit pas devenir une réponse : {resultat}")

    def test_a_failure_leaves_the_rules_untouched(self):
        avant = list(RegleConformite.objects.values_list("pk", "statut", "periodicite_mois"))
        with mock.patch.object(RegleConformite.objects, "filter", side_effect=OperationalError(PANNE)), self.assertRaises(OperationalError):
            self.evaluer()
        self.assertEqual(list(RegleConformite.objects.values_list("pk", "statut", "periodicite_mois")), avant)


@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class CasLimitesDeCalculTests(TestCase):
    def test_the_maximum_period_from_the_earliest_possible_date_is_computed_not_overflowed(self):
        maximale = regle(code="regle-fictive-maximale", periodicite_mois=PERIODICITE_MAXIMALE_EN_MOIS)
        evaluation = evaluer(maximale.code, maximale.profil, D.min, AUJOURD_HUI)
        self.assertEqual(evaluation.etat, Etat.ECHEANCE_CALCULEE)
        self.assertEqual(evaluation.prochaine_echeance.year, 1 + PERIODICITE_MAXIMALE_EN_MOIS // 12)

    def test_the_maximum_period_from_today_stays_far_below_the_last_representable_year(self):
        maximale = regle(code="regle-fictive-maximale-bis", periodicite_mois=PERIODICITE_MAXIMALE_EN_MOIS)
        evaluation = evaluer(maximale.code, maximale.profil, AUJOURD_HUI, AUJOURD_HUI)
        self.assertEqual(evaluation.etat, Etat.ECHEANCE_CALCULEE)
        self.assertLess(evaluation.prochaine_echeance.year, D.max.year)

    def test_the_minimum_period_adds_exactly_one_month_at_the_end_of_a_short_month(self):
        un_mois = regle(code="regle-fictive-un-mois", periodicite_mois=1)
        evaluation = evaluer(un_mois.code, un_mois.profil, D(2026, 1, 31), AUJOURD_HUI)
        self.assertEqual(evaluation.prochaine_echeance, D(2026, 2, 28))

    def test_a_leap_day_start_is_brought_back_to_the_end_of_february_a_year_later(self):
        self.assertEqual(ajouter_mois(D(2024, 2, 29), 12), D(2025, 2, 28))
        self.assertEqual(ajouter_mois(D(2024, 2, 29), 48), D(2028, 2, 29))

    def test_a_year_end_start_crosses_the_year_boundary(self):
        self.assertEqual(ajouter_mois(D(2025, 12, 31), 1), D(2026, 1, 31))
        self.assertEqual(ajouter_mois(D(2025, 12, 31), 2), D(2026, 2, 28))

    def test_a_start_date_of_today_is_accepted_and_tomorrow_is_refused(self):
        r = regle(code="regle-fictive-limite-depart")
        self.assertEqual(evaluer(r.code, r.profil, AUJOURD_HUI, AUJOURD_HUI).etat, Etat.ECHEANCE_CALCULEE)
        self.assertEqual(evaluer(r.code, r.profil, AUJOURD_HUI + datetime.timedelta(days=1), AUJOURD_HUI).etat, Etat.INDETERMINE)

    def test_the_database_itself_refuses_to_corrupt_a_validated_rule_by_a_direct_write(self):
        corrompue = regle(code="regle-fictive-corrompue")
        with self.assertRaises(IntegrityError), transaction.atomic():
            RegleConformite.objects.filter(pk=corrompue.pk).update(source="")   # contourne le modèle : la contrainte de base l'arrête
        corrompue.refresh_from_db()
        self.assertEqual(corrompue.source, "SOURCE FICTIVE : exemple de test")

    def test_an_incomplete_rule_is_refused_by_the_engine_even_if_the_database_check_were_bypassed(self):
        incomplete = regle(code="regle-fictive-incomplete")
        with mock.patch.object(RegleConformite, "manques", return_value=["la source"]):
            evaluation = evaluer(incomplete.code, incomplete.profil, D(2025, 1, 31), AUJOURD_HUI)
        self.assertEqual(evaluation.etat, Etat.INDETERMINE)
        self.assertTrue(any("incomplète" in motif for motif in evaluation.motifs), evaluation.motifs)

    def test_the_answer_never_says_conforme_whatever_the_case(self):
        r = regle(code="regle-fictive-jamais-conforme")
        for depart in (D(2025, 1, 31), D(2000, 1, 1), AUJOURD_HUI, None):
            with self.subTest(depart=depart):
                evaluation = evaluer(r.code, r.profil, depart, AUJOURD_HUI)
                self.assertIn(evaluation.etat, (Etat.ECHEANCE_CALCULEE, Etat.INDETERMINE))
                self.assertNotIn("conforme", f"{evaluation.etat} {evaluation.motifs}".lower().replace("non conforme", ""))


@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class PointDeDepartInconnuTests(TestCase):
    """Le point de départ n'est jamais deviné : inconnu, la date n'est pas calculée et le motif le dit."""

    def test_an_unknown_start_date_is_undetermined_and_says_it_is_never_guessed(self):
        r = regle(code="regle-fictive-depart-inconnu")
        evaluation = evaluer(r.code, r.profil, None, AUJOURD_HUI)
        self.assertEqual(evaluation.etat, Etat.INDETERMINE)
        self.assertIsNone(evaluation.prochaine_echeance)
        self.assertTrue(any("jamais deviné" in motif for motif in evaluation.motifs), evaluation.motifs)


class ReglesFictivesHorsTestsTests(TestCase):
    """Sans l'autorisation explicite des tests, une règle fictive (jeu de test) est refusée : jamais une date issue d'une fausse règle."""

    def test_a_fictive_validated_rule_is_refused_when_the_setting_is_off(self):
        with override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True):
            r = regle(code="regle-fictive-refusee")
        with override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=False):
            evaluation = evaluer(r.code, r.profil, D(2025, 1, 31), AUJOURD_HUI)
        self.assertEqual(evaluation.etat, Etat.INDETERMINE)
        self.assertIsNone(evaluation.prochaine_echeance)
        self.assertTrue(any("fictives" in motif for motif in evaluation.motifs), evaluation.motifs)

    def test_the_same_rule_is_accepted_when_the_test_setting_is_on(self):
        with override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True):
            r = regle(code="regle-fictive-acceptee")
            evaluation = evaluer(r.code, r.profil, D(2025, 1, 31), AUJOURD_HUI)
        self.assertEqual(evaluation.etat, Etat.ECHEANCE_CALCULEE)

    def test_the_production_default_of_the_setting_is_off(self):
        from django.conf import settings
        self.assertIs(settings.CONFORMITE_ACCEPTE_REGLES_FICTIVES, False)
