"""SEC-19 : journal de sécurité centralisé dans la piste d'audit existante (ajout seul), structuré, corrélé, sans secret."""
import secrets
import time

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from audit.models import Action, AuditEvent, Resultat
from audit.services import record
from core import sessions
from core.models import SessionUtilisateur
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from tests.factories import make


class EvenementStructureTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("agent", "agent@agence.fr", secrets.token_urlsafe(16))

    def test_an_event_carries_id_utc_date_actor_organisation_action_resource_result_and_correlation(self):
        identifiant = "req-" + secrets.token_hex(6)
        self.client.force_login(self.user)
        self.client.get(reverse("admin:index"), HTTP_X_REQUEST_ID=identifiant)      # accès refusé : événement journalisé pendant la requête
        evenement = record(Action.REFUS_ACCES, user=self.user, objet_type="route", objet_id="x", resultat=Resultat.REFUS)
        self.assertIsNotNone(evenement.pk)
        self.assertIsNotNone(evenement.horodatage.utcoffset())
        self.assertEqual(evenement.horodatage.utcoffset().total_seconds(), 0)
        self.assertEqual((evenement.acteur_id, evenement.action, evenement.resultat), (self.user.pk, Action.REFUS_ACCES, Resultat.REFUS))
        self.assertIsNotNone(evenement.organisation_id)

    def test_events_written_during_a_request_share_its_correlation_id(self):
        staff = User.objects.create_user("staff", "staff@agence.fr", secrets.token_urlsafe(16), is_staff=True, is_superuser=True)
        cible = User.objects.create_user("cible", "cible@agence.fr", secrets.token_urlsafe(16))
        self.client.force_login(staff)
        identifiant = "corr-" + secrets.token_hex(6)
        self.client.post(reverse("admin:auth_user_delete", args=[cible.pk]), {"post": "yes"}, headers={"X-Request-ID": identifiant})
        evenements = AuditEvent.objects.filter(correlation_id=identifiant)
        self.assertTrue(evenements.filter(action=Action.ACTION_ADMINISTRATION).exists(), "l'action d'administration n'est pas corrélée à sa requête")

    def test_secrets_cannot_enter_the_details(self):
        for cle in ("password", "totp_secret", "token", "cookie_key", "mot_de_passe"):
            with self.subTest(cle=cle), self.assertRaises(ValueError):
                record(Action.MFA_ECHEC, user=self.user, details={cle: "x"})


class ReleveDesEvenementsTests(TestCase):
    def setUp(self):
        self.mot_de_passe = secrets.token_urlsafe(16)

    def test_a_revoked_session_is_recorded_without_its_key(self):
        user = User.objects.create_user("agent", "agent@agence.fr", self.mot_de_passe)
        cle = secrets.token_urlsafe(24)
        SessionUtilisateur.objects.create(user=user, session_key=cle)
        sessions.fermer_toutes(user)
        evenement = AuditEvent.objects.get(action=Action.SESSIONS_REVOQUEES)
        self.assertEqual(evenement.objet_id, str(user.pk))
        self.assertEqual(evenement.details["nombre"], 1)
        self.assertNotIn(cle, str(evenement.details))

    def test_a_failed_admin_login_is_recorded_without_identifier_or_password(self):
        pseudo, faux = "cible@agence.fr", secrets.token_urlsafe(12)
        self.client.post(reverse("admin:login"), {"username": pseudo, "password": faux, "next": "/admin/"})
        evenement = AuditEvent.objects.get(action=Action.CONNEXION, resultat=Resultat.ECHEC)
        self.assertEqual(evenement.details, {"canal": "administration"})
        self.assertNotIn(faux, str(evenement.__dict__))

    def test_a_financial_record_change_is_recorded_without_values(self):
        user = User.objects.create_user("compta", "compta@agence.fr", self.mot_de_passe)
        self.client.force_login(user)
        from audit import context
        from django.test import RequestFactory
        requete = RequestFactory().post("/x/")
        requete.user = user
        jeton = context.set_request(requete)
        try:
            fiche = make(FICHE_CLASSE_COMPTABLE, user)
        finally:
            context.reset_request(jeton)
        evenement = AuditEvent.objects.get(action=Action.MODIFICATION_FINANCIERE, objet_id=str(fiche.pk))
        self.assertEqual(evenement.details, {"creation": True})
        self.assertEqual(evenement.acteur_id, user.pk)

    def test_the_trail_stays_append_only_after_the_new_columns(self):
        evenement = record(Action.MFA_ACTIVE, user=User.objects.create_user("a", "a@a.fr", self.mot_de_passe))
        evenement.correlation_id = "autre"
        with self.assertRaises(PermissionError):
            evenement.save()
        with self.assertRaises(PermissionError):
            AuditEvent.objects.filter(pk=evenement.pk).update(correlation_id="autre")
