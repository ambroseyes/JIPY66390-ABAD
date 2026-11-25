"""B2-D : les téléphones de l'extranet sont du texte au format international (+33612345678), pas un entier.

Avant : entier positif. Le zéro initial était perdu (0612345678 devenait 612345678) et un numéro de plus de 10 chiffres
débordait sur PostgreSQL (erreur 500). Décisions du responsable : format international ; un numéro français de 9 chiffres
(zéro perdu) est converti en +33 ; tout autre numéro douteux est signalé pour ressaisie, jamais deviné.
"""
import logging

from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from md_extranet.models import FICHE_EXTRANET
from md_extranet.telephone import normaliser_telephone
from tests.factories import make_old

CANONICAL = "+33612345678"
ACCEPTED = {
    "international": ("+33612345678", CANONICAL),
    "international espacé": ("+33 6 12 34 56 78", CANONICAL),
    "national": ("06 12 34 56 78", CANONICAL),
    "national pointé": ("06.12.34.56.78", CANONICAL),
    "national tiret": ("06-12-34-56-78", CANONICAL),
    "national collé": ("0612345678", CANONICAL),
    "préfixe 00": ("0033612345678", CANONICAL),
    "espaces insécables": ("06\u00a012\u00a034\u202f56\u00a078", CANONICAL),
    "autre pays": ("+44 20 7946 0958", "+442079460958"),
    "plus court": ("+3312345678", "+3312345678"),
    "plus long": ("+123456789012345", "+123456789012345"),
}
REFUSED = {
    "texte": "abc",
    "trop court": "123",
    "zéro perdu": "612345678",
    "indicatif commençant par 0": "+0612345678",
    "plus de 15 chiffres": "+1234567890123456",
    "national trop long": "06123456789",
    "national trop court": "061234567",
    "avec (0)": "+33 (0)6 12 34 56 78",
    "lettres": "+3361234567a",
    "deux plus": "++33612345678",
    "plus au milieu": "33+612345678",
    "chiffres d'une autre écriture": "+٣٣٦١٢٣٤٥٦٧٨",
    "vide": "",
}
BASE = {"nom_enseigne": "Cabinet A", "adresse": "1 rue X", "code_postal": "75000", "ville": "Paris", "pays": "France",
        "email": "cabinet@exemple.test"}


class NormalisationTests(TestCase):
    def test_accepted_forms_give_the_canonical_text(self):
        for nom, (saisi, attendu) in ACCEPTED.items():
            with self.subTest(cas=nom):
                self.assertEqual(normaliser_telephone(saisi), attendu)

    def test_refused_forms_raise(self):
        from django.core.exceptions import ValidationError
        for nom, saisi in REFUSED.items():
            if saisi == "":
                continue  # le vide se traite au niveau du champ (obligatoire ou facultatif)
            with self.subTest(cas=nom), self.assertRaises(ValidationError):
                normaliser_telephone(saisi)


class ExtranetPhoneFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def setUp(self):
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False

    def _create(self, nom="Cabinet A", email="cabinet@exemple.test", **phones):
        return self.client.post(reverse("add_extranet"), {**BASE, "nom_enseigne": nom, "email": email, **phones})

    def test_each_accepted_form_is_stored_canonical(self):
        for nom, (saisi, attendu) in ACCEPTED.items():
            with self.subTest(cas=nom):
                FICHE_EXTRANET.objects.all().delete()
                self.assertEqual(self._create(tel=saisi, portable=saisi).status_code, 302)
                fiche = FICHE_EXTRANET.objects.get()
                self.assertEqual((fiche.tel, fiche.portable), (attendu, attendu))

    def test_each_refused_form_is_a_form_error_on_both_fields(self):
        for nom, saisi in REFUSED.items():
            for champ in ("tel", "portable"):
                if saisi == "" and champ == "portable":
                    continue  # le portable est facultatif
                with self.subTest(cas=nom, champ=champ):
                    donnees = {"tel": CANONICAL, champ: saisi}
                    self.assertEqual(self._create(**donnees).status_code, 200)
                    self.assertFalse(FICHE_EXTRANET.objects.exists())

    def test_the_error_explains_the_expected_format(self):
        page = self._create(tel="abc").content.decode()
        self.assertIn("+33612345678", page)

    def test_the_mobile_is_optional_and_stored_as_null_not_empty_text(self):
        self.assertEqual(self._create(tel=CANONICAL).status_code, 302)
        self.assertIsNone(FICHE_EXTRANET.objects.get().portable)

    def test_two_cards_without_a_mobile_do_not_collide(self):
        self.assertEqual(self._create(tel="+33611111111").status_code, 302)
        self.assertEqual(self._create(nom="Cabinet B", email="b@exemple.test", tel="+33622222222").status_code, 302)
        self.assertEqual(FICHE_EXTRANET.objects.count(), 2)

    def test_the_same_number_in_another_form_is_a_duplicate(self):
        self.assertEqual(self._create(tel=CANONICAL).status_code, 302)
        response = self._create(nom="Cabinet B", email="b@exemple.test", tel="06 12 34 56 78")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "déjà")
        self.assertEqual(FICHE_EXTRANET.objects.count(), 1)

    def test_a_very_long_number_is_a_form_error_not_a_500(self):
        self.assertEqual(self._create(tel="+" + "9" * 40).status_code, 200)
        self.assertFalse(FICHE_EXTRANET.objects.exists())

    def test_editing_keeps_the_same_rules(self):
        self._create(tel=CANONICAL)
        fiche = FICHE_EXTRANET.objects.get()
        url = reverse("update_extranet", args=[fiche.pk])
        self.assertEqual(self.client.post(url, {**BASE, "tel": "abc"}).status_code, 200)
        fiche.refresh_from_db()
        self.assertEqual(fiche.tel, CANONICAL)
        self.assertEqual(self.client.post(url, {**BASE, "tel": "07 11 22 33 44"}).status_code, 302)
        fiche.refresh_from_db()
        self.assertEqual(fiche.tel, "+33711223344")


class PhoneConversionTests(TransactionTestCase):
    """Les entiers déjà stockés : 9 chiffres = zéro perdu d'un numéro français ; le reste est signalé, jamais deviné."""

    before = [("md_extranet", "0002_unicite_par_compte")]
    PREFIX = "avant-tel"

    def _fixture_teardown(self):
        # Le nettoyage habituel d'un TransactionTestCase vide aussi le journal d'audit, que PostgreSQL protège : on
        # supprime donc ici seulement les lignes de ce test (tearDown).
        pass

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        User.objects.filter(username__startswith=self.PREFIX).delete()

    def test_nine_digit_integers_become_french_international_and_others_are_flagged(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        old = executor.loader.project_state(self.before).apps
        user = old.get_model("auth", "User").objects.create(username=f"{self.PREFIX}@agence.fr", password="!")  # noqa: S106 - marqueur Django, pas un secret
        model = old.get_model("md_extranet", "FICHE_EXTRANET")
        for rang, (tel, portable) in enumerate(((612345678, None), (1234567, 698765432), (1234567890, 33612))):
            make_old(old, model, user, nom_enseigne=f"E{rang}", tel=tel, portable=portable, email=f"e{rang}@exemple.test")

        executor = MigrationExecutor(connection)
        with self.assertLogs("md_extranet.migrations", level=logging.WARNING) as journal:
            executor.migrate(executor.loader.graph.leaf_nodes())
        rows = {f.nom_enseigne: (f.tel, f.portable) for f in FICHE_EXTRANET.objects.all()}
        self.assertEqual(rows["E0"], ("+33612345678", None))
        self.assertEqual(rows["E1"], ("1234567", "+33698765432"))
        self.assertEqual(rows["E2"], ("1234567890", "33612"))
        texte = "\n".join(journal.output)
        self.assertNotIn("1234567", texte)           # jamais un numéro de téléphone dans les journaux
        self.assertNotIn("1234567890", texte)
        self.assertIn("2 fiche(s)", texte)           # exactement deux fiches à ressaisir (E1 et E2)
