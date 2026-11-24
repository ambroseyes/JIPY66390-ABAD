"""R1.8 (fin) : unicités des comptes comptables (par agence) et des échéances (par prêt).

Avant : `unique=True` global. Le numéro d'échéance 1 ne pouvait exister que dans UN prêt de toute l'application, et le
message « existe déjà » révélait la donnée d'un autre client (SEC-05).
"""
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from tests.factories import make

INSTALLMENT = {"date_echeance": "2026-02-01", "capital": "1", "interet": "1", "assurance": "0", "echeance": "2",
               "capital_restant": "9"}


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.bob = User.objects.create_user("bob", "bob@agence-b.fr")        # collègue d'Alice
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")  # autre agence
        Membre.objects.filter(user=self.bob).update(organisation=self.alice.membre.organisation, role=Role.COLLABORATEUR)


class AccountUniquenessTests(Base):
    def test_two_agencies_can_use_the_same_code_and_designation(self):
        a, c = make(FICHE_COMPTE_COMPTABLE, self.alice), make(FICHE_COMPTE_COMPTABLE, self.carol)
        FICHE_COMPTE_COMPTABLE.objects.filter(pk=a.pk).update(code=4111, designation="Clients")
        FICHE_COMPTE_COMPTABLE.objects.filter(pk=c.pk).update(code=4111, designation="Clients")  # IntegrityError si global

    def test_one_agency_cannot_use_them_twice(self):
        first, second = make(FICHE_COMPTE_COMPTABLE, self.alice), make(FICHE_COMPTE_COMPTABLE, self.alice)
        FICHE_COMPTE_COMPTABLE.objects.filter(pk=first.pk).update(code=4111, designation="Clients")
        for field, value in (("code", 4111), ("designation", "Clients")):
            with self.subTest(champ=field), self.assertRaises(IntegrityError), transaction.atomic():
                FICHE_COMPTE_COMPTABLE.objects.filter(pk=second.pk).update(**{field: value})

    def test_the_owner_is_always_the_owner_of_the_class(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.alice)
        compte = FICHE_COMPTE_COMPTABLE.objects.create(classe_comptable=classe, code=1, designation="Capital")
        self.assertEqual(compte.user, self.alice)
        forged = FICHE_COMPTE_COMPTABLE.objects.create(classe_comptable=classe, code=2, designation="Autre", user=self.carol)
        self.assertEqual(forged.user, self.alice, "le propriétaire ne peut pas être forcé : il suit la classe")

    def _post(self, user, code, designation, classe):
        self.client.force_login(user)
        return self.client.post(reverse("add_cpt_comptable"),
                                {"classe_comptable": classe.pk, "code": code, "designation": designation})

    def test_a_duplicate_in_the_agency_is_refused_with_a_message_never_a_500(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.alice)
        self.assertEqual(self._post(self.alice, 4111, "Clients", classe).status_code, 302)
        for field, args in (("code", (4111, "Autre libellé")), ("designation", (4112, "Clients"))):
            with self.subTest(champ=field):
                response = self._post(self.alice, *args, classe)
                self.assertEqual(response.status_code, 200)
        self.assertEqual(FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable=classe).count(), 1)

    def test_a_colleague_cannot_duplicate_the_agencys_account(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.alice)
        self._post(self.alice, 4111, "Clients", classe)
        self.assertEqual(self._post(self.bob, 4111, "Clients 2", classe).status_code, 200)

    def test_another_agency_is_not_told_the_value_exists(self):
        self._post(self.alice, 4111, "Clients", make(FICHE_CLASSE_COMPTABLE, self.alice))
        response = self._post(self.carol, 4111, "Clients", make(FICHE_CLASSE_COMPTABLE, self.carol))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(FICHE_COMPTE_COMPTABLE.objects.filter(code=4111).count(), 2)

    def test_editing_an_account_keeps_its_own_values(self):
        compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
        self.client.force_login(self.alice)
        response = self.client.post(reverse("update_cpt_comptable", args=[compte.pk]),
                                    {"classe_comptable": compte.classe_comptable_id, "code": compte.code,
                                     "designation": compte.designation})
        self.assertEqual(response.status_code, 302)


class InstallmentUniquenessTests(Base):
    def _loan(self, user):
        return make(FICHE_PRET_IMMOBILIER, user)

    def test_the_same_number_can_exist_in_two_loans(self):
        first, second = self._loan(self.alice), self._loan(self.carol)
        for loan in (first, second):
            echeance = make(FICHE_ECHEANCE, loan.user)
            FICHE_ECHEANCE.objects.filter(pk=echeance.pk).update(pret_immo=loan, numero_echeance=1)  # IntegrityError si global
        self.assertEqual(FICHE_ECHEANCE.objects.filter(numero_echeance=1).count(), 2)

    def test_the_same_number_cannot_exist_twice_in_one_loan(self):
        loan = self._loan(self.alice)
        a, b = make(FICHE_ECHEANCE, self.alice), make(FICHE_ECHEANCE, self.alice)
        FICHE_ECHEANCE.objects.filter(pk__in=[a.pk, b.pk]).update(pret_immo=loan)
        FICHE_ECHEANCE.objects.filter(pk=a.pk).update(numero_echeance=7)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FICHE_ECHEANCE.objects.filter(pk=b.pk).update(numero_echeance=7)

    def _create(self, user, loan, number):
        self.client.force_login(user)
        return self.client.post(reverse("ajouter_echeance", args=[loan.pk]), {"numero_echeance": number, **INSTALLMENT})

    def test_creating_a_duplicate_in_the_same_loan_is_refused_with_a_message(self):
        loan = self._loan(self.alice)
        self.assertEqual(self._create(self.alice, loan, 1).status_code, 302)
        response = self._create(self.alice, loan, 1)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pour ce prêt")
        self.assertEqual(FICHE_ECHEANCE.objects.filter(pret_immo=loan).count(), 1)

    def test_another_loan_or_agency_never_blocks_nor_reveals(self):
        mine, theirs = self._loan(self.alice), self._loan(self.carol)
        self._create(self.carol, theirs, 1)
        response = self._create(self.alice, mine, 1)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(FICHE_ECHEANCE.objects.filter(numero_echeance=1).count(), 2)

    def test_a_second_loan_of_the_same_agency_can_reuse_a_number(self):
        one, two = self._loan(self.alice), self._loan(self.alice)
        self._create(self.alice, one, 1)
        self.assertEqual(self._create(self.alice, two, 1).status_code, 302)

    def _update(self, user, echeance, number):
        self.client.force_login(user)
        return self.client.post(reverse("update_echeance_immo", args=[echeance.pret_immo_id, echeance.pk]),
                                {"pret_immo": echeance.pret_immo_id, "numero_echeance": number, **INSTALLMENT})

    def test_renumbering_to_a_taken_number_in_the_same_loan_is_refused(self):
        loan = self._loan(self.alice)
        self._create(self.alice, loan, 1)
        self._create(self.alice, loan, 2)
        second = FICHE_ECHEANCE.objects.get(pret_immo=loan, numero_echeance=2)
        self.assertEqual(self._update(self.alice, second, 1).status_code, 200)
        second.refresh_from_db()
        self.assertEqual(second.numero_echeance, 2)

    def test_keeping_its_own_number_on_update_is_fine(self):
        loan = self._loan(self.alice)
        self._create(self.alice, loan, 3)
        own = FICHE_ECHEANCE.objects.get(pret_immo=loan)
        self.assertEqual(self._update(self.alice, own, 3).status_code, 302)
