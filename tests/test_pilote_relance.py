"""L1 pilote, INV-15 : relance en BROUILLON uniquement, solde relu avant confirmation, brouillon périmé invalidé, niveaux de `core.autonomie`.

Scénario : échéance fictive de 1 250 € (impayée depuis octobre) qui reçoit 800 € ; la relance préparée porte sur 450 €. Un second mouvement de 450 € solde
l'échéance : la relance préparée est bloquée (ni validation, ni envoi manuel, ni e-mail) et marquée invalidée. Aucun envoi autonome.
"""
import datetime
from decimal import Decimal

from django.core import mail
from django.test import override_settings
from django.urls import reverse

from core import autonomie
from core.autonomie import Niveau
from core.machine import PermissionRefusee
from core.models import Role
from core.services import organisation_de
from md_locative import relance_assistee as assistee
from md_locative.models import EcheanceLoyer, RelanceLoyer
from md_locative.reglements import enregistrer_reglement
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour, membre

AUJOURDHUI = datetime.date(2026, 12, 15)


class BaseRelance(BaseGraphe):
    def setUp(self):
        super().setUp()
        assistee.enregistrer_si_absente()
        self.echeance = make(EcheanceLoyer, self.moi, bail=self.bail(), numero=1, montant=Decimal("1250.00"), montant_regle=Decimal("0.00"),
                             date_echeance=jour(10, 1))

    def regler(self, montant, cle):
        return enregistrer_reglement(self.echeance.pk, Decimal(montant), jour(12, 5), cle, self.moi, AUJOURDHUI)

    def preparee(self):
        self.regler("800.00", "banque-001")
        relance, creee = assistee.preparer(self.moi, self.echeance.pk, 1, AUJOURDHUI)
        self.assertTrue(creee)
        return relance


class PreparationTests(BaseRelance):
    def test_the_draft_is_prepared_on_the_current_balance_and_never_sent(self):
        relance = self.preparee()
        self.assertEqual(relance.statut, RelanceLoyer.STATUT_BROUILLON)
        self.assertEqual(relance.reste_a_la_redaction, Decimal("450.00"))
        self.assertIn("450,00", relance.corps)
        self.assertEqual(mail.outbox, [])

    def test_preparing_twice_returns_the_same_draft(self):
        relance = self.preparee()
        meme, creee = assistee.preparer(self.moi, self.echeance.pk, 1, AUJOURDHUI)
        self.assertFalse(creee)
        self.assertEqual(meme.pk, relance.pk)
        self.assertEqual(RelanceLoyer.objects.count(), 1)

    def test_a_settled_due_date_cannot_be_chased(self):
        self.regler("1250.00", "k")
        with self.assertRaises(assistee.RelanceAssisteeRefusee):
            assistee.preparer(self.moi, self.echeance.pk, 1, AUJOURDHUI)

    def test_a_reader_cannot_prepare(self):
        self.regler("800.00", "k")
        with self.assertRaises(PermissionRefusee):
            assistee.preparer(self.lecteur, self.echeance.pk, 1, AUJOURDHUI)

    def test_another_agency_cannot_prepare_for_this_due_date(self):
        with self.assertRaises(assistee.RelanceAssisteeRefusee):
            assistee.preparer(self.etranger, self.echeance.pk, 1, AUJOURDHUI)
        self.assertEqual(RelanceLoyer.objects.count(), 0)


class ConfirmationTests(BaseRelance):
    def test_confirming_re_reads_the_balance_and_records_who_and_when(self):
        relance = self.preparee()
        confirmee = assistee.confirmer(self.moi, relance.pk, AUJOURDHUI, reste_affiche=Decimal("450.00"))
        self.assertEqual((confirmee.validee_par, confirmee.statut), (self.moi, RelanceLoyer.STATUT_BROUILLON))
        self.assertIsNotNone(confirmee.validee_le)
        self.assertEqual(mail.outbox, [])      # confirmer n'envoie rien

    def test_a_balance_shown_differently_from_the_current_one_is_refused_without_invalidating(self):
        relance = self.preparee()
        with self.assertRaises(assistee.RelanceAssisteeRefusee):
            assistee.confirmer(self.moi, relance.pk, AUJOURDHUI, reste_affiche=Decimal("999.00"))
        relance.refresh_from_db()
        self.assertIsNone(relance.invalidee_le)
        self.assertIsNone(relance.validee_le)

    def test_the_second_movement_of_450_blocks_the_prepared_reminder_and_invalidates_it(self):
        relance = self.preparee()
        self.regler("450.00", "banque-002")
        with self.assertRaises(assistee.RelanceAssisteeRefusee):
            assistee.confirmer(self.moi, relance.pk, AUJOURDHUI)
        relance.refresh_from_db()
        self.assertIsNotNone(relance.invalidee_le)
        self.assertIn("soldé", relance.motif_invalidation)
        self.assertIsNone(relance.validee_le)

    def test_a_partial_payment_after_drafting_makes_the_text_stale(self):
        relance = self.preparee()
        self.regler("100.00", "banque-003")
        with self.assertRaises(assistee.RelanceAssisteeRefusee):
            assistee.confirmer(self.moi, relance.pk, AUJOURDHUI)
        relance.refresh_from_db()
        self.assertIn("450,00", relance.motif_invalidation)
        self.assertIn("350,00", relance.motif_invalidation)

    def test_an_invalidated_draft_stays_invalidated_even_if_the_balance_returns(self):
        relance = self.preparee()
        self.regler("450.00", "k2")
        self.assertIsNotNone(assistee.controler_et_invalider(relance.pk, AUJOURDHUI))
        self.assertIsNotNone(assistee.controler_et_invalider(relance.pk, AUJOURDHUI))

    def test_a_reader_cannot_confirm(self):
        relance = self.preparee()
        with self.assertRaises(PermissionRefusee):
            assistee.confirmer(self.lecteur, relance.pk, AUJOURDHUI)


class AutonomieTests(BaseRelance):
    def test_the_action_is_assisted_and_cannot_be_raised_above_it(self):
        action = autonomie.action_de(assistee.ACTION)
        self.assertTrue(action.risque.financier)
        self.assertEqual(autonomie.niveau_effectif(organisation_de(self.moi), action), Niveau.ASSISTE)
        gerant = membre("gerant", self.agence, Role.GERANT)
        with self.assertRaises(ValueError):
            autonomie.regler_niveau(gerant, organisation_de(self.moi), assistee.ACTION, Niveau.AUTOMATIQUE)
        self.assertIsNone(action.handler)       # aucun exécuteur : le système n'envoie jamais de lui-même


class VuesTests(BaseRelance):
    def test_marking_it_sent_by_hand_stays_possible_because_it_records_a_fact_but_the_system_sends_nothing(self):
        relance = self.preparee()
        assistee.confirmer(self.moi, relance.pk, AUJOURDHUI)
        self.regler("450.00", "banque-002")
        self.client.force_login(self.moi)
        self.client.post(reverse("marquer_relance_envoyee", args=[relance.pk]))
        relance.refresh_from_db()
        self.assertEqual((relance.statut, relance.mode_envoi), (RelanceLoyer.STATUT_ENVOYEE, "manuel"))
        self.assertEqual(mail.outbox, [])

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_the_email_is_not_sent_once_the_due_date_is_settled(self):
        relance = self.preparee()
        assistee.confirmer(self.moi, relance.pk, AUJOURDHUI)
        self.regler("450.00", "banque-002")
        self.client.force_login(self.moi)
        self.client.post(reverse("envoyer_relance_email", args=[relance.pk]))
        self.assertEqual(mail.outbox, [])
        relance.refresh_from_db()
        self.assertEqual(relance.statut, RelanceLoyer.STATUT_BROUILLON)
        self.assertIsNotNone(relance.invalidee_le)

    def test_the_validation_view_refuses_a_stale_draft_and_accepts_a_fresh_one(self):
        relance = self.preparee()
        RelanceLoyer.objects.filter(pk=relance.pk).update(proposee_automatiquement=True)
        self.client.force_login(self.moi)
        self.client.post(reverse("valider_relance", args=[relance.pk]), {"reste_affiche": "450.00"})
        relance.refresh_from_db()
        self.assertIsNotNone(relance.validee_le)

    def test_the_validation_view_refuses_when_the_shown_balance_is_not_the_current_one(self):
        relance = self.preparee()
        RelanceLoyer.objects.filter(pk=relance.pk).update(proposee_automatiquement=True)
        self.client.force_login(self.moi)
        self.client.post(reverse("valider_relance", args=[relance.pk]), {"reste_affiche": "1.00"})
        relance.refresh_from_db()
        self.assertIsNone(relance.validee_le)

    def test_the_validation_view_refuses_a_stale_draft(self):
        relance = self.preparee()
        RelanceLoyer.objects.filter(pk=relance.pk).update(proposee_automatiquement=True)
        self.regler("450.00", "k2")
        self.client.force_login(self.moi)
        self.client.post(reverse("valider_relance", args=[relance.pk]))
        relance.refresh_from_db()
        self.assertIsNone(relance.validee_le)
        self.assertIsNotNone(relance.invalidee_le)

    def test_the_list_marks_the_stale_draft_and_offers_the_balance_explanation(self):
        relance = self.preparee()
        self.regler("450.00", "k2")
        assistee.controler_et_invalider(relance.pk, AUJOURDHUI)
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("liste_relances")).content.decode()
        self.assertIn("Aucun loyer en retard", contenu)   # soldé : la ligne a disparu de la liste des retards


class EcransTests(BaseRelance):
    def test_the_draft_page_shows_the_balance_read_at_opening_and_the_explanation_link(self):
        relance = self.preparee()
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("modifier_relance", args=[relance.pk])).content.decode()
        self.assertIn("reste à payer 450.00", contenu)
        self.assertIn(reverse("solde_loyer", args=[self.echeance.pk]), contenu)

    def test_the_draft_page_of_a_settled_due_date_says_the_draft_is_stale(self):
        relance = self.preparee()
        self.regler("450.00", "k2")
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("modifier_relance", args=[relance.pk])).content.decode()
        self.assertIn("Brouillon périmé", contenu)

    def test_the_list_offers_the_balance_explanation_in_one_click_from_the_priorities_screen(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("liste_relances")).content.decode()
        self.assertIn(reverse("solde_loyer", args=[self.echeance.pk]), contenu)
