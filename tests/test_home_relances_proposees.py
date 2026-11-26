"""Phase 7, P7.2 : l'accueil signale les relances PROPOSÉES automatiquement qui attendent une relecture humaine.

Une proposition qui dort sans que personne la voie ne sert à rien : l'accueil compte celles qui sont encore à valider (brouillon, proposée
automatiquement, non validée, loyer encore en retard) et mène à la page des relances. Ce n'est pas une urgence : la ligne est « à préparer ».
Aucun envoi, aucune décision automatique.
"""
import datetime
from decimal import Decimal

from django.core import mail
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from annonces.home import ETAT_ATTENTION, construire_accueil
from md_locative.models import EcheanceLoyer, RelanceLoyer
from md_locative.propositions import proposer_relances
from tests.test_reminders import Base

TODAY = datetime.date.today()
PHRASE_UNE = "1 relance proposée automatiquement à valider"
PHRASE_DEUX = "2 relances proposées automatiquement à valider"


def lignes_a_valider(accueil):
    return [ligne for ligne in accueil.a_preparer if "proposée" in ligne.texte]


class AlerteTests(Base):
    def accueil(self, user=None):
        return construire_accueil(user or self.alice, TODAY)

    def test_without_any_proposal_the_home_shows_no_such_line(self):
        self.assertEqual(lignes_a_valider(self.accueil()), [])

    def test_one_proposal_waiting_for_review_is_counted_in_the_singular(self):
        proposer_relances(TODAY)
        (ligne,) = lignes_a_valider(self.accueil())
        self.assertEqual(ligne.texte, PHRASE_UNE)

    def test_two_proposals_are_counted_in_the_plural(self):
        self.due(20, -61)
        proposer_relances(TODAY)
        (ligne,) = lignes_a_valider(self.accueil())
        self.assertEqual(ligne.texte, PHRASE_DEUX)

    def test_the_line_is_to_prepare_not_urgent_and_the_unpaid_rent_stays_urgent(self):
        proposer_relances(TODAY)
        accueil = self.accueil()
        self.assertEqual(len(lignes_a_valider(accueil)), 1)
        self.assertEqual([ligne for ligne in accueil.urgentes if "proposée" in ligne.texte], [])
        self.assertTrue([ligne for ligne in accueil.urgentes if "loyer impayé" in ligne.texte])

    def test_the_line_leads_to_the_reminders_page_with_a_review_action(self):
        proposer_relances(TODAY)
        (ligne,) = lignes_a_valider(self.accueil())
        self.assertEqual(ligne.url, reverse("liste_relances"))
        self.assertEqual(ligne.action, "Relire et valider")

    def test_the_line_says_nothing_is_sent_before_a_person_validates(self):
        proposer_relances(TODAY)
        (ligne,) = lignes_a_valider(self.accueil())
        self.assertIn("Rien n'est envoyé", ligne.detail)
        self.assertIn("valid", ligne.detail)

    def test_a_validated_proposal_is_no_longer_counted(self):
        proposer_relances(TODAY)
        RelanceLoyer.objects.update(validee_le=datetime.datetime.now(datetime.timezone.utc), validee_par=self.bob)
        self.assertEqual(lignes_a_valider(self.accueil()), [])

    def test_a_manual_draft_is_never_counted(self):
        self.reminder(self.late, 1)
        self.assertEqual(lignes_a_valider(self.accueil()), [])

    def test_a_proposal_for_a_rent_paid_in_the_meantime_is_no_longer_counted(self):
        proposer_relances(TODAY)
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(montant_regle=Decimal("650"))
        self.assertEqual(lignes_a_valider(self.accueil()), [])

    def test_a_proposal_for_a_rent_whose_due_date_moved_to_the_future_is_no_longer_counted(self):
        proposer_relances(TODAY)
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(date_echeance=TODAY + datetime.timedelta(days=5))
        self.assertEqual(lignes_a_valider(self.accueil()), [])

    def test_a_rent_due_exactly_today_is_not_overdue_so_its_proposal_is_not_counted(self):
        proposer_relances(TODAY)
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(date_echeance=TODAY)
        self.assertEqual(lignes_a_valider(self.accueil()), [])

    def test_a_rent_due_yesterday_is_overdue_so_its_proposal_is_counted(self):
        proposer_relances(TODAY)
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(date_echeance=TODAY - datetime.timedelta(days=1))
        self.assertEqual(len(lignes_a_valider(self.accueil())), 1)

    def test_a_partially_paid_rent_still_counts(self):
        proposer_relances(TODAY)
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(montant_regle=Decimal("250"))
        self.assertEqual(len(lignes_a_valider(self.accueil())), 1)

    def test_each_agency_only_sees_its_own_proposals(self):
        self.due(30, -62, owner=self.carol)
        proposer_relances(TODAY)
        self.assertEqual(lignes_a_valider(self.accueil(self.alice))[0].texte, PHRASE_UNE)
        self.assertEqual(lignes_a_valider(self.accueil(self.carol))[0].texte, PHRASE_UNE)

    def test_a_colleague_of_the_same_agency_sees_the_same_proposals(self):
        proposer_relances(TODAY)
        self.assertEqual(lignes_a_valider(self.accueil(self.bob))[0].texte, PHRASE_UNE)
        self.assertEqual(lignes_a_valider(self.accueil(self.lea))[0].texte, PHRASE_UNE)

    def test_an_agency_without_any_overdue_rent_sees_nothing(self):
        proposer_relances(TODAY)
        self.assertEqual(lignes_a_valider(self.accueil(self.carol)), [], "l'agence C n'a aucun loyer en retard dans cette fixture")

    def test_the_proposal_line_never_counts_as_a_followed_item(self):
        avant = self.accueil().suivis
        proposer_relances(TODAY)
        self.assertEqual(self.accueil().suivis, avant)

    def test_the_number_of_queries_does_not_grow_with_the_number_of_proposals(self):
        proposer_relances(TODAY)
        with CaptureQueriesContext(connection) as une:
            self.accueil()
        for numero in range(40, 48):
            self.due(numero, -70 - numero)
        proposer_relances(TODAY)
        with CaptureQueriesContext(connection) as neuf:
            self.accueil()
        self.assertEqual(len(neuf), len(une))


class PageTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.bob)

    def page(self):
        return self.client.get(reverse("index_annones")).content.decode()

    def test_the_home_page_shows_the_proposals_waiting_and_the_link(self):
        proposer_relances(TODAY)
        page = self.page()
        self.assertIn(PHRASE_UNE, page)
        self.assertIn("Relire et valider", page)
        self.assertIn(reverse("liste_relances"), page)

    def test_the_home_page_shows_nothing_about_proposals_when_there_is_none(self):
        self.assertNotIn("proposée automatiquement", self.page())

    def test_the_home_page_stays_in_the_attention_state_while_a_proposal_waits(self):
        proposer_relances(TODAY)
        self.assertEqual(construire_accueil(self.bob, TODAY).etat, ETAT_ATTENTION)

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_showing_the_alert_never_sends_anything(self):
        proposer_relances(TODAY)
        self.page()
        self.assertEqual(mail.outbox, [])
        self.assertFalse(RelanceLoyer.objects.filter(statut=RelanceLoyer.STATUT_ENVOYEE).exists())
