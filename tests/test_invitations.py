"""D10 : invitation par e-mail avec jeton à usage unique ; le membre choisit son propre mot de passe.

Jamais de mot de passe par e-mail (cohérent avec D5). Le jeton n'est stocké que haché.
"""
import datetime
import re
import secrets
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from audit.models import Action, AuditEvent
from core.models import Invitation, Membre, Organisation, Role
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from tests.factories import make, objects_in

INVITED = "nouvelle.recrue@agence-a.fr"


def user_with_role(name, role=Role.GERANT):
    user = User.objects.create_user(name, f"{name}@agence.fr")
    Membre.objects.filter(user=user).update(role=role)
    return user


def new_password():
    return secrets.token_urlsafe(16)


def sent_token():
    """Le jeton tel que le destinataire le reçoit : dans le lien du dernier e-mail."""
    match = re.search(r"/invitation/([A-Za-z0-9_-]+)/", mail.outbox[-1].body)
    assert match, "aucun lien d'invitation dans l'e-mail"
    return match.group(1)


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.gerant = user_with_role("gerant")
        self.org = self.gerant.membre.organisation

    def invite(self, email=INVITED, role=Role.COLLABORATEUR, user=None):
        self.client.force_login(user or self.gerant)
        return self.client.post(reverse("equipe_inviter"), {"email": email, "role": role})

    def accept_url(self, token):
        return reverse("equipe_accepter_invitation", args=[token])

    def accept(self, token, password=None, confirm=None, prenom="Nora"):
        password = password or new_password()
        self.client.logout()
        return self.client.post(self.accept_url(token), {
            "prenom": prenom, "mot_de_passe": password, "confirmation": confirm or password}), password


class SendingTests(Base):
    def test_the_manager_invites_and_the_recipient_gets_a_link_without_any_password(self):
        response = self.invite()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [INVITED])
        token = sent_token()
        self.assertGreaterEqual(len(token), 40)
        self.assertNotRegex(message.body.lower(), r"mot de passe\s*:")
        invitation = Invitation.objects.get()
        self.assertEqual((invitation.organisation, invitation.role, invitation.email), (self.org, Role.COLLABORATEUR, INVITED))

    def test_the_token_is_never_stored_in_clear(self):
        self.invite()
        token = sent_token()
        invitation = Invitation.objects.get()
        stored = " ".join(str(getattr(invitation, f.name)) for f in Invitation._meta.fields)
        self.assertNotIn(token, stored)
        self.assertNotEqual(invitation.jeton_hash, token)

    def test_the_audit_trail_records_the_invitation_without_the_address(self):
        self.invite()
        event = AuditEvent.objects.get(action=Action.INVITATION_ENVOYEE)
        self.assertEqual((event.acteur_id, event.organisation_id), (self.gerant.pk, self.org.pk))
        self.assertEqual(event.details, {"role": Role.COLLABORATEUR})
        self.assertNotIn(INVITED, str(AuditEvent.objects.values_list("details", "objet_id", "objet_type")))

    def test_only_the_manager_can_invite(self):
        for role in (Role.COLLABORATEUR, Role.LECTURE_SEULE):
            with self.subTest(role=role):
                other = user_with_role(f"membre-{role}", role)
                other_membre = Membre.objects.get(user=other)
                other_membre.organisation = self.org
                other_membre.save()
                self.assertEqual(self.invite(user=other).status_code, 403)
        self.assertEqual((Invitation.objects.count(), len(mail.outbox)), (0, 0))

    def test_an_anonymous_user_is_sent_to_the_login(self):
        self.assertEqual(self.client.post(reverse("equipe_inviter"), {"email": INVITED, "role": Role.COLLABORATEUR}).status_code, 302)
        self.assertEqual(Invitation.objects.count(), 0)

    def test_the_manager_role_cannot_be_granted_by_invitation(self):
        self.assertEqual(self.invite(role=Role.GERANT).status_code, 200)
        self.assertEqual((Invitation.objects.count(), len(mail.outbox)), (0, 0))

    def test_invalid_addresses_and_unknown_roles_are_refused(self):
        for email, role in (("pas-une-adresse", Role.COLLABORATEUR), ("", Role.COLLABORATEUR), (INVITED, "super-admin")):
            with self.subTest(email=email, role=role):
                self.assertEqual(self.invite(email=email, role=role).status_code, 200)
        self.assertEqual((Invitation.objects.count(), len(mail.outbox)), (0, 0))

    def test_an_address_that_already_has_an_account_can_be_invited_to_another_agency(self):
        """IAM-3 : l'ancienne règle « une adresse qui a déjà un compte est refusée » est levée (voir tests/test_invitation_compte_existant.py)."""
        User.objects.create_user("deja", INVITED)
        self.assertEqual(self.invite().status_code, 302)
        self.assertEqual((Invitation.objects.count(), len(mail.outbox)), (1, 1))

    def test_inviting_again_invalidates_the_previous_link(self):
        self.invite()
        first = sent_token()
        self.invite()
        second = sent_token()
        self.assertNotEqual(first, second)
        self.client.logout()
        self.assertEqual(self.client.get(self.accept_url(first)).status_code, 404)
        self.assertEqual(self.client.get(self.accept_url(second)).status_code, 200)

    def test_the_address_is_normalised(self):
        self.invite(email="  Nouvelle.Recrue@Agence-A.fr ")
        self.assertEqual(mail.outbox[0].to, [INVITED])


class AcceptanceTests(Base):
    def test_accepting_creates_the_account_in_the_inviting_agency_with_the_invited_role(self):
        self.invite(role=Role.LECTURE_SEULE)
        response, password = self.accept(sent_token())
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(email=INVITED)
        self.assertEqual(user.first_name, "Nora")
        membre = Membre.objects.get(user=user)
        self.assertEqual((membre.organisation, membre.role), (self.org, Role.LECTURE_SEULE))
        self.assertTrue(user.check_password(password))
        self.assertTrue(user.has_usable_password())

    def test_the_empty_agency_created_for_every_new_account_is_removed(self):
        before = Organisation.objects.count()
        self.invite()
        self.accept(sent_token())
        self.assertEqual(Organisation.objects.count(), before)
        self.assertEqual(Membre.objects.filter(organisation=self.org).count(), 2)

    def test_the_invitation_is_single_use(self):
        self.invite()
        token = sent_token()
        self.assertEqual(self.accept(token)[0].status_code, 302)
        self.assertEqual(self.client.get(self.accept_url(token)).status_code, 404)
        self.assertEqual(self.accept(token)[0].status_code, 404)
        self.assertEqual(User.objects.filter(email=INVITED).count(), 1)

    def test_an_expired_invitation_is_refused(self):
        self.invite()
        token = sent_token()
        Invitation.objects.update(expire_le=timezone.now() - datetime.timedelta(seconds=1))
        self.client.logout()  # `invite()` laisse le gérant connecté ; l'invité arrive sans session
        self.assertEqual(self.client.get(self.accept_url(token)).status_code, 404)
        self.assertEqual(self.accept(token)[0].status_code, 404)
        self.assertFalse(User.objects.filter(email=INVITED).exists())

    def test_an_invitation_is_valid_for_seven_days(self):
        self.invite()
        invitation = Invitation.objects.get()
        delta = invitation.expire_le - invitation.cree_le
        self.assertAlmostEqual(delta.total_seconds(), 7 * 24 * 3600, delta=60)

    def test_unknown_malformed_and_empty_tokens_are_a_uniform_404(self):
        self.client.logout()
        for token in ("x" * 43, "court", "../../etc/passwd", "a" * 500, "%00", "a b"):
            with self.subTest(token=token[:20]):
                # Chemin brut : reverse() refuserait déjà certains de ces jetons.
                self.assertEqual(self.client.get(f"/invitation/{token}/").status_code, 404)

    def test_weak_or_mismatched_passwords_are_refused_and_the_link_stays_usable(self):
        self.invite()
        token = sent_token()
        for password, confirm in (("12345678", None), ("court", None), (new_password(), "autre-chose-" + secrets.token_hex(4))):
            with self.subTest(password=password[:3]):
                response, _ = self.accept(token, password=password, confirm=confirm)
                self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email=INVITED).exists())
        self.assertEqual(self.accept(token)[0].status_code, 302)

    def test_an_account_created_meanwhile_blocks_the_acceptance(self):
        self.invite()
        token = sent_token()
        User.objects.create_user("entre-temps", INVITED)
        self.assertEqual(self.accept(token)[0].status_code, 200)
        self.assertEqual(User.objects.filter(email__iexact=INVITED).count(), 1)

    def test_a_logged_in_user_cannot_accept(self):
        self.invite()
        token = sent_token()
        other = user_with_role("autre")
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.accept_url(token), {"prenom": "X", "mot_de_passe": new_password(), "confirmation": "x"}).status_code, 403)
        self.assertEqual(Invitation.objects.get().utilisee_le, None)

    def test_the_new_member_logs_in_and_sees_the_agencys_data(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.gerant)
        self.invite()
        response, password = self.accept(sent_token())
        self.assertRedirects(response, reverse("accounts_login"), fetch_redirect_response=False)
        login = self.client.post(reverse("accounts_login"), {"email": INVITED, "password": password})
        self.assertEqual(login.status_code, 302)
        page = self.client.get(reverse("list_classe_comptable"))
        self.assertTrue(any(type(o) is FICHE_CLASSE_COMPTABLE and o.pk == classe.pk for o in objects_in(page.context)))

    def test_the_acceptance_is_audited_without_the_address_or_the_token(self):
        self.invite()
        token = sent_token()
        self.accept(token)
        event = AuditEvent.objects.get(action=Action.INVITATION_ACCEPTEE)
        user = User.objects.get(email=INVITED)
        self.assertEqual((event.acteur_id, event.organisation_id), (user.pk, self.org.pk))
        stored = str(list(AuditEvent.objects.values_list("details", "objet_id", "objet_type")))
        self.assertNotIn(INVITED, stored)
        self.assertNotIn(token, stored)


class ManagementTests(Base):
    def test_the_manager_sees_members_and_pending_invitations_of_the_own_agency_only(self):
        self.invite()
        other_org_manager = user_with_role("autre-gerant")
        self.client.force_login(other_org_manager)
        self.invite(email="autre@autre-agence.fr", user=other_org_manager)
        self.client.force_login(self.gerant)
        page = self.client.get(reverse("equipe_membres"))
        self.assertContains(page, INVITED)
        self.assertNotContains(page, "autre@autre-agence.fr")
        self.assertNotContains(page, "autre-gerant@agence.fr")
        self.assertContains(page, "gerant@agence.fr")

    def test_only_the_manager_opens_the_team_page(self):
        other = user_with_role("collab", Role.COLLABORATEUR)
        membre = Membre.objects.get(user=other)
        membre.organisation = self.org
        membre.save()
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 403)

    def test_the_manager_revokes_an_invitation_and_the_link_dies(self):
        self.invite()
        token = sent_token()
        invitation = Invitation.objects.get()
        self.client.force_login(self.gerant)
        self.assertEqual(self.client.post(reverse("equipe_revoquer_invitation", args=[invitation.pk])).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.get(self.accept_url(token)).status_code, 404)
        self.assertTrue(AuditEvent.objects.filter(action=Action.INVITATION_REVOQUEE, acteur_id=self.gerant.pk).exists())

    def test_another_agency_cannot_revoke_it(self):
        self.invite()
        invitation = Invitation.objects.get()
        outsider = user_with_role("autre-gerant")
        self.client.force_login(outsider)
        self.assertEqual(self.client.post(reverse("equipe_revoquer_invitation", args=[invitation.pk])).status_code, 404)
        self.assertIsNone(Invitation.objects.get().revoquee_le)

    def test_revocation_is_not_available_by_get(self):
        self.invite()
        invitation = Invitation.objects.get()
        self.client.force_login(self.gerant)
        self.assertIn(self.client.get(reverse("equipe_revoquer_invitation", args=[invitation.pk])).status_code, (405,))
        self.assertIsNone(Invitation.objects.get().revoquee_le)


class FailureAndNavigationTests(Base):
    def test_a_mail_failure_cancels_the_invitation_and_is_reported(self):
        from smtplib import SMTPException
        from unittest import mock
        with mock.patch("core.views.send_mail", side_effect=SMTPException("serveur hors service")), \
                self.assertLogs("core.views", level="ERROR"):
            response = self.invite()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pas pu être envoyé")
        self.assertEqual(Invitation.objects.en_attente().count(), 0)
        self.assertFalse(AuditEvent.objects.filter(action=Action.INVITATION_ENVOYEE).exists())

    def test_the_team_link_is_shown_to_the_manager_only(self):
        self.client.force_login(self.gerant)
        self.assertContains(self.client.get(reverse("index_annones")), reverse("equipe_membres"))
        collab = user_with_role("collab", Role.COLLABORATEUR)
        self.client.force_login(collab)
        self.assertNotContains(self.client.get(reverse("index_annones")), reverse("equipe_membres"))


class NamingConventionTests(TestCase):
    def test_exceptions_of_the_invitation_module_are_named_with_an_error_suffix(self):
        import inspect
        from core import invitations
        names = [n for n, c in inspect.getmembers(invitations, inspect.isclass)
                 if issubclass(c, Exception) and c.__module__ == invitations.__name__]
        self.assertTrue(names, "le module doit définir ses exceptions")
        self.assertEqual([n for n in names if not n.endswith("Error")], [])



class RefusEtPanneTests(Base):
    """Un quota dépassé ou une panne de base pendant l'invitation donnent un message lisible sur la page, jamais une page 500."""

    def test_a_quota_refusal_is_a_readable_message_and_creates_nothing(self):
        from core.politiques import InvitationRefuseeError
        with mock.patch("core.views.invitations.inviter", side_effect=InvitationRefuseeError("Le quota de utilisateurs de votre plan (2) serait dépassé.")):
            reponse = self.invite()
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "quota")
        self.assertEqual(len(mail.outbox), 0)

    def test_a_real_database_error_is_a_readable_message_without_technical_detail(self):
        from django.db import OperationalError
        with mock.patch("core.invitations.verrouiller_agence", side_effect=OperationalError("detail-secret-de-base")), \
                self.assertLogs("core.views", level="ERROR"):
            reponse = self.invite()
        self.assertContains(reponse, "momentanément indisponible", status_code=503)
        self.assertNotContains(reponse, "detail-secret-de-base", status_code=503)
        self.assertEqual(len(mail.outbox), 0)
