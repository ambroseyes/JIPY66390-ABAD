"""SEC-15 (webhooks/paiement) : un fournisseur factice prouve le socle de sécurité d'une notification de paiement.

Le paiement réel n'existe pas (simulé) : ces tests prouvent le SOCLE (authentification, fenêtre anti-rejeu, unicité d'événement, montant, devise,
bénéficiaire, refus par défaut), pas la sécurité d'un prestataire réel. Aucun secret littéral : généré à chaque exécution.
"""
import datetime
import hashlib
import hmac
import json
import secrets
import time
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from abonnements.models import Abonnement, EvenementAbonnement, PaiementRecu, Plan
from abonnements.paiement import FournisseurSigne, NotificationPaiement, PaiementRefuseError, confirmer_paiement
from core.models import Organisation

SECRET = secrets.token_urlsafe(24)
SIGNE = "abonnements.paiement.FournisseurSigne"
PRIX = Decimal("49.90")
AUJOURDHUI = datetime.date(2026, 12, 2)


def signer(corps: bytes, secret: str = SECRET) -> dict:
    return {"X-Signature": "sha256=" + hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()}


def notification_signee(abonnement_id, secret=SECRET, **champs):
    donnees = {"reference": "evt_1", "abonnement_id": abonnement_id, "montant": str(PRIX), "devise": "EUR", "emis_le": int(time.time()), **champs}
    donnees = {cle: valeur for cle, valeur in donnees.items() if valeur is not ...}      # `...` retire le champ
    corps = json.dumps(donnees).encode()
    return corps, signer(corps, secret)


@override_settings(ABONNEMENTS_FOURNISSEURS=[SIGNE], ABONNEMENTS_WEBHOOK_SECRET=SECRET)
class WebhookSecuriseTests(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.plan = Plan.objects.create(code="pro", nom="Pro", prix_mensuel=PRIX)
        self.abonnement = Abonnement.objects.create(organisation=self.agence, plan=self.plan, statut=Abonnement.ESSAI, debut=AUJOURDHUI)
        self.url = reverse("paiement_notification", args=["signe"])

    def poster(self, corps, entetes):
        return self.client.post(self.url, data=corps, content_type="application/json", headers=entetes)

    def assert_sans_effet(self):
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, Abonnement.ESSAI)
        self.assertEqual((PaiementRecu.objects.count(), EvenementAbonnement.objects.count()), (0, 0))

    def test_an_unauthenticated_notification_is_refused(self):
        corps, _ = notification_signee(self.abonnement.pk)
        reponse = self.poster(corps, {})
        self.assertEqual(reponse.status_code, 400)
        self.assert_sans_effet()

    def test_a_notification_signed_with_another_secret_is_refused(self):
        corps, entetes = notification_signee(self.abonnement.pk, secret=secrets.token_urlsafe(24))
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_a_valid_notification_is_accepted_once_and_a_replay_changes_nothing_more(self):
        corps, entetes = notification_signee(self.abonnement.pk)
        self.assertEqual(self.poster(corps, entetes).status_code, 200)
        self.assertEqual(self.poster(corps, entetes).status_code, 200)       # rejeu exact : idempotent, aucun second paiement
        self.assertEqual((PaiementRecu.objects.count(), EvenementAbonnement.objects.count()), (1, 1))

    def test_a_replayed_event_id_with_another_amount_is_refused(self):
        corps, entetes = notification_signee(self.abonnement.pk)
        self.poster(corps, entetes)
        autre, entetes_autre = notification_signee(self.abonnement.pk, montant="1.00")
        self.assertEqual(self.poster(autre, entetes_autre).status_code, 400)
        self.assertEqual(PaiementRecu.objects.get().montant, PRIX)

    def test_a_signed_but_stale_notification_is_refused_outside_the_replay_window(self):
        corps, entetes = notification_signee(self.abonnement.pk, emis_le=int(time.time()) - 3600)
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_a_notification_dated_in_the_future_is_refused(self):
        corps, entetes = notification_signee(self.abonnement.pk, emis_le=int(time.time()) + 3600)
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_a_signed_notification_without_timestamp_is_refused_by_default(self):
        corps, entetes = notification_signee(self.abonnement.pk, emis_le=...)
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_a_gigantic_integer_timestamp_is_a_400_not_a_500(self):
        self.client.raise_request_exception = False
        corps = ('{"reference": "evt_big", "abonnement_id": %d, "montant": "%s", "devise": "EUR", "emis_le": 1%s}' % (self.abonnement.pk, PRIX, "0" * 400)).encode()
        self.assertEqual(self.poster(corps, signer(corps)).status_code, 400)
        self.assert_sans_effet()

    def test_a_non_numeric_timestamp_is_refused(self):
        for valeur in ("hier", None, True, 1e400, -1):
            with self.subTest(valeur=valeur):
                corps, entetes = notification_signee(self.abonnement.pk, emis_le=valeur)
                self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_a_different_amount_is_refused_and_activates_nothing(self):
        for montant in ("0.01", "49.89", "49.91", "4990", "100.00"):
            with self.subTest(montant=montant):
                corps, entetes = notification_signee(self.abonnement.pk, reference=f"evt_{montant}", montant=montant)
                self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_a_different_currency_is_refused(self):
        corps, entetes = notification_signee(self.abonnement.pk, devise="USD")
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_a_payment_for_an_unknown_beneficiary_is_refused(self):
        corps, entetes = notification_signee(999_999)
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assertEqual(PaiementRecu.objects.count(), 0)

    def test_the_expected_amount_comes_from_the_server_plan_not_from_the_notification(self):
        Plan.objects.filter(pk=self.plan.pk).update(prix_mensuel=Decimal("99.00"))
        corps, entetes = notification_signee(self.abonnement.pk)       # 49,90 : ancien prix
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()

    def test_the_service_itself_refuses_a_wrong_amount_whatever_the_provider(self):
        with self.assertRaises(PaiementRefuseError):
            confirmer_paiement(NotificationPaiement("evt_x", self.abonnement.pk, Decimal("1.00"), "EUR"), "signe")
        self.assert_sans_effet()

    def test_a_browser_redirect_never_confirms_a_payment(self):
        """Aucune route de retour navigateur ne valide un paiement : seules la notification signée et l'exploitant changent le statut."""
        self.client.force_login(self.agence_user())
        for chemin in ("/abonnement/", "/abonnement/changer/", "/abonnement/renouveler/"):
            self.client.get(chemin + "?statut=actif&paiement=ok&reference=evt_1")
            self.client.post(chemin, {"statut": "actif", "paiement": "ok", "reference": "evt_1", "montant": str(PRIX)})
        self.assert_sans_effet()

    def agence_user(self):
        from django.contrib.auth import get_user_model
        return get_user_model().objects.create_user(f"u-{secrets.token_hex(4)}", password=secrets.token_urlsafe(16))

    def test_the_comparison_of_signatures_goes_through_compare_digest(self):
        """LIMITE : ce test prouve seulement que `hmac.compare_digest` est appelé ; il ne mesure PAS le temps d'exécution (une mesure de durée serait instable)."""
        with mock.patch("abonnements.paiement.hmac.compare_digest", wraps=hmac.compare_digest) as comparaison:
            corps, entetes = notification_signee(self.abonnement.pk)
            FournisseurSigne().lire_notification(corps, entetes)
        self.assertTrue(comparaison.called)

    @override_settings(ABONNEMENTS_WEBHOOK_SECRET="")
    def test_without_a_configured_secret_everything_is_refused(self):
        corps, entetes = notification_signee(self.abonnement.pk, secret="x")
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        self.assert_sans_effet()


@override_settings(ABONNEMENTS_FOURNISSEURS=[SIGNE], ABONNEMENTS_WEBHOOK_SECRET=SECRET)
class TraceDesRefusTests(TestCase):
    """Un refus d'une notification AUTHENTIFIÉE laisse une trace persistante (rapprochement) ; ni signature ni corps brut n'y figurent."""

    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.plan = Plan.objects.create(code="pro", nom="Pro", prix_mensuel=PRIX)
        self.abonnement = Abonnement.objects.create(organisation=self.agence, plan=self.plan, statut=Abonnement.ESSAI, debut=AUJOURDHUI)
        self.url = reverse("paiement_notification", args=["signe"])

    def poster(self, corps, entetes):
        return self.client.post(self.url, data=corps, content_type="application/json", headers=entetes)

    def traces(self):
        from abonnements.models import NotificationRefusee
        return list(NotificationRefusee.objects.all())

    def test_a_refused_amount_is_recorded_with_its_reason_and_the_refusal_stays_a_400(self):
        corps, entetes = notification_signee(self.abonnement.pk, reference="evt_trace", montant="12.34")
        self.assertEqual(self.poster(corps, entetes).status_code, 400)
        (trace,) = self.traces()
        self.assertEqual((trace.fournisseur, trace.reference, trace.abonnement_id, trace.montant, trace.devise, trace.motif),
                         ("signe", "evt_trace", self.abonnement.pk, Decimal("12.34"), "EUR", "montant_inattendu"))
        self.assertIsNotNone(trace.recu_le)
        self.assertEqual(PaiementRecu.objects.count(), 0)

    def test_a_refused_currency_and_a_conflicting_replay_are_recorded(self):
        corps, entetes = notification_signee(self.abonnement.pk, reference="evt_usd", devise="USD")
        self.poster(corps, entetes)
        corps, entetes = notification_signee(self.abonnement.pk, reference="evt_ok")
        self.poster(corps, entetes)
        corps, entetes = notification_signee(self.abonnement.pk, reference="evt_ok", montant="1.00")
        self.poster(corps, entetes)
        self.assertEqual(sorted(t.motif for t in self.traces()), ["devise_inattendue", "reference_rejouee_incoherente"])

    def test_an_unauthenticated_notification_leaves_no_trace(self):
        corps, _ = notification_signee(self.abonnement.pk, montant="12.34")
        self.poster(corps, {"X-Signature": "sha256=" + "0" * 64})
        self.assertEqual(self.traces(), [])

    def test_the_trace_stores_neither_signature_nor_raw_body(self):
        from abonnements.models import NotificationRefusee
        champs = {f.name for f in NotificationRefusee._meta.get_fields()}
        self.assertFalse(champs & {"signature", "corps", "body", "secret", "entetes"})

    def test_a_trace_cannot_be_modified(self):
        corps, entetes = notification_signee(self.abonnement.pk, montant="12.34")
        self.poster(corps, entetes)
        trace = self.traces()[0]
        trace.motif = "autre"
        with self.assertRaises(Exception):
            trace.save()
