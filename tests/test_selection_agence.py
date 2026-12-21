"""IAM-3, C3b-2 : choisir l'agence active. Un compte à plusieurs agences voit la liste de SES agences, en choisit une (POST), et la session s'en souvient ;
une agence dont il n'est pas membre est introuvable (404) ; à la connexion, un choix précédent n'est jamais repris et un compte à plusieurs agences est
conduit au choix. Un compte à une seule agence ne voit aucun changement.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role


class Base(TestCase):
    def setUp(self):
        User = get_user_model()
        self.a = Organisation.objects.create(nom="Agence Alpha")
        self.b = Organisation.objects.create(nom="Agence Bravo")
        self.c = Organisation.objects.create(nom="Agence Secrète")
        self.zoe = User.objects.create_user("zoe", "zoe@x.fr", "Mot-de-passe-solide-42")
        Membre.objects.filter(user=self.zoe).update(organisation=self.a, role=Role.GERANT)
        Membre.objects.create(user=self.zoe, organisation=self.b, role=Role.COLLABORATEUR)
        self.seul = User.objects.create_user("seul", "seul@x.fr", "Mot-de-passe-solide-42")
        self.zoe = User.objects.get(pk=self.zoe.pk)


class ListeEtChoixTests(Base):
    def test_the_list_shows_only_my_agencies_with_the_active_one_marked(self):
        self.client.force_login(self.zoe)
        page = self.client.get(reverse("mes_agences"))
        self.assertContains(page, "Agence Alpha")
        self.assertContains(page, "Agence Bravo")
        self.assertNotContains(page, "Agence Secrète")
        self.assertContains(page, "agence active")

    def test_choosing_stores_the_choice_and_switches_the_rights(self):
        self.client.force_login(self.zoe)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 200)            # gérante chez Alpha
        reponse = self.client.post(reverse("mes_agences_choisir", args=[self.b.pk]))
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(self.client.session["agence_active_id"], self.b.pk)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 403)            # collaboratrice chez Bravo

    def test_an_agency_that_is_not_mine_is_a_404_and_changes_nothing(self):
        self.client.force_login(self.zoe)
        self.assertEqual(self.client.post(reverse("mes_agences_choisir", args=[self.c.pk])).status_code, 404)
        self.assertNotIn("agence_active_id", self.client.session)

    def test_choosing_needs_a_post_and_a_signed_in_account(self):
        self.client.force_login(self.zoe)
        self.assertEqual(self.client.get(reverse("mes_agences_choisir", args=[self.b.pk])).status_code, 405)
        self.client.logout()
        reponse = self.client.post(reverse("mes_agences_choisir", args=[self.b.pk]))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/", reponse["Location"])


class ConnexionTests(Base):
    def connecter(self, email):
        return self.client.post(reverse("accounts_login"), {"email": email, "password": "Mot-de-passe-solide-42"})

    def test_a_multi_agency_account_is_led_to_the_choice_at_sign_in(self):
        reponse = self.connecter("zoe@x.fr")
        self.assertRedirects(reponse, reverse("mes_agences"), fetch_redirect_response=False)

    def test_a_single_agency_account_goes_straight_to_the_home_page(self):
        reponse = self.connecter("seul@x.fr")
        self.assertRedirects(reponse, reverse("index_annones"), fetch_redirect_response=False)

    def test_a_previous_choice_is_never_carried_over_to_a_new_sign_in(self):
        self.client.force_login(self.zoe)
        session = self.client.session
        session["agence_active_id"] = self.b.pk
        session.save()
        self.connecter("zoe@x.fr")
        self.assertNotIn("agence_active_id", self.client.session)


class JournalDuChangementTests(Base):
    """Changer d'agence active change tous les droits et toutes les fiches visibles : l'événement est dans la piste d'audit (qui, de quelle agence, vers laquelle)."""

    def evenements(self):
        from audit.models import Action, AuditEvent
        return AuditEvent.objects.filter(action=Action.AGENCE_CHANGEE)

    def test_a_switch_is_recorded_with_the_old_and_the_new_agency(self):
        self.client.force_login(self.zoe)
        self.client.post(reverse("mes_agences_choisir", args=[self.b.pk]))
        (evenement,) = self.evenements()
        self.assertEqual((evenement.acteur_id, evenement.objet_type, evenement.objet_id), (self.zoe.pk, "organisation", str(self.b.pk)))
        self.assertEqual(evenement.details, {"de": self.a.pk, "vers": self.b.pk})

    def test_choosing_the_agency_already_active_records_nothing(self):
        self.client.force_login(self.zoe)
        self.client.post(reverse("mes_agences_choisir", args=[self.a.pk]))
        self.assertEqual(self.evenements().count(), 0)

    def test_an_agency_of_which_i_am_not_a_member_is_a_404_and_leaves_no_event(self):
        self.client.force_login(self.zoe)
        self.assertEqual(self.client.post(reverse("mes_agences_choisir", args=[self.c.pk])).status_code, 404)
        self.assertEqual(self.evenements().count(), 0)

    def test_a_failure_to_write_the_trail_never_blocks_the_switch(self):
        from unittest import mock

        from django.db import DatabaseError
        self.client.force_login(self.zoe)
        with mock.patch("audit.models.AuditEvent.objects.create", side_effect=DatabaseError("panne")), self.assertLogs("audit", level="ERROR"):
            reponse = self.client.post(reverse("mes_agences_choisir", args=[self.b.pk]))
        self.assertEqual((reponse.status_code, self.client.session["agence_active_id"]), (302, self.b.pk))
