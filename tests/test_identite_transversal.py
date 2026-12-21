"""Audit identité, tests transversaux : multi-agences, rôles par agence, changement de contexte, élévation de privilèges, isolation, révocation.

Complète (sans les répéter) test_agence_active, test_selection_agence, test_members, test_invitations et test_permissions_iam.
"""
import datetime
import secrets
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from abonnements.compteurs import enregistrer_compteurs_de_la_plateforme
from abonnements.models import Abonnement, Plan, QuotaPlan
from abonnements.services import (
    QuotaDepasseError,
    changer_statut,
    souscrire_essai,
    verifier_quota,
)
from core import invitations
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE, EQUIPE_GERER
from core.models import Invitation, Membre, Organisation, Role

User = get_user_model()
AUJOURDHUI = datetime.date(2026, 12, 21)


def _compte(nom):
    return User.objects.create_user(nom, f"{nom}@x.fr", secrets.token_urlsafe(16))


def _placer(user, organisation, role):
    Membre.objects.filter(user=user).delete()
    Membre.objects.create(user=user, organisation=organisation, role=role)


class Base(TestCase):
    def setUp(self):
        self.a = Organisation.objects.create(nom="Alpha")
        self.b = Organisation.objects.create(nom="Bravo")
        self.zoe = _compte("zoe")            # gérante chez Alpha, collaboratrice chez Bravo
        _placer(self.zoe, self.a, Role.GERANT)
        Membre.objects.create(user=self.zoe, organisation=self.b, role=Role.COLLABORATEUR)
        self.zoe = User.objects.get(pk=self.zoe.pk)
        alain, berta = _compte("alain"), _compte("berta")
        _placer(alain, self.a, Role.COLLABORATEUR)
        _placer(berta, self.b, Role.COLLABORATEUR)
        self.membre_a, self.membre_b = Membre.objects.get(user=alain), Membre.objects.get(user=berta)
        self.client.force_login(self.zoe)

    def choisir(self, agence):
        self.assertEqual(self.client.post(reverse("mes_agences_choisir", args=[agence.pk])).status_code, 302)


class ElevationDePrivilegesTests(Base):
    def test_being_manager_elsewhere_gives_no_team_right_in_the_active_agency(self):
        self.choisir(self.b)
        reponse = self.client.post(reverse("equipe_changer_role", args=[self.membre_b.pk]), {"role": Role.GERANT})
        self.assertEqual(reponse.status_code, 403)
        self.membre_b.refresh_from_db()
        self.assertEqual(self.membre_b.role, Role.COLLABORATEUR)

    def test_a_member_of_the_other_agency_stays_unreachable_through_the_active_context(self):
        self.choisir(self.a)
        reponse = self.client.post(reverse("equipe_changer_role", args=[self.membre_b.pk]), {"role": Role.GERANT})
        self.assertEqual(reponse.status_code, 404)
        self.membre_b.refresh_from_db()
        self.assertEqual(self.membre_b.role, Role.COLLABORATEUR)

    def test_the_session_cannot_activate_an_agency_the_account_does_not_belong_to(self):
        autre = Organisation.objects.create(nom="Secrète")
        session = self.client.session
        session["agence_active_id"] = autre.pk
        session.save()
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 200)        # retombe sur la plus ancienne (Alpha), pas sur Secrète
        self.assertNotContains(self.client.get(reverse("equipe_membres")), "Secrète")

    def test_rights_follow_the_active_agency(self):
        self.choisir(self.b)
        self.client.get(reverse("mes_agences"))
        zoe = User.objects.get(pk=self.zoe.pk)
        self.assertTrue(peut(zoe, EQUIPE_GERER, self.a))               # sans contexte actif : plus ancienne adhésion (Alpha)
        zoe.agence_active_id = self.b.pk
        self.assertFalse(peut(zoe, EQUIPE_GERER))
        self.assertTrue(peut(zoe, DONNEES_ECRIRE, self.b))
        self.assertFalse(peut(zoe, DONNEES_ECRIRE, self.a))            # une autre agence que l'active : refusé

    def test_leaving_an_agency_ends_its_access_at_once_even_with_the_session_choice(self):
        self.choisir(self.b)
        Membre.objects.filter(user=self.zoe, organisation=self.b).delete()           # quitté ou retiré
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 200)    # retombe sur Alpha (gérante), jamais sur Bravo
        zoe = User.objects.get(pk=self.zoe.pk)
        zoe.agence_active_id = self.b.pk
        self.assertFalse(peut(zoe, DONNEES_ECRIRE))


class InvitationRevocationTests(Base):
    def test_a_revoked_invitation_cannot_be_accepted_by_an_existing_account(self):
        invitation, jeton = invitations.inviter(organisation=self.a, email="berta@x.fr", role=Role.LECTURE_SEULE, invite_par=self.zoe)
        Invitation.objects.filter(pk=invitation.pk).update(revoquee_le=datetime.datetime.now(datetime.UTC))
        with self.assertRaises(invitations.InvitationInvalideError):
            invitations.accepter_pour_compte_existant(jeton, self.membre_b.user)
        self.assertFalse(Membre.objects.filter(user=self.membre_b.user, organisation=self.a).exists())

    def test_the_invited_role_is_the_one_granted_and_never_manager(self):
        _, jeton = invitations.inviter(organisation=self.a, email="berta@x.fr", role=Role.LECTURE_SEULE, invite_par=self.zoe)
        adhesion, _ = invitations.accepter_pour_compte_existant(jeton, self.membre_b.user)
        self.assertEqual(adhesion.role, Role.LECTURE_SEULE)
        self.assertEqual(Membre.objects.get(pk=self.membre_b.pk).role, Role.COLLABORATEUR)       # son rôle chez Bravo ne bouge pas
        with self.assertRaises(ValueError):
            invitations.inviter(organisation=self.a, email="x@x.fr", role=Role.GERANT, invite_par=self.zoe)


class AbonnementEtIdentiteTests(Base):
    def setUp(self):
        super().setUp()
        enregistrer_compteurs_de_la_plateforme()
        self.plan = Plan.objects.create(code="pro", nom="Pro", prix_mensuel=Decimal(10))
        QuotaPlan.objects.create(plan=self.plan, ressource="utilisateurs", limite=2)
        self.superuser = User.objects.create_superuser("root", "root@x.fr", secrets.token_urlsafe(16))

    def test_a_plan_never_grants_permissions(self):
        souscrire_essai(self.b, self.plan, AUJOURDHUI)
        self.assertFalse(peut(User.objects.get(pk=self.membre_b.user_id), EQUIPE_GERER))      # collaborateur reste collaborateur sous n'importe quelle offre

    def test_a_quota_of_one_agency_does_not_limit_another(self):
        souscrire_essai(self.a, self.plan, AUJOURDHUI)         # Alpha a 2 membres : plein
        with self.assertRaises(QuotaDepasseError):
            verifier_quota(self.a, "utilisateurs")
        verifier_quota(self.b, "utilisateurs")                 # Bravo n'a pas d'abonnement : aucune limite héritée d'Alpha

    def test_suspension_and_termination_never_touch_identities_or_memberships(self):
        abonnement = souscrire_essai(self.a, self.plan, AUJOURDHUI)
        avant = (User.objects.count(), set(Membre.objects.values_list("pk", "user_id", "organisation_id", "role")))
        changer_statut(abonnement.pk, Abonnement.SUSPENDU, self.superuser, "test")
        changer_statut(abonnement.pk, Abonnement.RESILIE, self.superuser, "test")
        self.assertEqual((User.objects.count(), set(Membre.objects.values_list("pk", "user_id", "organisation_id", "role"))), avant)

    def test_an_account_subscription_state_is_per_agency_not_per_user(self):
        souscrire_essai(self.a, self.plan, AUJOURDHUI)
        self.assertEqual(Abonnement.objects.filter(organisation=self.b).count(), 0)
        self.assertFalse(hasattr(User, "abonnement"))
