"""Les messages flash n'interprètent jamais le HTML saisi par l'utilisateur.

Régression de SEC-05 (docs/audit/03_SECURITY_AUDIT.md) : les gabarits de messages affichaient
`{{ message|safe }}` et la vue d'ajout d'échéance y insérait la désignation du prêt, saisie librement.
"""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from md_finance.models import FICHE_PRET_IMMOBILIER
from tests.factories import make

PAYLOAD = '<img src=x onerror="alert(1)">'


class MessageEscapingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", "alice@agence-a.fr")
        self.client.force_login(self.user)
        self.loan = make(FICHE_PRET_IMMOBILIER, self.user)
        FICHE_PRET_IMMOBILIER.objects.filter(pk=self.loan.pk).update(designation=PAYLOAD)

    def _add_installment(self):
        return self.client.post(reverse("ajouter_echeance", args=[self.loan.pk]), {
            "numero_echeance": "1", "date_echeance": "2026-02-01", "capital": "1", "interet": "1",
            "assurance": "0", "echeance": "2", "capital_restant": "9"}, follow=True)

    def test_loan_name_is_escaped_in_the_success_message(self):
        response = self._add_installment()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Echeance ajouter avec success")
        self.assertNotContains(response, PAYLOAD, html=False)
        self.assertContains(response, "&lt;img src=x")
