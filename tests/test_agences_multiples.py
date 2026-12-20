"""IAM-3, C3b-1 : un compte à PLUSIEURS agences ne se désactive pas globalement (un gérant couperait l'accès à des agences qui ne sont pas les siennes) ;
il se RETIRE de l'agence. Même garde-fous qu'une désactivation : jamais soi-même, jamais le dernier gérant.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core import members
from core.models import Membre, Organisation, Role


class Base(TestCase):
    def setUp(self):
        User = get_user_model()
        self.agence = Organisation.objects.create(nom="A")
        self.autre = Organisation.objects.create(nom="B")
        self.gerant = User.objects.create_user("gerant", "g@x.fr")
        Membre.objects.filter(user=self.gerant).update(organisation=self.agence, role=Role.GERANT)
        self.zoe = User.objects.create_user("zoe", "z@x.fr")
        Membre.objects.filter(user=self.zoe).update(organisation=self.agence, role=Role.COLLABORATEUR)
        self.zoe_chez_b = Membre.objects.create(user=self.zoe, organisation=self.autre, role=Role.GERANT)
        self.zoe_chez_a = Membre.objects.get(user=self.zoe, organisation=self.agence)
        self.gerant = User.objects.get(pk=self.gerant.pk)


class DesactivationTests(Base):
    def test_a_multi_agency_account_is_never_deactivated_globally(self):
        with self.assertRaises(members.CompteMultiAgenceError):
            members.desactiver(self.zoe_chez_a.pk, self.gerant)
        self.zoe.refresh_from_db()
        self.assertTrue(self.zoe.is_active)

    def test_a_single_agency_account_is_still_deactivated_as_before(self):
        seul = get_user_model().objects.create_user("seul", "s@x.fr")
        Membre.objects.filter(user=seul).update(organisation=self.agence, role=Role.COLLABORATEUR)
        self.assertTrue(members.desactiver(Membre.objects.get(user=seul).pk, self.gerant))
        seul.refresh_from_db()
        self.assertFalse(seul.is_active)


class RetraitTests(Base):
    def test_removing_ends_the_membership_of_this_agency_only(self):
        members.retirer(self.zoe_chez_a.pk, self.gerant)
        self.assertFalse(Membre.objects.filter(pk=self.zoe_chez_a.pk).exists())
        self.assertTrue(Membre.objects.filter(pk=self.zoe_chez_b.pk).exists())
        self.zoe.refresh_from_db()
        self.assertTrue(self.zoe.is_active)

    def test_one_cannot_remove_oneself(self):
        with self.assertRaises(members.AutoDesactivationError):
            members.retirer(Membre.objects.get(user=self.gerant).pk, self.gerant)

    def test_the_last_active_manager_cannot_be_removed(self):
        Membre.objects.filter(pk=self.zoe_chez_a.pk).update(role=Role.GERANT)
        Membre.objects.filter(user=self.gerant).update(role=Role.COLLABORATEUR)
        with self.assertRaises(members.DernierGerantError):
            members.retirer(self.zoe_chez_a.pk, self.gerant)

    def test_a_manager_can_be_removed_when_another_one_remains(self):
        Membre.objects.filter(pk=self.zoe_chez_a.pk).update(role=Role.GERANT)
        members.retirer(self.zoe_chez_a.pk, self.gerant)
        self.assertFalse(Membre.objects.filter(pk=self.zoe_chez_a.pk).exists())


class VuesTests(Base):
    def test_the_page_offers_removal_only_for_multi_agency_accounts_and_refuses_global_deactivation(self):
        self.client.force_login(self.gerant)
        page = self.client.get(reverse("equipe_membres"))
        self.assertContains(page, reverse("equipe_retirer_membre", args=[self.zoe_chez_a.pk]))
        self.assertNotContains(page, reverse("equipe_desactiver_membre", args=[self.zoe_chez_a.pk]))

    def test_removal_through_the_page_and_a_foreign_membership_is_a_404(self):
        self.client.force_login(self.gerant)
        self.assertEqual(self.client.post(reverse("equipe_retirer_membre", args=[self.zoe_chez_b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("equipe_retirer_membre", args=[self.zoe_chez_a.pk])).status_code, 302)
        self.assertFalse(Membre.objects.filter(pk=self.zoe_chez_a.pk).exists())

    def test_the_deactivation_route_refuses_a_multi_agency_account_with_a_message(self):
        self.client.force_login(self.gerant)
        reponse = self.client.post(reverse("equipe_desactiver_membre", args=[self.zoe_chez_a.pk]), follow=True)
        self.assertContains(reponse, "plusieurs agences")
        self.zoe.refresh_from_db()
        self.assertTrue(self.zoe.is_active)
