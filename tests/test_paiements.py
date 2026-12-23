"""D-SAAS-1 (décision du 2026-12-02) : plusieurs systèmes de paiement peuvent être branchés, sans en figer un seul.

Un fournisseur lit et AUTHENTIFIE une notification de paiement ; la confirmation, elle, est unique et idempotente : un même paiement reçu deux fois n'active qu'une fois.
Le montant et la devise sont comparés au plan côté serveur (voir test_webhook_paiement_securise) ; aucune clé de prestataire n'est écrite dans le code.
"""
import datetime
import hashlib
import hmac
import json
import secrets
import time
from decimal import Decimal
from unittest import mock

from django.db import OperationalError
from django.test import TestCase, override_settings
from django.urls import reverse

from abonnements.models import Abonnement, EvenementAbonnement, PaiementRecu, Plan
from abonnements.paiement import (TAILLE_MAX_NOTIFICATION, FournisseurManuel, FournisseurSigne, NotificationPaiement, PaiementRefuseError,
                                  confirmer_paiement, fournisseur, fournisseurs_disponibles)
from core.models import Organisation

SECRET = secrets.token_urlsafe(24)      # généré à chaque exécution : jamais de secret littéral, même factice
REFERENCE, MONTANT, DEVISE = "pay_1", "49.90", "EUR"
RETRY_APRES = "30"
ABONNEMENT_INCONNU = 999_999
AUJOURDHUI = datetime.date(2026, 12, 2)
SIGNE = "abonnements.paiement.FournisseurSigne"
MANUEL = "abonnements.paiement.FournisseurManuel"


def corps_signe(**champs):
    corps = json.dumps({"reference": REFERENCE, "abonnement_id": 0, "montant": MONTANT, "devise": DEVISE, "emis_le": int(time.time()), **champs}).encode()
    return corps, {"X-Signature": "sha256=" + hmac.new(SECRET.encode(), corps, hashlib.sha256).hexdigest()}


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.plan = Plan.objects.create(code="pro", nom="Pro", prix_mensuel=Decimal("49.90"))
        self.abonnement = Abonnement.objects.create(organisation=self.agence, plan=self.plan, statut=Abonnement.ESSAI, debut=AUJOURDHUI,
                                                    essai_fin=AUJOURDHUI + datetime.timedelta(days=45))


@override_settings(ABONNEMENTS_FOURNISSEURS=[MANUEL, SIGNE], ABONNEMENTS_WEBHOOK_SECRET=SECRET)
class RegistreTests(Base):
    def test_several_providers_can_be_enabled_at_once_and_are_found_by_code(self):
        self.assertEqual(sorted(fournisseurs_disponibles()), ["manuel", "signe"])
        self.assertIsInstance(fournisseur("manuel"), FournisseurManuel)
        self.assertIsInstance(fournisseur("signe"), FournisseurSigne)

    @override_settings(ABONNEMENTS_FOURNISSEURS=[MANUEL])
    def test_a_provider_that_is_not_enabled_is_unknown(self):
        with self.assertRaises(KeyError):
            fournisseur("signe")

    @override_settings(ABONNEMENTS_FOURNISSEURS=["abonnements.paiement.Inexistant"])
    def test_a_bad_configuration_fails_with_a_clear_message_not_a_stack_trace_at_request_time(self):
        with self.assertRaisesMessage(PaiementRefuseError, "configuration"):
            fournisseurs_disponibles()

    def test_the_manual_provider_never_accepts_a_notification(self):
        with self.assertRaises(PaiementRefuseError):
            FournisseurManuel().lire_notification(b"{}", {})


@override_settings(ABONNEMENTS_WEBHOOK_SECRET=SECRET)
class FournisseurSigneTests(Base):
    def lire(self, corps, entetes):
        return FournisseurSigne().lire_notification(corps, entetes)

    def test_a_correctly_signed_notification_is_read(self):
        corps, entetes = corps_signe(abonnement_id=self.abonnement.pk)
        notification = self.lire(corps, entetes)
        self.assertEqual(notification, NotificationPaiement(REFERENCE, self.abonnement.pk, Decimal(MONTANT), DEVISE, notification.emis_le))

    def test_a_wrong_or_missing_signature_is_refused(self):
        corps, _ = corps_signe(abonnement_id=self.abonnement.pk)
        for entetes in ({}, {"X-Signature": "sha256=" + "0" * 64}, {"X-Signature": "pas-une-signature"}):
            with self.subTest(entetes), self.assertRaises(PaiementRefuseError):
                self.lire(corps, entetes)

    def test_a_tampered_body_is_refused(self):
        corps, entetes = corps_signe(abonnement_id=self.abonnement.pk)
        with self.assertRaises(PaiementRefuseError):
            self.lire(corps.replace(MONTANT.encode(), b"0.01"), entetes)

    @override_settings(ABONNEMENTS_WEBHOOK_SECRET="")
    def test_without_a_configured_secret_nothing_is_accepted(self):
        corps, entetes = corps_signe(abonnement_id=self.abonnement.pk)
        with self.assertRaises(PaiementRefuseError):
            self.lire(corps, entetes)

    def test_malformed_content_is_refused_with_a_clear_message(self):
        corps = b"pas du json"
        entetes = {"X-Signature": "sha256=" + hmac.new(SECRET.encode(), corps, hashlib.sha256).hexdigest()}
        with self.assertRaises(PaiementRefuseError):
            self.lire(corps, entetes)
        corps, entetes = corps_signe(abonnement_id="x")
        with self.assertRaises(PaiementRefuseError):
            self.lire(corps, entetes)


class CasLimitesTests(Base):
    def lire_json(self, **champs):
        corps, entetes = corps_signe(abonnement_id=self.abonnement.pk, **champs)
        return FournisseurSigne().lire_notification(corps, entetes)

    @override_settings(ABONNEMENTS_WEBHOOK_SECRET=SECRET)
    def test_a_missing_null_or_empty_field_is_refused(self):
        for champ in ("reference", "montant", "devise"):
            for valeur in (None, ""):
                with self.subTest(champ=champ, valeur=valeur), self.assertRaises(PaiementRefuseError):
                    self.lire_json(**{champ: valeur})
        corps = json.dumps({"reference": REFERENCE, "abonnement_id": self.abonnement.pk, "montant": MONTANT, "emis_le": int(time.time())}).encode()      # devise absente
        entetes = {"X-Signature": "sha256=" + hmac.new(SECRET.encode(), corps, hashlib.sha256).hexdigest()}
        with self.assertRaises(PaiementRefuseError):
            FournisseurSigne().lire_notification(corps, entetes)

    @override_settings(ABONNEMENTS_WEBHOOK_SECRET=SECRET)
    def test_a_zero_negative_or_non_numeric_amount_is_refused(self):
        for montant in ("0", "0.00", "-5", "abc", "NaN", "Infinity"):
            with self.subTest(montant=montant), self.assertRaises(PaiementRefuseError):
                self.lire_json(montant=montant)

    @override_settings(ABONNEMENTS_WEBHOOK_SECRET=SECRET)
    def test_an_empty_body_is_refused(self):
        entetes = {"X-Signature": "sha256=" + hmac.new(SECRET.encode(), b"", hashlib.sha256).hexdigest()}
        with self.assertRaises(PaiementRefuseError):
            FournisseurSigne().lire_notification(b"", entetes)

    @override_settings(ABONNEMENTS_FOURNISSEURS=[SIGNE], ABONNEMENTS_WEBHOOK_SECRET=SECRET)
    def test_the_size_limit_is_exact(self):
        url = reverse("paiement_notification", args=["signe"])
        au_plus = self.client.post(url, data=b"x" * TAILLE_MAX_NOTIFICATION, content_type="application/json")
        trop = self.client.post(url, data=b"x" * (TAILLE_MAX_NOTIFICATION + 1), content_type="application/json")
        self.assertEqual((au_plus.status_code, trop.status_code), (400, 413))      # 400 : accepté en taille, refusé faute de signature


class ConfirmationTests(Base):
    def notification(self, reference=REFERENCE):
        return NotificationPaiement(reference, self.abonnement.pk, Decimal(MONTANT), DEVISE)

    def test_a_payment_activates_a_trial_and_records_who_and_why(self):
        confirmer_paiement(self.notification(), "signe")
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, Abonnement.ACTIF)
        evenement = EvenementAbonnement.objects.get(abonnement=self.abonnement)
        self.assertIsNone(evenement.auteur)
        self.assertIn("signe", evenement.motif)
        self.assertIn(REFERENCE, evenement.motif)

    def test_the_same_payment_received_twice_activates_and_records_once(self):
        confirmer_paiement(self.notification(), "signe")
        confirmer_paiement(self.notification(), "signe")
        self.assertEqual(PaiementRecu.objects.count(), 1)
        self.assertEqual(EvenementAbonnement.objects.count(), 1)

    def test_the_same_reference_from_two_providers_is_two_payments(self):
        confirmer_paiement(self.notification(), "signe")
        confirmer_paiement(self.notification(), "autre")
        self.assertEqual(PaiementRecu.objects.count(), 2)

    def test_an_unpaid_subscription_is_reactivated(self):
        Abonnement.objects.filter(pk=self.abonnement.pk).update(statut=Abonnement.IMPAYE)
        confirmer_paiement(self.notification(), "signe")
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, Abonnement.ACTIF)

    def test_a_suspended_or_terminated_subscription_is_never_reopened_by_a_payment(self):
        for statut in (Abonnement.SUSPENDU, Abonnement.RESILIE):
            with self.subTest(statut):
                Abonnement.objects.filter(pk=self.abonnement.pk).update(statut=statut)
                confirmer_paiement(self.notification(f"pay_{statut}"), "signe")
                self.abonnement.refresh_from_db()
                self.assertEqual(self.abonnement.statut, statut)
        self.assertEqual(PaiementRecu.objects.count(), 2)      # le paiement est enregistré : l'exploitant tranchera

    def test_an_unknown_subscription_is_refused(self):
        with self.assertRaises(PaiementRefuseError):
            confirmer_paiement(NotificationPaiement("pay_x", ABONNEMENT_INCONNU, Decimal("1"), DEVISE), "signe")


@override_settings(ABONNEMENTS_FOURNISSEURS=[MANUEL, SIGNE], ABONNEMENTS_WEBHOOK_SECRET=SECRET)
class NotificationHttpTests(Base):
    def poster(self, code="signe", corps=None, entetes=None):
        if corps is None:
            corps, signes = corps_signe(abonnement_id=self.abonnement.pk)
            entetes = signes if entetes is None else entetes
        return self.client.post(reverse("paiement_notification", args=[code]), data=corps, content_type="application/json",
                                headers=entetes or {})

    def test_a_valid_notification_activates_the_subscription_without_any_login(self):
        reponse = self.poster()
        self.assertEqual((reponse.status_code, reponse.json()), (200, {"status": "ok"}))
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, Abonnement.ACTIF)

    def test_a_bad_signature_is_a_400_with_no_detail_and_changes_nothing(self):
        reponse = self.poster(entetes={"X-Signature": "sha256=" + "0" * 64})
        self.assertEqual(reponse.status_code, 400)
        self.assertNotIn(SECRET, reponse.content.decode())
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, Abonnement.ESSAI)

    def test_an_unknown_provider_is_a_404_and_only_post_is_accepted(self):
        self.assertEqual(self.poster(code="inconnu").status_code, 404)
        self.assertEqual(self.client.get(reverse("paiement_notification", args=["signe"])).status_code, 405)

    def test_a_database_outage_asks_the_provider_to_retry(self):
        with mock.patch("abonnements.views.confirmer_paiement", side_effect=OperationalError("detail-secret-de-base")), \
                self.assertLogs("abonnements.views", level="ERROR"):
            reponse = self.poster()
        self.assertEqual(reponse.status_code, 503)
        self.assertEqual(reponse["Retry-After"], RETRY_APRES)
        self.assertNotIn("detail-secret-de-base", reponse.content.decode())

    def test_a_real_database_failure_inside_the_service_also_asks_the_provider_to_retry(self):
        with mock.patch("abonnements.paiement.Abonnement.objects") as objets, self.assertLogs("abonnements", level="ERROR"):
            objets.select_for_update.return_value.filter.side_effect = OperationalError("detail-secret-de-base")
            reponse = self.poster()
        self.assertEqual((reponse.status_code, reponse["Retry-After"]), (503, RETRY_APRES))
        self.assertNotIn("detail-secret-de-base", reponse.content.decode())

    def test_an_oversized_body_is_refused(self):
        reponse = self.poster(corps=b"x" * 200_000, entetes={})
        self.assertEqual(reponse.status_code, 413)

    def test_the_notification_route_is_not_subject_to_the_subscription_lock(self):
        Abonnement.objects.filter(pk=self.abonnement.pk).update(statut=Abonnement.RESILIE)
        self.assertEqual(self.poster().status_code, 200)       # sinon un paiement ne pourrait jamais rouvrir une agence fermée
