"""B2-A : supprimer une classe, un compte ou un journal comptable ne détruit plus en silence ce qui en dépend.

Avant : la suppression d'une classe emportait en cascade ses comptes, leurs opérations diverses, leurs prêts et leurs
échéances, sans que la confirmation ne liste rien. Désormais la base refuse (RESTRICT) et les vues expliquent.
RESTRICT plutôt que PROTECT : la suppression d'une agence entière (tout part ensemble) doit rester possible.
"""
from unittest import mock

from django.contrib.auth.models import User
from django.db.models import ProtectedError, RestrictedError
from django.contrib.messages import constants
from django.test import TestCase
from django.urls import reverse

from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               OPERATION_DIVERSE)
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from tests.factories import make

LOAN_ACCOUNT_FIELDS = ("cpt_comptable_capital", "cpt_comptable_interet", "cpt_comptable_frais",
                       "cpt_comptable_assur_empr")
REFUSED = "ne peut pas être supprimé"
# Ce que le comptage préalable renverrait si les dépendants apparaissaient après lui : (opérations, prêts).
NO_DEPENDANT_SEEN = (0, 0)


class AccountingDeletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def setUp(self):
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False

    def _delete(self, route, **kwargs):
        return self.client.post(reverse(route, kwargs=kwargs), follow=True)

    def test_a_refusal_is_shown_as_an_error_and_a_deletion_as_a_success(self):
        refuse = make(FICHE_COMPTE_COMPTABLE, self.alice).classe_comptable
        libre = make(FICHE_CLASSE_COMPTABLE, self.alice)
        niveaux = {}
        for nom, classe in (("refus", refuse), ("suppression", libre)):
            response = self._delete("supprimer_classe_comptable", classe_id=classe.pk)
            niveaux[nom] = [m.level for m in response.context["messages"]]
        self.assertEqual(niveaux, {"refus": [constants.ERROR], "suppression": [constants.SUCCESS]})

    # -- classe ---------------------------------------------------------------------------------------------------
    def test_a_class_that_has_accounts_is_refused_and_nothing_is_lost(self):
        compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
        classe = compte.classe_comptable
        response = self._delete("supprimer_classe_comptable", classe_id=classe.pk)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, REFUSED)
        self.assertContains(response, "1 compte")
        self.assertTrue(FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe.pk).exists())
        self.assertTrue(FICHE_COMPTE_COMPTABLE.objects.filter(pk=compte.pk).exists())

    def test_an_empty_class_is_deleted(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.alice)
        response = self._delete("supprimer_classe_comptable", classe_id=classe.pk)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe.pk).exists())
        self.assertNotContains(response, REFUSED)

    def test_the_class_confirmation_page_lists_what_blocks_the_deletion(self):
        compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
        page = self.client.get(reverse("supprimer_classe_comptable", args=[compte.classe_comptable.pk]))
        self.assertContains(page, "suppression impossible")
        self.assertTrue(FICHE_CLASSE_COMPTABLE.objects.filter(pk=compte.classe_comptable.pk).exists())

    def test_the_confirmation_page_of_an_empty_class_announces_no_obstacle(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.alice)
        page = self.client.get(reverse("supprimer_classe_comptable", args=[classe.pk]))
        self.assertNotContains(page, "suppression impossible")

    # -- compte ---------------------------------------------------------------------------------------------------
    def test_an_account_used_by_an_entry_is_refused(self):
        operation = make(OPERATION_DIVERSE, self.alice)
        compte = operation.compte_cptable
        response = self._delete("supprimer_cpt_comptable", cpt_id=compte.pk)
        self.assertContains(response, REFUSED)
        self.assertContains(response, "1 opération")
        self.assertTrue(FICHE_COMPTE_COMPTABLE.objects.filter(pk=compte.pk).exists())
        self.assertTrue(OPERATION_DIVERSE.objects.filter(pk=operation.pk).exists())

    def test_an_account_used_by_a_loan_is_refused_whichever_loan_field_holds_it(self):
        for field in LOAN_ACCOUNT_FIELDS:
            with self.subTest(champ=field):
                compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
                pret = make(FICHE_PRET_IMMOBILIER, self.alice)
                setattr(pret, field, compte)
                pret.save()
                response = self._delete("supprimer_cpt_comptable", cpt_id=compte.pk)
                self.assertContains(response, REFUSED)
                self.assertContains(response, "1 prêt")
                self.assertTrue(FICHE_COMPTE_COMPTABLE.objects.filter(pk=compte.pk).exists())
                self.assertTrue(FICHE_PRET_IMMOBILIER.objects.filter(pk=pret.pk).exists())

    def test_the_installments_of_a_refused_loan_are_untouched(self):
        compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
        echeance = make(FICHE_ECHEANCE, self.alice)
        pret = echeance.pret_immo
        pret.cpt_comptable_capital = compte
        pret.save()
        self._delete("supprimer_cpt_comptable", cpt_id=compte.pk)
        self.assertTrue(FICHE_PRET_IMMOBILIER.objects.filter(pk=pret.pk).exists())
        self.assertTrue(FICHE_ECHEANCE.objects.filter(pk=echeance.pk).exists())

    def test_an_unused_account_is_deleted(self):
        compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
        response = self._delete("supprimer_cpt_comptable", cpt_id=compte.pk)
        self.assertNotContains(response, REFUSED)
        self.assertFalse(FICHE_COMPTE_COMPTABLE.objects.filter(pk=compte.pk).exists())

    def test_the_account_confirmation_page_lists_what_blocks_the_deletion(self):
        operation = make(OPERATION_DIVERSE, self.alice)
        page = self.client.get(reverse("supprimer_cpt_comptable", args=[operation.compte_cptable.pk]))
        self.assertContains(page, "suppression impossible")

    # -- journal --------------------------------------------------------------------------------------------------
    def test_a_journal_used_by_an_entry_is_refused(self):
        operation = make(OPERATION_DIVERSE, self.alice)
        journal = make(FICHE_JOURNAL_COMPTABLE, self.alice)
        operation.journal = journal
        operation.save()
        response = self._delete("supprimer_journalCpt_comptable", journal_id=journal.pk)
        self.assertContains(response, REFUSED)
        self.assertContains(response, "1 opération")
        self.assertTrue(FICHE_JOURNAL_COMPTABLE.objects.filter(pk=journal.pk).exists())
        self.assertTrue(OPERATION_DIVERSE.objects.filter(pk=operation.pk).exists())

    def test_an_unused_journal_is_deleted(self):
        journal = make(FICHE_JOURNAL_COMPTABLE, self.alice)
        response = self._delete("supprimer_journalCpt_comptable", journal_id=journal.pk)
        self.assertNotContains(response, REFUSED)
        self.assertFalse(FICHE_JOURNAL_COMPTABLE.objects.filter(pk=journal.pk).exists())

    def test_the_journal_confirmation_page_lists_what_blocks_the_deletion(self):
        operation = make(OPERATION_DIVERSE, self.alice)
        journal = make(FICHE_JOURNAL_COMPTABLE, self.alice)
        operation.journal = journal
        operation.save()
        page = self.client.get(reverse("supprimer_journalCpt_comptable", args=[journal.pk]))
        self.assertContains(page, "suppression impossible")

    # -- garde au niveau du modèle, indépendante des vues -----------------------------------------------------------
    def test_the_database_itself_refuses_each_destructive_cascade(self):
        compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
        with self.assertRaises((ProtectedError, RestrictedError)):
            compte.classe_comptable.delete()
        operation = make(OPERATION_DIVERSE, self.alice)
        with self.assertRaises((ProtectedError, RestrictedError)):
            operation.compte_cptable.delete()
        journal = make(FICHE_JOURNAL_COMPTABLE, self.alice)
        operation.journal = journal
        operation.save()
        with self.assertRaises((ProtectedError, RestrictedError)):
            journal.delete()
        for field in LOAN_ACCOUNT_FIELDS:
            with self.subTest(champ=field):
                cible = make(FICHE_COMPTE_COMPTABLE, self.alice)
                pret = make(FICHE_PRET_IMMOBILIER, self.alice)
                setattr(pret, field, cible)
                pret.save()
                with self.assertRaises((ProtectedError, RestrictedError)):
                    cible.delete()

    def test_a_dependent_created_after_the_check_is_refused_by_the_database_not_a_500(self):
        compte = make(FICHE_COMPTE_COMPTABLE, self.alice)
        operation = make(OPERATION_DIVERSE, self.alice)
        operation.compte_cptable = compte
        operation.save()
        with mock.patch("md_cptable.views.dependants_du_compte", return_value=NO_DEPENDANT_SEEN), \
                self.assertLogs("md_cptable.views", level="ERROR"):
            response = self._delete("supprimer_cpt_comptable", cpt_id=compte.pk)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "liés viennent")
        self.assertNotContains(response, "RestrictedError")
        self.assertTrue(FICHE_COMPTE_COMPTABLE.objects.filter(pk=compte.pk).exists())
        self.assertTrue(OPERATION_DIVERSE.objects.filter(pk=operation.pk).exists())

    def test_deleting_a_whole_account_agency_still_works(self):
        # Tout part ensemble : RESTRICT l'autorise, PROTECT l'aurait interdit.
        operation = make(OPERATION_DIVERSE, self.alice)
        pret = make(FICHE_PRET_IMMOBILIER, self.alice)
        pret.cpt_comptable_capital = operation.compte_cptable
        pret.save()
        self.alice.delete()
        self.assertFalse(FICHE_COMPTE_COMPTABLE.objects.exists())
        self.assertFalse(OPERATION_DIVERSE.objects.exists())
        self.assertFalse(FICHE_PRET_IMMOBILIER.objects.exists())
