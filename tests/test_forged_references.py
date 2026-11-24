"""Un formulaire n'accepte que des objets du compte connecté dans ses champs de relation.

Régression de SEC-02 (docs/audit/03_SECURITY_AUDIT.md) : les listes déroulantes proposaient, et le serveur
acceptait, les objets de tous les comptes. Un identifiant forgé dans le POST rattachait donc une donnée
à l'objet d'un autre compte (et révélait son libellé dans la liste).
"""
import datetime

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               OPERATION_DIVERSE)
from md_locative.models import FICHE_PROPRIETAIRE_locat
from tests.factories import make


class ForgedReferenceCptableTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr", "Alice-2026-pass!")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr", "Bob-2026-pass!")

    def setUp(self):
        self.client.raise_request_exception = False
        self.client.force_login(self.bob)

    def test_compte_cannot_be_attached_to_another_accounts_class(self):
        classe_alice = make(FICHE_CLASSE_COMPTABLE, self.alice)
        response = self.client.post(reverse("add_cpt_comptable"), {
            "classe_comptable": classe_alice.pk, "code": 4111, "designation": "Compte forgé",
        })
        self.assertEqual(response.status_code, 200, "le formulaire devait être refusé et réaffiché")
        self.assertFalse(FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable=classe_alice).exists())

    def test_compte_form_does_not_offer_another_accounts_classes(self):
        classe_alice = make(FICHE_CLASSE_COMPTABLE, self.alice)
        response = self.client.get(reverse("add_cpt_comptable"))
        self.assertNotContains(response, classe_alice.designation)

    def test_compte_update_cannot_move_it_to_another_accounts_class(self):
        mine = make(FICHE_COMPTE_COMPTABLE, self.bob)
        classe_alice = make(FICHE_CLASSE_COMPTABLE, self.alice)
        self.client.post(reverse("update_cpt_comptable", args=[mine.pk]), {
            "classe_comptable": classe_alice.pk, "code": mine.code, "designation": mine.designation,
        })
        mine.refresh_from_db()
        self.assertNotEqual(mine.classe_comptable_id, classe_alice.pk)

    def test_operation_cannot_reference_another_accounts_objects(self):
        compte_alice = make(FICHE_COMPTE_COMPTABLE, self.alice)
        journal_alice = make(FICHE_JOURNAL_COMPTABLE, self.alice)
        proprio_alice = make(FICHE_PROPRIETAIRE_locat, self.alice)
        base = {"libelle": "OD forgée", "date_op": datetime.date.today().isoformat()}
        mine = {
            "compte_cptable": make(FICHE_COMPTE_COMPTABLE, self.bob).pk,
            "proprio": make(FICHE_PROPRIETAIRE_locat, self.bob).pk,
            "journal": make(FICHE_JOURNAL_COMPTABLE, self.bob).pk,
        }
        forged = {"compte_cptable": compte_alice.pk, "proprio": proprio_alice.pk, "journal": journal_alice.pk}
        for field, value in forged.items():
            with self.subTest(champ=field):
                data = {**base, **mine, field: value}
                response = self.client.post(reverse("add_ODCpt_comptable"), data)
                self.assertEqual(response.status_code, 200)
                self.assertFalse(OPERATION_DIVERSE.objects.filter(libelle="OD forgée").exists())

    def test_the_account_can_still_use_its_own_objects(self):
        """Témoin : la restriction ne doit pas bloquer l'usage légitime."""
        classe = make(FICHE_CLASSE_COMPTABLE, self.bob)
        response = self.client.post(reverse("add_cpt_comptable"), {
            "classe_comptable": classe.pk, "code": 4112, "designation": "Compte légitime",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable=classe).exists())
