"""B2-C : une opération diverse a un montant au débit OU au crédit, positif, avec au plus deux décimales.

Avant : débit et crédit étaient du texte libre (« abc », deux montants, aucun, montant négatif…). D1 (voir test_montants_operations) : la colonne est maintenant décimale ;
la saisie est lue par la même règle (virgule ou point, espaces de milliers) et stockée avec deux décimales.
"""
import datetime
import decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from md_cptable.models import FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, OPERATION_DIVERSE
from md_locative.models import FICHE_PROPRIETAIRE_locat
from tests.factories import make

D = decimal.Decimal

REJECTED_AMOUNTS = {
    "texte": "abc",
    "négatif": "-5",
    "zéro": "0",
    "zéro décimal": "0,00",
    "trois décimales": "1.234",
    "infini": "Infinity",
    "non numérique": "NaN",
    "notation scientifique": "1e3",
    "trop grand": "1" + "0" * 12,
    "deux séparateurs": "1,234.50",
}


class EntryAmountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.compte = make(FICHE_COMPTE_COMPTABLE, cls.alice)
        cls.proprio = make(FICHE_PROPRIETAIRE_locat, cls.alice)
        cls.journal = make(FICHE_JOURNAL_COMPTABLE, cls.alice)

    def setUp(self):
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False

    def _post(self, debit="", credit="", libelle="OD de test"):
        return self.client.post(reverse("add_ODCpt_comptable"), {
            "compte_cptable": self.compte.pk, "proprio": self.proprio.pk, "journal": self.journal.pk,
            "libelle": libelle, "date_op": datetime.date.today().isoformat(), "debit": debit, "credit": credit,
        })

    def _saved(self, libelle="OD de test"):
        return OPERATION_DIVERSE.objects.filter(libelle=libelle).first()

    def test_a_debit_alone_is_accepted(self):
        self.assertEqual(self._post(debit="150").status_code, 302)
        saved = self._saved()
        self.assertEqual((saved.debit, saved.credit), (D("150.00"), None))

    def test_a_credit_alone_is_accepted(self):
        self.assertEqual(self._post(credit="150.50").status_code, 302)
        saved = self._saved()
        self.assertEqual((saved.debit, saved.credit), (None, D("150.50")))

    def test_both_empty_is_refused(self):
        self.assertEqual(self._post().status_code, 200)
        self.assertIsNone(self._saved())

    def test_both_filled_is_refused(self):
        self.assertEqual(self._post(debit="10", credit="10").status_code, 200)
        self.assertIsNone(self._saved())

    def test_whitespace_only_counts_as_empty(self):
        self.assertEqual(self._post(debit="   ", credit="  ").status_code, 200)
        self.assertIsNone(self._saved())

    def test_invalid_amounts_are_refused_on_either_side(self):
        for nom, valeur in REJECTED_AMOUNTS.items():
            for cote in ("debit", "credit"):
                with self.subTest(cas=nom, cote=cote):
                    response = self._post(**{cote: valeur})
                    self.assertEqual(response.status_code, 200)
                    self.assertIsNone(self._saved())

    def test_the_amount_is_normalised_before_storage(self):
        for saisi, attendu in (("1 234,50", D("1234.50")), ("1\u202f234,5", D("1234.50")), (" 12,3 ", D("12.30")),
                               ("0,01", D("0.01")), ("007", D("7.00"))):
            with self.subTest(saisi=saisi):
                OPERATION_DIVERSE.objects.all().delete()
                self.assertEqual(self._post(debit=saisi).status_code, 302)
                self.assertEqual(self._saved().debit, attendu)

    def test_the_largest_accepted_amount_and_the_first_refused(self):
        self.assertEqual(self._post(debit="9999999999.99", libelle="max").status_code, 302)
        self.assertEqual(self._post(debit="10000000000", libelle="trop").status_code, 200)
        self.assertIsNotNone(self._saved("max"))
        self.assertIsNone(self._saved("trop"))

    def test_the_error_names_the_problem_without_technical_detail(self):
        page = self._post(debit="abc")
        self.assertContains(page, "montant")
        self.assertNotContains(page, "InvalidOperation")
        self.assertNotContains(page, "Traceback")

    def test_an_existing_entry_cannot_be_edited_into_an_invalid_one(self):
        self._post(debit="10")
        operation = self._saved()
        url = reverse("update_ODCpt_comptable", kwargs={"od_id": operation.pk})
        data = {"compte_cptable": self.compte.pk, "proprio": self.proprio.pk, "journal": self.journal.pk,
                "libelle": "OD de test", "date_op": datetime.date.today().isoformat(), "debit": "10", "credit": "5"}
        self.assertEqual(self.client.post(url, data).status_code, 200)
        operation.refresh_from_db()
        self.assertEqual((operation.debit, operation.credit), (D("10.00"), None))
        self.assertEqual(self.client.post(url, {**data, "credit": "", "debit": "20"}).status_code, 302)
        operation.refresh_from_db()
        self.assertEqual(operation.debit, D("20.00"))
