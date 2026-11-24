"""Les unicités sont propres à chaque compte (R1.8, audit S4).

Avant : `unique=True` global. Un compte ne pouvait pas utiliser un code, une désignation ou un e-mail
déjà pris par un autre compte (blocage fonctionnel, et fuite : « Code déjà utilisé » révèle l'existence
de la valeur chez un autre client).
"""
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, FICHE_TYPE_COMPTABILITE
from md_extranet.models import FICHE_EXTRANET
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make

# (modèle, champ, valeur d'essai)
PER_ACCOUNT = [
    (FICHE_CLASSE_COMPTABLE, "designation", "Classe commune"),
    (FICHE_TYPE_COMPTABILITE, "designation", "Type commun"),
    (FICHE_JOURNAL_COMPTABLE, "code", 777),
    (FICHE_JOURNAL_COMPTABLE, "designation", "Journal commun"),
    (FICHE_PRET_IMMOBILIER, "code", "PRET-COMMUN"),
    (FICHE_PRET_IMMOBILIER, "designation", "Prêt commun"),
    (FICHE_DOSSIER_TRAVAUX, "reference_travaux", "REF-COMMUNE"),
    (FICHE_DOSSIER_TRAVAUX, "designation", "Dossier commun"),
    (FICHE_EXTRANET, "nom_enseigne", "Enseigne commune"),
    (FICHE_EXTRANET, "tel", 123456789),
    (FICHE_EXTRANET, "portable", 987654321),
    (FICHE_EXTRANET, "email", "contact@commun.fr"),
    (FICHE_EXTRANET, "site_web", "https://commun.example"),
]


class DatabaseLevelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")

    def test_two_accounts_can_use_the_same_value(self):
        for model, field, value in PER_ACCOUNT:
            with self.subTest(model=model.__name__, champ=field):
                a, b = make(model, self.alice), make(model, self.bob)
                model.objects.filter(pk=a.pk).update(**{field: value})
                model.objects.filter(pk=b.pk).update(**{field: value})  # IntegrityError tant que l'unicité est globale

    def test_one_account_cannot_use_the_same_value_twice(self):
        for model, field, value in PER_ACCOUNT:
            with self.subTest(model=model.__name__, champ=field):
                a, b = make(model, self.alice), make(model, self.alice)
                model.objects.filter(pk=a.pk).update(**{field: value})
                with self.assertRaises(IntegrityError), transaction.atomic():
                    model.objects.filter(pk=b.pk).update(**{field: value})


class FormLevelTests(TestCase):
    """Un doublon dans le même compte est refusé avec un message, jamais par une erreur 500."""

    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")

    def setUp(self):
        self.client.raise_request_exception = False

    def _post_class(self, user, designation):
        self.client.force_login(user)
        return self.client.post(reverse("add_classe_comptable"), {"designation": designation})

    def test_duplicate_in_the_same_account_is_refused_with_a_message(self):
        self.assertEqual(self._post_class(self.alice, "Classe 4").status_code, 302)
        response = self._post_class(self.alice, "Classe 4")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FICHE_CLASSE_COMPTABLE.objects.filter(user=self.alice, designation="Classe 4").count(), 1)

    def test_same_value_in_another_account_is_accepted(self):
        self._post_class(self.alice, "Classe 4")
        self.assertEqual(self._post_class(self.bob, "Classe 4").status_code, 302)
        self.assertEqual(FICHE_CLASSE_COMPTABLE.objects.filter(designation="Classe 4").count(), 2)

    def test_editing_an_object_keeps_its_own_value(self):
        self._post_class(self.alice, "Classe 4")
        classe = FICHE_CLASSE_COMPTABLE.objects.get(user=self.alice)
        response = self.client.post(reverse("update_classe_comptable", args=[classe.pk]), {"designation": "Classe 4"})
        self.assertEqual(response.status_code, 302)
