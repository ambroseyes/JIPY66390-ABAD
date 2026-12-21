"""L1 pilote, INV-14 : « Pourquoi ce solde a-t-il changé ? » — explication CALCULÉE par les services métier, jamais rédigée à la main.

Étant donné une échéance fictive de 1 250 € ; quand elle reçoit 800 € ; alors le solde est 450 €, chaque ligne de l'explication est un mouvement du
journal, et un utilisateur d'une autre agence n'en voit ni le solde ni les pièces.
"""
import datetime
from decimal import Decimal

from django.urls import reverse

from md_locative.models import EcheanceLoyer, MouvementLoyer
from md_locative.reglements import ReglementRefuseError, annuler_reglement, enregistrer_reglement
from md_locative.solde import explication_solde
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

AUJOURDHUI = datetime.date(2026, 12, 15)


class BaseSolde(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.echeance = make(EcheanceLoyer, self.moi, bail=self.bail(), numero=1, montant=Decimal("1250.00"), montant_regle=Decimal("0.00"),
                             date_echeance=jour(12, 1))

    def regler(self, montant, cle, date=None, auteur=None):
        return enregistrer_reglement(self.echeance.pk, Decimal(montant), date or jour(12, 5), cle, auteur or self.moi, AUJOURDHUI)


class ExplicationTests(BaseSolde):
    def test_partial_payment_of_800_leaves_450_and_the_explanation_lists_the_movement(self):
        self.regler("800.00", "banque-001")
        explication = explication_solde(self.moi, self.echeance.pk, AUJOURDHUI)
        self.assertEqual((explication.montant_du, explication.regle, explication.reste_a_payer), (Decimal("1250.00"), Decimal("800.00"), Decimal("450.00")))
        self.assertEqual([(ligne.delta, ligne.reste_apres) for ligne in explication.lignes], [(Decimal("-800.00"), Decimal("450.00"))])
        self.assertEqual(explication.lignes[0].mouvement.cle_idempotence, "banque-001")
        self.assertIn("450,00 €", explication.phrase)
        self.assertTrue(explication.coherent)

    def test_reimporting_the_same_movement_changes_nothing(self):
        premier = self.regler("800.00", "banque-001")
        second = self.regler("800.00", "banque-001")
        self.assertTrue(second.rejoue)
        self.assertEqual(second.mouvement.pk, premier.mouvement.pk)
        self.assertEqual(MouvementLoyer.objects.filter(echeance=self.echeance).count(), 1)
        self.assertEqual(explication_solde(self.moi, self.echeance.pk, AUJOURDHUI).reste_a_payer, Decimal("450.00"))

    def test_a_distinct_second_movement_of_450_settles_the_due_date(self):
        self.regler("800.00", "banque-001")
        self.regler("450.00", "banque-002", jour(12, 9))
        explication = explication_solde(self.moi, self.echeance.pk, AUJOURDHUI)
        self.assertEqual(explication.reste_a_payer, Decimal("0.00"))
        self.assertEqual(explication.statut, EcheanceLoyer.STATUT_REGLE)
        self.assertEqual([ligne.reste_apres for ligne in explication.lignes], [Decimal("450.00"), Decimal("0.00")])

    def test_two_distinct_payments_of_the_same_amount_stay_possible_within_the_balance(self):
        self.regler("400.00", "a")
        self.regler("400.00", "b")
        self.assertEqual(explication_solde(self.moi, self.echeance.pk, AUJOURDHUI).reste_a_payer, Decimal("450.00"))

    def test_a_cancellation_is_a_reverse_movement_and_the_balance_goes_back_up(self):
        reglement = self.regler("800.00", "banque-001").mouvement
        annuler_reglement(reglement.pk, "rejet bancaire", self.moi)
        explication = explication_solde(self.moi, self.echeance.pk, AUJOURDHUI)
        self.assertEqual([ligne.delta for ligne in explication.lignes], [Decimal("-800.00"), Decimal("800.00")])
        self.assertEqual(explication.reste_a_payer, Decimal("1250.00"))
        self.assertIn("rejet bancaire", explication.lignes[1].mouvement.motif)

    def test_a_balance_settled_before_the_journal_is_shown_as_unjustified_never_invented(self):
        EcheanceLoyer.objects.filter(pk=self.echeance.pk).update(montant_regle=Decimal("300.00"))
        explication = explication_solde(self.moi, self.echeance.pk, AUJOURDHUI)
        self.assertEqual(explication.anterieur, Decimal("300.00"))
        self.assertEqual(explication.reste_a_payer, Decimal("950.00"))
        self.assertEqual(explication.lignes, ())
        self.assertIn("antérieur", explication.phrase.lower())

    def test_a_discrepancy_between_the_total_and_the_journal_is_flagged(self):
        self.regler("800.00", "k")
        EcheanceLoyer.objects.filter(pk=self.echeance.pk).update(montant_regle=Decimal("500.00"))
        self.assertFalse(explication_solde(self.moi, self.echeance.pk, AUJOURDHUI).coherent)

    def test_another_agency_gets_not_found_and_no_amount(self):
        self.regler("800.00", "k")
        with self.assertRaises(ReglementRefuseError):
            explication_solde(self.etranger, self.echeance.pk, AUJOURDHUI)


class VueSoldeTests(BaseSolde):
    def url(self):
        return reverse("solde_loyer", args=[self.echeance.pk])

    def test_the_page_shows_the_calculated_balance_and_the_source_movement(self):
        self.regler("800.00", "banque-001")
        self.client.force_login(self.moi)
        reponse = self.client.get(self.url())
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode()
        self.assertIn("450,00", contenu)
        self.assertIn("banque-001", contenu)
        self.assertIn("Pourquoi ce solde", contenu)

    def test_a_reader_can_see_the_explanation_but_not_act(self):
        self.regler("800.00", "k")
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_another_agency_sees_neither_balance_nor_movement(self):
        self.regler("800.00", "banque-001")
        self.client.force_login(self.etranger)
        reponse = self.client.get(self.url())
        self.assertEqual(reponse.status_code, 404)
        self.assertNotIn("banque-001", reponse.content.decode())
        self.assertNotIn("450", reponse.content.decode())

    def test_anonymous_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(self.url()).status_code, 302)

    def test_post_is_refused(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.post(self.url()).status_code, 405)
