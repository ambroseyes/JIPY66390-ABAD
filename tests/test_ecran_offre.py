"""Écran « Offre et abonnement » : offre actuelle, consommation, comparaison, confirmation explicite POST CSRF, seul le gérant applique."""

from django.test import Client
from django.urls import reverse

from abonnements.models import Abonnement, ChangementFormule
from core.models import Role
from tests.test_changement_formule import Base


class EcranOffreTests(Base):
    def setUp(self):
        super().setUp()
        self.abonner(self.pro)
        self.client.force_login(self.gerant)

    def test_anonymous_is_redirected_to_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("offre_abonnement")).status_code, 302)

    def test_shows_current_offer_and_consumption_against_quotas(self):
        r = self.client.get(reverse("offre_abonnement"))
        self.assertContains(r, "Professionnel")
        self.assertContains(r, "Utilisateurs")
        self.assertContains(r, "2 / 3")
        self.assertContains(r, "<svg")                         # {% xxl_icon %}

    def test_comparison_shows_fee_to_settle_and_says_no_payment_is_made(self):
        r = self.client.get(reverse("offre_abonnement"), {"cible": "equipe"})
        self.assertContains(r, "À régler")
        self.assertContains(r, "Aucun paiement n")
        self.assertContains(r, 'name="csrfmiddlewaretoken"')
        self.assertContains(r, 'name="confirmer"')

    def test_unknown_target_is_ignored(self):
        self.assertEqual(self.client.get(reverse("offre_abonnement"), {"cible": "inconnu"}).status_code, 200)

    def test_downgrade_comparison_lists_overshoots_and_data_preservation(self):
        Abonnement.objects.update(plan=self.equipe)
        for i in range(3):
            self.membre(f"v{i}", self.agence, Role.COLLABORATEUR)
        r = self.client.get(reverse("offre_abonnement"), {"cible": "professionnel"})
        self.assertContains(r, "aucune donnée n")
        self.assertContains(r, "Accès API")

    def test_post_without_explicit_confirmation_changes_nothing(self):
        r = self.client.post(reverse("offre_changer"), {"cible": "equipe", "cle": "k1"})
        self.assertEqual(Abonnement.objects.get().plan, self.pro)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "confirm")

    def test_post_with_confirmation_applies_and_replay_is_idempotent(self):
        donnees = {"cible": "equipe", "cle": "k1", "confirmer": "1"}
        self.assertEqual(self.client.post(reverse("offre_changer"), donnees).status_code, 302)
        self.client.post(reverse("offre_changer"), donnees)
        self.assertEqual(Abonnement.objects.get().plan, self.equipe)
        self.assertEqual(ChangementFormule.objects.count(), 1)

    def test_a_collaborator_cannot_change_the_plan(self):
        self.client.force_login(self.collab)
        r = self.client.post(reverse("offre_changer"), {"cible": "equipe", "cle": "k1", "confirmer": "1"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Abonnement.objects.get().plan, self.pro)

    def test_csrf_is_enforced(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.gerant)
        r = client.post(reverse("offre_changer"), {"cible": "equipe", "cle": "k1", "confirmer": "1"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Abonnement.objects.get().plan, self.pro)

    def test_get_on_the_change_endpoint_is_not_allowed(self):
        self.assertEqual(self.client.get(reverse("offre_changer")).status_code, 405)

    def test_the_screen_shows_only_the_active_agency(self):
        self.abonner(self.equipe, agence=self.autre)
        self.client.force_login(self.gerant_b)
        self.assertContains(self.client.get(reverse("offre_abonnement")), "Équipe")
