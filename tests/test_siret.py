"""B2-E : le numéro de SIRET est un texte de 14 chiffres, unique ; aucun SIRET valide ne pouvait être enregistré avant.

Avant : entier de 16 bits (PostgreSQL : jusqu'à 32 767), message de validation annonçant 15 chiffres, zéros initiaux perdus.
"""
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from accounts.models import EntrepriseUserImmo
from tests.factories import make_old
from tests.juridique import cgu_publiee, donnees_acceptation

STRONG = "Zx9!vK2#pQ7wLm4"  # noqa: S105 - mot de passe de test, aucun secret
SIRET = "12345678901234"
LEADING_ZERO = "01234567890123"
OLD_PREFIX = "avant-siret"


def entreprise(**changes):
    values = {"numero_siret": SIRET, "nom_entreprise": "Agence Exemple", "nom_representant": "Jean Dupont",
              "numero_tva_entrep": "FR12345678901", "fax_entrep": "+33100000001", "email_entrep": "contact@exemple.test",
              "numero_tel1": "+33612345678", "numero_tel2": "+33698765432", "email": "gerant@exemple.test",
              "password": STRONG, "password2": STRONG, "code_postal": "75000", "adresse": "1 rue de l'Exemple",
              "cplt_adresse": "", "actived": "on"}
    return {**values, **changes}


@override_settings(PUBLIC_SIGNUP=True)
class SiretRegistrationTests(TestCase):
    def setUp(self):
        cache.clear()  # le limiteur d'inscription compte par adresse dans un cache partagé entre modules
        self.cgu = cgu_publiee()
        self.client.raise_request_exception = False
        self.url = reverse("accounts_register_entrep")

    def _register(self, **changes):
        return self.client.post(self.url, {**entreprise(**changes), **donnees_acceptation(self.cgu)})

    def _stored(self):
        return list(EntrepriseUserImmo.objects.values_list("numero_siret", flat=True))

    def test_a_valid_siret_is_stored_as_the_exact_text(self):
        self.assertEqual(self._register().status_code, 302)
        self.assertEqual(self._stored(), [SIRET])

    def test_a_leading_zero_is_kept(self):
        self.assertEqual(self._register(numero_siret=LEADING_ZERO).status_code, 302)
        self.assertEqual(self._stored(), [LEADING_ZERO])

    def test_spaces_in_the_usual_grouping_are_accepted_and_removed(self):
        for saisi in ("123 456 789 00012", "123\u00a0456\u00a0789\u00a000012", " 12345678900012 "):
            with self.subTest(saisi=saisi):
                EntrepriseUserImmo.objects.all().delete()
                User.objects.all().delete()
                self.assertEqual(self._register(numero_siret=saisi).status_code, 302)
                self.assertEqual(self._stored(), ["12345678900012"])

    def test_anything_but_fourteen_digits_is_refused(self):
        for saisi in ("1234567890123", "123456789012345", "1234567890123a", "abcdefghijklmn", "+2345678901234",
                      "1234567890123.", "1234 5678 9012 3", "", "٣٣٣٣٣٣٣٣٣٣٣٣٣٣", "1234567890123\n4"):
            with self.subTest(saisi=saisi):
                self.assertEqual(self._register(numero_siret=saisi).status_code, 200)
                self.assertFalse(EntrepriseUserImmo.objects.exists())

    def test_the_message_says_fourteen_digits_not_fifteen(self):
        page = self._register(numero_siret="123").content.decode()
        self.assertIn("14 chiffres", page)
        self.assertNotIn("15 chiffres", page)

    def test_the_same_siret_cannot_be_registered_twice_even_with_other_spacing(self):
        self.assertEqual(self._register().status_code, 302)
        for variante in (SIRET, "123 456 789 01234"):
            with self.subTest(variante=variante):
                response = self._register(numero_siret=variante, nom_entreprise="Autre", email="autre@exemple.test",
                                          numero_tel1="+33611111111", numero_tel2="+33622222222", fax_entrep="+33100000002")
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "déjà")
        self.assertEqual(len(self._stored()), 1)


class SiretConversionTests(TransactionTestCase):
    """Les SIRET déjà stockés comme entiers sont convertis en texte de 14 chiffres (zéros initiaux rétablis)."""

    before = [("accounts", "0006_auto_20221108_0716")]

    def _fixture_teardown(self):
        # Le nettoyage habituel d'un TransactionTestCase vide aussi le journal d'audit, que PostgreSQL protège : on
        # supprime donc ici seulement les lignes de ce test (tearDown).
        pass

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        User.objects.filter(username__startswith=OLD_PREFIX).delete()

    def test_integer_sirets_become_fourteen_digit_text(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        old = executor.loader.project_state(self.before).apps
        user_model = old.get_model("auth", "User")
        model = old.get_model("accounts", "EntrepriseUserImmo")
        for rang, valeur in enumerate((12345, 7, 32767)):
            user = user_model.objects.create(username=f"{OLD_PREFIX}-{rang}@agence.fr", password="!")  # noqa: S106 - marqueur Django, pas un secret
            make_old(old, model, user, numero_siret=valeur, nom_entreprise=f"E{rang}", fax_entrep=f"+3310000000{rang}",
                     numero_tel1=f"+3361000000{rang}", numero_tel2=f"+3362000000{rang}")

        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        converted = sorted(EntrepriseUserImmo.objects.values_list("numero_siret", flat=True))
        self.assertEqual(converted, ["00000000000007", "00000000012345", "00000000032767"])
