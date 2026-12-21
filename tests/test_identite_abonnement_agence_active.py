"""Audit identité : l'abonnement qui s'applique est celui de l'agence ACTIVE, jamais celui d'une autre agence du même compte."""
import datetime
import secrets
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from abonnements.models import Abonnement, Plan
from core.models import Membre, Organisation, Role


class AbonnementDeLAgenceActiveTests(TestCase):
    def setUp(self):
        mdp = secrets.token_urlsafe(16)
        self.a = Organisation.objects.create(nom="Alpha")
        self.b = Organisation.objects.create(nom="Bravo")
        user = get_user_model().objects.create_user("zoe", "zoe@x.fr", mdp)
        Membre.objects.filter(user=user).update(organisation=self.a, role=Role.GERANT)
        Membre.objects.create(user=user, organisation=self.b, role=Role.GERANT)
        self.zoe = get_user_model().objects.get(pk=user.pk)
        plan = Plan.objects.create(code="p", nom="P", prix_mensuel=Decimal(10))
        aujourdhui = timezone.localdate()
        Abonnement.objects.create(organisation=self.a, plan=plan, statut=Abonnement.ACTIF, debut=aujourdhui - datetime.timedelta(days=90))
        Abonnement.objects.create(organisation=self.b, plan=plan, statut=Abonnement.ESSAI, debut=aujourdhui - datetime.timedelta(days=90), essai_fin=aujourdhui - datetime.timedelta(days=1))
        self.client.force_login(self.zoe)

    def _travailler_dans(self, agence):
        self.assertEqual(self.client.post(reverse("mes_agences_choisir", args=[agence.pk])).status_code, 302)

    def test_a_terminated_agency_stays_closed_even_if_another_agency_of_the_account_is_active(self):
        self._travailler_dans(self.b)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 402)

    def test_the_paying_agency_stays_open(self):
        self._travailler_dans(self.a)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 200)
