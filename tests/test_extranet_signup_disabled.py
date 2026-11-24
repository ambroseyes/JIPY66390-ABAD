"""L'inscription à l'extranet est désactivée tant que MOD-08 n'est pas engagé (décision D5).

Elle plantait (champs inexistants) et prévoyait d'envoyer un mot de passe par e-mail. La désinscription
et la liste restent disponibles.
"""
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from md_extranet.models import FICHE_EXTRANET
from md_locative.models import FICHE_INFOS_PROPRIETAIRE_EXTRANET, FICHE_PROPRIETAIRE_locat
from tests.factories import make


class ExtranetSignupDisabledTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.owner = make(FICHE_PROPRIETAIRE_locat, self.alice)
        portal = User.objects.create_user("portail-a", "portail@agence-a.fr")
        self.infos = FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.create(
            proprietaire=self.owner, extranet=make(FICHE_EXTRANET, self.alice), user=portal, iscription=False)
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False

    def test_signup_post_is_refused_and_changes_nothing(self):
        response = self.client.post(reverse("inscription_extranet", args=[self.owner.pk]))
        self.assertEqual(response.status_code, 410)
        self.infos.refresh_from_db()
        self.assertFalse(self.infos.iscription)
        self.assertEqual(mail.outbox, [])

    def test_the_page_still_lists_owners_without_offering_signup(self):
        response = self.client.get(reverse("inscription_extranet"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.owner.name)
        self.assertNotContains(response, reverse("inscription_extranet", args=[self.owner.pk]))
        self.assertContains(response, "indisponible")
