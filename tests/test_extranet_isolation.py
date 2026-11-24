"""L'inscription et la désinscription à l'extranet ne concernent que les propriétaires du compte connecté.

Régression de SEC-01 (docs/audit/03_SECURITY_AUDIT.md) : les vues retrouvaient le propriétaire par son
seul identifiant, sans filtre de compte : n'importe quel compte connecté pouvait inscrire ou désinscrire
le propriétaire d'un autre compte et lui faire envoyer des e-mails.
"""
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from md_extranet.models import FICHE_EXTRANET
from md_locative.models import FICHE_INFOS_PROPRIETAIRE_EXTRANET, FICHE_PROPRIETAIRE_locat
from tests.factories import make


class ExtranetCrossAccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr", "Alice-2026-pass!")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr", "Bob-2026-pass!")
        cls.owner = make(FICHE_PROPRIETAIRE_locat, cls.alice)  # un propriétaire du compte d'Alice
        portal = User.objects.create_user("portail-a", "portail@agence-a.fr", "Portail-2026-pass!")
        cls.infos = FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.create(
            proprietaire=cls.owner, extranet=make(FICHE_EXTRANET, cls.alice), user=portal, iscription=True,
        )

    def setUp(self):
        # Une exception côté serveur devient une réponse 500 : le test échoue sur le statut, pas sur une trace.
        self.client.raise_request_exception = False

    def _subscribed(self):
        return FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.get(pk=self.infos.pk).iscription

    def test_another_account_cannot_unsubscribe_an_owner(self):
        self.client.force_login(self.bob)
        response = self.client.post(reverse("desinscrireExtranet", args=[self.owner.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(self._subscribed(), "l'inscription du propriétaire d'Alice a été modifiée par Bob")
        self.assertEqual(mail.outbox, [], "un e-mail a été envoyé au propriétaire d'Alice à la demande de Bob")

    def test_another_account_cannot_subscribe_an_owner(self):
        FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.filter(pk=self.infos.pk).update(iscription=False)
        self.client.force_login(self.bob)
        response = self.client.post(reverse("inscription_extranet", args=[self.owner.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self._subscribed(), "le propriétaire d'Alice a été inscrit par Bob")
        self.assertEqual(mail.outbox, [], "un e-mail a été envoyé au propriétaire d'Alice à la demande de Bob")

    def test_an_unknown_owner_is_a_404(self):
        self.client.force_login(self.bob)
        for name in ("inscription_extranet", "desinscrireExtranet"):
            with self.subTest(vue=name):
                self.assertEqual(self.client.post(reverse(name, args=[999999])).status_code, 404)

    def test_the_account_still_manages_its_own_owner(self):
        """Témoin : la correction ne doit pas empêcher le compte propriétaire de désinscrire son propre propriétaire."""
        self.client.force_login(self.alice)
        response = self.client.post(reverse("desinscrireExtranet", args=[self.owner.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self._subscribed())
        self.assertEqual(len(mail.outbox), 1)
