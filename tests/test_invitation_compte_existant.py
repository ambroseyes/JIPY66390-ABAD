"""IAM-3, C3b-3 : un compte qui existe déjà peut être invité dans une AUTRE agence. Lui seul accepte, connecté avec la même adresse : aucune adhésion n'est créée
sans son geste. Le jeton reste à usage unique ; un compte déjà membre n'est pas ré-invité ; une autre adresse connectée n'obtient rien.
"""
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from core import invitations
from core.models import Invitation, Membre, Organisation, Role

MOT_DE_PASSE = "Mot-de-passe-solide-42"


class Base(TestCase):
    def setUp(self):
        User = get_user_model()
        self.agence = Organisation.objects.create(nom="Agence Alpha")
        self.gerant = User.objects.create_user("gerant", "gerant@x.fr", MOT_DE_PASSE)
        Membre.objects.filter(user=self.gerant).update(organisation=self.agence, role=Role.GERANT)
        self.zoe = User.objects.create_user("zoe@x.fr", "zoe@x.fr", MOT_DE_PASSE)        # a déjà son agence personnelle
        self.gerant = User.objects.get(pk=self.gerant.pk)

    def inviter(self, email="zoe@x.fr", role=Role.COLLABORATEUR):
        return invitations.inviter(organisation=self.agence, email=email, role=role, invite_par=self.gerant)


class InvitationTests(Base):
    def test_an_existing_account_can_be_invited_to_another_agency(self):
        invitation, jeton = self.inviter()
        self.assertEqual(invitation.email, "zoe@x.fr")
        self.assertTrue(jeton)

    def test_an_account_already_member_of_the_agency_is_not_invited_again(self):
        Membre.objects.create(user=self.zoe, organisation=self.agence, role=Role.LECTURE_SEULE)
        with self.assertRaises(invitations.DejaMembreError):
            self.inviter()
        self.assertEqual(Invitation.objects.count(), 0)

    def test_the_manager_page_invites_an_existing_account_and_sends_the_mail(self):
        self.client.force_login(self.gerant)
        reponse = self.client.post(reverse("equipe_inviter"), {"email": "zoe@x.fr", "role": Role.COLLABORATEUR})
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual((Invitation.objects.count(), len(mail.outbox)), (1, 1))

    def test_the_manager_page_says_when_the_person_is_already_a_member(self):
        Membre.objects.create(user=self.zoe, organisation=self.agence, role=Role.LECTURE_SEULE)
        self.client.force_login(self.gerant)
        reponse = self.client.post(reverse("equipe_inviter"), {"email": "zoe@x.fr", "role": Role.COLLABORATEUR})
        self.assertContains(reponse, "déjà membre")
        self.assertEqual(Invitation.objects.count(), 0)


class AcceptationTests(Base):
    def url(self, jeton):
        return reverse("equipe_accepter_invitation", args=[jeton])

    def test_the_invited_account_joins_when_it_confirms_signed_in_with_the_same_address(self):
        _, jeton = self.inviter(role=Role.LECTURE_SEULE)
        self.client.force_login(self.zoe)
        page = self.client.get(self.url(jeton))
        self.assertContains(page, "Agence Alpha")
        self.assertEqual(Membre.objects.filter(user=self.zoe, organisation=self.agence).count(), 0)      # voir ne suffit pas : il faut confirmer
        reponse = self.client.post(self.url(jeton))
        self.assertEqual(reponse.status_code, 302)
        adhesion = Membre.objects.get(user=self.zoe, organisation=self.agence)
        self.assertEqual(adhesion.role, Role.LECTURE_SEULE)
        self.assertEqual(self.client.session["agence_active_id"], self.agence.pk)
        self.assertEqual(Membre.objects.filter(user=self.zoe).count(), 2)       # son agence d'origine est conservée

    def test_the_link_is_single_use(self):
        _, jeton = self.inviter()
        self.client.force_login(self.zoe)
        self.client.post(self.url(jeton))
        self.assertEqual(self.client.post(self.url(jeton)).status_code, 404)
        self.assertEqual(Membre.objects.filter(user=self.zoe, organisation=self.agence).count(), 1)

    def test_another_signed_in_address_gets_nothing_and_does_not_consume_the_link(self):
        _, jeton = self.inviter()
        intrus = get_user_model().objects.create_user("intrus@x.fr", "intrus@x.fr", MOT_DE_PASSE)
        self.client.force_login(intrus)
        self.assertEqual(self.client.post(self.url(jeton)).status_code, 403)
        self.assertFalse(Membre.objects.filter(user=intrus, organisation=self.agence).exists())
        self.client.force_login(self.zoe)
        self.assertEqual(self.client.post(self.url(jeton)).status_code, 302)       # le vrai destinataire peut encore accepter

    def test_a_signed_out_visitor_whose_address_has_an_account_is_asked_to_sign_in(self):
        _, jeton = self.inviter()
        page = self.client.get(self.url(jeton))
        self.assertContains(page, "Connectez-vous")
        self.assertNotContains(page, "mot de passe")        # aucun formulaire de création de compte


class PanneDeBaseTests(Base):
    def test_a_database_outage_on_the_invitation_page_and_on_the_confirmation_is_a_readable_503(self):
        from unittest import mock

        from django.db import DatabaseError

        _, jeton = self.inviter()
        self.client.force_login(self.zoe)
        url = reverse("equipe_accepter_invitation", args=[jeton])
        with mock.patch("core.invitations.trouver_valide", side_effect=DatabaseError("detail-de-base")):
            reponse = self.client.get(url)
        self.assertEqual((reponse.status_code, reponse["Retry-After"]), (503, "30"))
        self.assertNotIn("detail-de-base", reponse.content.decode())
        with mock.patch("core.invitations.accepter_pour_compte_existant", side_effect=DatabaseError("detail-de-base")):
            reponse = self.client.post(url)
        self.assertEqual(reponse.status_code, 503)
        self.assertEqual(Membre.objects.filter(user=self.zoe, organisation=self.agence).count(), 0)
