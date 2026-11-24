"""R2.2 (fin) : md_travaux, md_extranet et la ligne « travaux » de l'accueil suivent l'organisation."""
import datetime

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_extranet.models import FICHE_EXTRANET
from md_locative.models import FICHE_INFOS_PROPRIETAIRE_EXTRANET, FICHE_PROPRIETAIRE_locat
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make, objects_in


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")      # collègue d'Alice
        cls.carol = User.objects.create_user("carol", "carol@agence-c.fr")  # autre agence
        Membre.objects.filter(user=cls.bob).update(organisation=cls.alice.membre.organisation, role=Role.COLLABORATEUR)

    def setUp(self):
        self.client.raise_request_exception = False

    def sees(self, user, url, model, pk):
        self.client.force_login(user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return any(type(o) is model and o.pk == pk for o in objects_in(response.context))


class TravauxScopeTests(Base):
    def test_list_and_edit_cover_the_organisation_only(self):
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.alice)
        url = reverse("liste_dossier_travaux")
        self.assertTrue(self.sees(self.alice, url, FICHE_DOSSIER_TRAVAUX, dossier.pk))
        self.assertTrue(self.sees(self.bob, url, FICHE_DOSSIER_TRAVAUX, dossier.pk))
        self.assertFalse(self.sees(self.carol, url, FICHE_DOSSIER_TRAVAUX, dossier.pk))
        edit = reverse("update_dossier_travaux", args=[dossier.pk])
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(edit).status_code, 200)
        self.client.force_login(self.carol)
        self.assertEqual(self.client.get(edit).status_code, 404)

    def test_the_form_offers_the_colleagues_owners_only(self):
        mine, other = make(FICHE_PROPRIETAIRE_locat, self.alice), make(FICHE_PROPRIETAIRE_locat, self.carol)
        self.client.force_login(self.bob)
        page = self.client.get(reverse("add_dossier_travaux"))
        self.assertContains(page, mine.name)
        self.assertNotContains(page, other.name)

    def test_the_home_dashboard_counts_the_organisations_works(self):
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.alice)
        FICHE_DOSSIER_TRAVAUX.objects.filter(pk=dossier.pk).update(
            fin_travaux=False, statut="en_cours", date_fin=datetime.date.today() - datetime.timedelta(days=5))
        self.client.force_login(self.alice)
        expected = self.client.get(reverse("index_annones")).content.decode()
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse("index_annones")).content.decode().count("travaux"),
                         expected.count("travaux"), "le collègue doit voir les mêmes lignes « travaux » qu'Alice")
        self.client.force_login(self.carol)
        self.assertLess(self.client.get(reverse("index_annones")).content.decode().count("travaux"),
                        expected.count("travaux"))


class ExtranetScopeTests(Base):
    def test_list_and_edit_cover_the_organisation_only(self):
        extranet = make(FICHE_EXTRANET, self.alice)
        url = reverse("list_extranet")
        self.assertTrue(self.sees(self.bob, url, FICHE_EXTRANET, extranet.pk))
        self.assertFalse(self.sees(self.carol, url, FICHE_EXTRANET, extranet.pk))
        edit = reverse("update_extranet", args=[extranet.pk])
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(edit).status_code, 200)
        self.client.force_login(self.carol)
        self.assertEqual(self.client.get(edit).status_code, 404)

    def test_a_colleague_can_unsubscribe_an_agency_owner_and_an_outsider_cannot(self):
        owner = make(FICHE_PROPRIETAIRE_locat, self.alice)
        portal = User.objects.create_user("portail", "portail@agence-a.fr")
        infos = FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.create(
            proprietaire=owner, extranet=make(FICHE_EXTRANET, self.alice), user=portal, iscription=True)
        url = reverse("desinscrireExtranet", args=[owner.pk])
        self.client.force_login(self.carol)
        self.assertEqual(self.client.post(url).status_code, 404)
        infos.refresh_from_db()
        self.assertTrue(infos.iscription)
        self.assertEqual(mail.outbox, [])
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(url).status_code, 302)
        infos.refresh_from_db()
        self.assertFalse(infos.iscription)

    def test_the_owner_list_of_the_signup_page_covers_the_organisation(self):
        owner = make(FICHE_PROPRIETAIRE_locat, self.alice)
        FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.create(
            proprietaire=owner, extranet=make(FICHE_EXTRANET, self.alice),
            user=User.objects.create_user("portail", "portail@agence-a.fr"), iscription=True)
        self.client.force_login(self.bob)
        self.assertContains(self.client.get(reverse("inscription_extranet")), owner.name)
        self.client.force_login(self.carol)
        self.assertNotContains(self.client.get(reverse("inscription_extranet")), owner.name)
