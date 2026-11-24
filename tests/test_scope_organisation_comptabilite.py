"""R2.2 (suite) : md_cptable et md_finance sont scopés par organisation."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from tests.factories import make, objects_in

# (route de liste, modèle, route de modification, fabrique des arguments)
CPTABLE = [
    ("list_classe_comptable", FICHE_CLASSE_COMPTABLE, "update_classe_comptable", lambda o: {"classe_id": o.pk}),
    ("list_cpt_comptable", FICHE_COMPTE_COMPTABLE, "update_cpt_comptable", lambda o: {"cpt_id": o.pk}),
    ("list_typCpt_comptable", FICHE_TYPE_COMPTABILITE, "update_typCpt_comptable", lambda o: {"typcpt_id": o.pk}),
    ("list_journalCpt_comptable", FICHE_JOURNAL_COMPTABLE, "update_journalCpt_comptable", lambda o: {"journal_id": o.pk}),
    ("list_ODCpt_comptable", OPERATION_DIVERSE, "update_ODCpt_comptable", lambda o: {"od_id": o.pk}),
    ("list_APIs", FICHE_PAIEMENT_CARTE_BANCAIRE, "update_APIs", lambda o: {"api_id": o.pk}),
]


class AccountingScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")      # collègue d'Alice
        cls.carol = User.objects.create_user("carol", "carol@agence-c.fr")  # autre agence
        Membre.objects.filter(user=cls.bob).update(organisation=cls.alice.membre.organisation, role=Role.COLLABORATEUR)

    def setUp(self):
        self.client.raise_request_exception = False

    def _sees(self, user, url, model, pk):
        self.client.force_login(user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return any(type(o) is model and o.pk == pk for o in objects_in(response.context))

    def test_lists_and_edits_cover_the_whole_organisation_and_nothing_else(self):
        for list_name, model, update_name, args in CPTABLE:
            with self.subTest(module=list_name):
                obj = make(model, self.alice)
                url = reverse(list_name)
                self.assertTrue(self._sees(self.alice, url, model, obj.pk), "témoin : l'auteur voit sa fiche")
                self.assertTrue(self._sees(self.bob, url, model, obj.pk), "le collègue doit voir la fiche")
                self.assertFalse(self._sees(self.carol, url, model, obj.pk), "une autre agence ne doit rien voir")
                edit = reverse(update_name, kwargs=args(obj))
                self.client.force_login(self.bob)
                self.assertEqual(self.client.get(edit).status_code, 200)
                self.client.force_login(self.carol)
                self.assertEqual(self.client.get(edit).status_code, 404)

    def test_the_account_form_offers_the_colleagues_classes_but_not_another_agencys(self):
        classe_alice = make(FICHE_CLASSE_COMPTABLE, self.alice)
        classe_carol = make(FICHE_CLASSE_COMPTABLE, self.carol)
        self.client.force_login(self.bob)
        page = self.client.get(reverse("add_cpt_comptable"))
        self.assertContains(page, classe_alice.designation)
        self.assertNotContains(page, classe_carol.designation)

    def test_a_duplicate_of_a_colleagues_value_is_refused(self):
        make(FICHE_CLASSE_COMPTABLE, self.alice)
        existing = FICHE_CLASSE_COMPTABLE.objects.get(user=self.alice)
        self.client.force_login(self.bob)
        response = self.client.post(reverse("add_classe_comptable"), {"designation": existing.designation})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FICHE_CLASSE_COMPTABLE.objects.filter(designation=existing.designation).count(), 1)

    def test_a_colleague_editing_a_class_does_not_become_its_author(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.alice)
        self.client.force_login(self.bob)
        self.client.post(reverse("update_classe_comptable", args=[classe.pk]), {"designation": "Renommée"})
        classe.refresh_from_db()
        self.assertEqual((classe.designation, classe.user), ("Renommée", self.alice))


class FinanceScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")
        cls.carol = User.objects.create_user("carol", "carol@agence-c.fr")
        Membre.objects.filter(user=cls.bob).update(organisation=cls.alice.membre.organisation, role=Role.COLLABORATEUR)
        cls.pret = make(FICHE_PRET_IMMOBILIER, cls.alice)
        cls.echeance = make(FICHE_ECHEANCE, cls.alice)

    def setUp(self):
        self.client.raise_request_exception = False

    def test_loan_and_installment_pages_follow_the_organisation(self):
        pages = [reverse("update_pret_immo", args=[self.pret.pk]),
                 reverse("update_echeance_immo", args=[self.echeance.pret_immo_id, self.echeance.pk])]
        for url in pages:
            with self.subTest(url=url):
                self.client.force_login(self.bob)
                self.assertEqual(self.client.get(url).status_code, 200)
                self.client.force_login(self.carol)
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_the_loan_form_offers_the_colleagues_owners_and_accounts(self):
        from md_locative.models import FICHE_PROPRIETAIRE_locat
        proprio = make(FICHE_PROPRIETAIRE_locat, self.alice)
        autre = make(FICHE_PROPRIETAIRE_locat, self.carol)
        self.client.force_login(self.bob)
        page = self.client.get(reverse("ajouter_pret_md_finance"))
        self.assertContains(page, proprio.name)
        self.assertNotContains(page, autre.name)


class HomeDashboardScopeTests(TestCase):
    """L'accueil compte ce que les listes montrent : les fiches de l'organisation, pas du seul compte."""

    @classmethod
    def setUpTestData(cls):
        import datetime
        from md_reg.models import FICHE_PROJET_MANDAT
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")
        cls.carol = User.objects.create_user("carol", "carol@agence-c.fr")
        Membre.objects.filter(user=cls.bob).update(organisation=cls.alice.membre.organisation, role=Role.COLLABORATEUR)
        past = datetime.date.today() - datetime.timedelta(days=10)
        mandat = make(FICHE_PROJET_MANDAT, cls.alice)
        FICHE_PROJET_MANDAT.objects.filter(pk=mandat.pk).update(is_mandat=True, date_fin=past)
        echeance = make(FICHE_ECHEANCE, cls.alice)
        FICHE_ECHEANCE.objects.filter(pk=echeance.pk).update(is_regle=False, date_echeance=past)

    def _home(self, user):
        self.client.force_login(user)
        return self.client.get(reverse("index_annones"))

    def test_a_colleague_sees_the_agencys_overdue_items_and_an_outsider_does_not(self):
        for text in ("mandat expiré", "échéance de prêt non réglée"):
            with self.subTest(ligne=text):
                self.assertContains(self._home(self.alice), text)
                self.assertContains(self._home(self.bob), text)
                self.assertNotContains(self._home(self.carol), text)
