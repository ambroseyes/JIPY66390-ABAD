"""B2-B : les montants d'un prêt sont des décimaux bornés, jamais négatifs ; la conversion garde les valeurs existantes.

Avant : « assurance » et « échéance » étaient des entiers (centimes perdus) alors que capital et intérêts étaient
décimaux ; plafonds absurdes (jusqu'à 10^23, qui débordaient sur PostgreSQL) ; aucun minimum.
"""
import datetime
import decimal

from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from tests.factories import make, make_old

D = decimal.Decimal
AMOUNT_FIELDS = ("capital", "interet", "assurance", "echeance", "capital_restant")
INT4_MAX = 2**31 - 1
LARGEST_AMOUNT = "9999999.999"      # 10 chiffres dont 3 décimales
FIRST_TOO_LARGE = "10000000"
OLD_USERNAME = "avant@agence.fr"


def installment(**changes):
    values = {"numero_echeance": "1", "date_echeance": "2026-02-01", "capital": "700", "interet": "300",
              "assurance": "25.50", "echeance": "1025.5", "capital_restant": "9300"}
    return {**values, **changes}


class InstallmentAmountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.loan = make(FICHE_PRET_IMMOBILIER, cls.alice)

    def setUp(self):
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False

    def _create(self, **changes):
        return self.client.post(reverse("ajouter_echeance", args=[self.loan.pk]), installment(**changes))

    def _count(self):
        return FICHE_ECHEANCE.objects.filter(pret_immo=self.loan).count()

    def test_insurance_and_installment_keep_their_cents(self):
        self.assertEqual(self._create().status_code, 302)
        saved = FICHE_ECHEANCE.objects.get(pret_immo=self.loan)
        self.assertEqual((saved.assurance, saved.echeance), (D("25.500"), D("1025.500")))

    def test_a_negative_amount_is_refused_in_each_field(self):
        for field in AMOUNT_FIELDS:
            with self.subTest(champ=field):
                self.assertEqual(self._create(**{field: "-1"}).status_code, 200)
                self.assertEqual(self._count(), 0)

    def test_zero_is_accepted_everywhere_including_the_last_remaining_capital(self):
        zeros = {field: "0" for field in AMOUNT_FIELDS}
        self.assertEqual(self._create(**zeros).status_code, 302)

    def test_an_amount_too_large_for_the_column_is_a_form_error_not_a_500(self):
        for field in AMOUNT_FIELDS:
            with self.subTest(champ=field):
                self.assertEqual(self._create(**{field: FIRST_TOO_LARGE}).status_code, 200)
                self.assertEqual(self._count(), 0)

    def test_the_largest_amount_the_column_holds_is_accepted(self):
        # Le total est calculé par le serveur (capital + intérêts + assurance) : il ne tient dans la colonne que si la somme y tient.
        plus_grand = {"capital": "0", "interet": "0", "assurance": LARGEST_AMOUNT, "echeance": LARGEST_AMOUNT, "capital_restant": LARGEST_AMOUNT}
        self.assertEqual(self._create(**plus_grand).status_code, 302)
        saved = FICHE_ECHEANCE.objects.get(pret_immo=self.loan)
        self.assertEqual(saved.assurance, D(LARGEST_AMOUNT))

    def test_each_component_alone_at_its_maximum_is_accepted_and_the_server_total_follows(self):
        for rang, composante in enumerate(("capital", "interet", "assurance"), start=10):
            with self.subTest(composante=composante):
                zeros = {"capital": "0", "interet": "0", "assurance": "0", "echeance": "0", "capital_restant": LARGEST_AMOUNT}
                numero = str(rang)
                reponse = self._create(**{**zeros, composante: LARGEST_AMOUNT, "numero_echeance": numero})
                self.assertEqual(reponse.status_code, 302)
                enregistree = FICHE_ECHEANCE.objects.get(pret_immo=self.loan, numero_echeance=int(numero))
                self.assertEqual((getattr(enregistree, composante), enregistree.echeance, enregistree.capital_restant),
                                 (D(LARGEST_AMOUNT), D(LARGEST_AMOUNT), D(LARGEST_AMOUNT)))

    def test_the_installment_number_stays_inside_what_the_database_stores(self):
        self.assertEqual(self._create(numero_echeance=str(INT4_MAX + 1)).status_code, 200)
        self.assertEqual(self._count(), 0)
        self.assertEqual(self._create(numero_echeance=str(INT4_MAX)).status_code, 302)

    def test_editing_an_installment_applies_the_same_rules(self):
        self._create()
        saved = FICHE_ECHEANCE.objects.get(pret_immo=self.loan)
        url = reverse("update_echeance_immo", args=[self.loan.pk, saved.pk])
        data = {**installment(), "pret_immo": self.loan.pk}
        for field in AMOUNT_FIELDS:
            with self.subTest(champ=field):
                self.assertEqual(self.client.post(url, {**data, field: "-1"}).status_code, 200)
        saved.refresh_from_db()
        self.assertEqual(saved.assurance, D("25.500"))
        self.assertEqual(self.client.post(url, {**data, "assurance": "30.25"}).status_code, 302)
        saved.refresh_from_db()
        self.assertEqual(saved.assurance, D("30.250"))


class LoanAmountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.proprio = make(FICHE_PRET_IMMOBILIER, cls.alice).proprio

    def setUp(self):
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False

    def _create(self, code, montant):
        return self.client.post(reverse("ajouter_pret_md_finance"), {
            "proprio": self.proprio.pk, "code": code, "designation": f"Prêt {code}", "montant": montant,
            "date_pret": datetime.date.today().isoformat(), "taux_interet": "2%", "duree_pret": "12mois"})

    def test_the_loan_amount_must_be_positive(self):
        for index, montant in enumerate(("0", "-1000", "0.00", "-0.01")):
            with self.subTest(montant=montant):
                self.assertEqual(self._create(f"M{index}", montant).status_code, 200)
                self.assertFalse(FICHE_PRET_IMMOBILIER.objects.filter(code=f"M{index}").exists())

    def test_the_smallest_valid_amount_is_accepted(self):
        self.assertEqual(self._create("MIN", "0.01").status_code, 302)

    def test_an_amount_too_large_for_the_column_is_a_form_error_not_a_500(self):
        self.assertEqual(self._create("BIG", "100000000").status_code, 200)
        self.assertFalse(FICHE_PRET_IMMOBILIER.objects.filter(code="BIG").exists())


class ConversionKeepsExistingValuesTests(TransactionTestCase):
    """La migration doit convertir les entiers déjà stockés sans les altérer, sur des données réelles de l'ancien schéma."""

    before = [("md_finance", "0004_protection_ecritures")]

    def _fixture_teardown(self):
        # Le nettoyage habituel d'un TransactionTestCase vide toutes les tables, y compris le journal d'audit, que
        # PostgreSQL protège (table en ajout seul) : il échouerait. Ce test supprime donc lui-même ses lignes (tearDown).
        pass

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        User.objects.filter(username=OLD_USERNAME).delete()  # emporte en cascade le prêt et l'échéance créés

    def test_integer_amounts_become_the_same_decimal_values(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        old = executor.loader.project_state(self.before).apps
        user = old.get_model("auth", "User").objects.create(username=OLD_USERNAME, password="!")  # noqa: S106 - marqueur Django, pas un secret
        pret_model = old.get_model("md_finance", "FICHE_PRET_IMMOBILIER")
        # Un prêt minimal : seuls les champs obligatoires, valeurs neutres.
        pret_values = {}
        for field in pret_model._meta.concrete_fields:
            if field.primary_key or field.null or field.has_default() or field.blank:
                continue
            if field.is_relation:
                pret_values[field.name] = (user if field.related_model._meta.label == "auth.User"
                                           else make_old(old, field.related_model, user))
            elif field.get_internal_type() == "DecimalField":
                pret_values[field.name] = D("1")
            elif field.get_internal_type() == "DateField":
                pret_values[field.name] = datetime.date(2026, 1, 1)
            else:
                pret_values[field.name] = "1" if field.name in ("taux_interet", "duree_pret") else f"v-{field.name}"   # D2 : taux et durée sont lus par la migration
        pret = pret_model.objects.create(**pret_values)
        echeance_model = old.get_model("md_finance", "FICHE_ECHEANCE")
        echeance_model.objects.create(pret_immo=pret, numero_echeance=1, date_echeance=datetime.date(2026, 2, 1),
                                      capital=D("700"), interet=D("300"), assurance=25, echeance=1040,
                                      capital_restant=D("9300"))

        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        new = executor.loader.project_state(executor.loader.graph.leaf_nodes()).apps
        converted = new.get_model("md_finance", "FICHE_ECHEANCE").objects.get()
        self.assertEqual((converted.assurance, converted.echeance), (D("25"), D("1040")))
        self.assertIsInstance(converted.assurance, decimal.Decimal)
