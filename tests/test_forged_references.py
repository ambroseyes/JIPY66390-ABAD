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
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_TYPE_TRAVAUX
from tests.factories import make


class ForgedReferenceCptableTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")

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
        base = {"libelle": "OD forgée", "date_op": datetime.date.today().isoformat(), "debit": "10"}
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

    def test_an_entry_with_its_own_references_and_a_valid_amount_is_created(self):
        """Témoin du test précédent : sans lui, un refus pour un autre motif (montant) passerait pour une protection."""
        data = {"libelle": "OD légitime", "date_op": datetime.date.today().isoformat(), "debit": "10",
                "compte_cptable": make(FICHE_COMPTE_COMPTABLE, self.bob).pk,
                "proprio": make(FICHE_PROPRIETAIRE_locat, self.bob).pk,
                "journal": make(FICHE_JOURNAL_COMPTABLE, self.bob).pk}
        self.assertEqual(self.client.post(reverse("add_ODCpt_comptable"), data).status_code, 302)
        self.assertTrue(OPERATION_DIVERSE.objects.filter(libelle="OD légitime").exists())

    def test_the_account_can_still_use_its_own_objects(self):
        """Témoin : la restriction ne doit pas bloquer l'usage légitime."""
        classe = make(FICHE_CLASSE_COMPTABLE, self.bob)
        response = self.client.post(reverse("add_cpt_comptable"), {
            "classe_comptable": classe.pk, "code": 4112, "designation": "Compte légitime",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable=classe).exists())


class ForgedReferenceFinanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")

    def setUp(self):
        self.client.raise_request_exception = False
        self.client.force_login(self.bob)

    def _loan_data(self, **forged):
        mine = {"proprio": make(FICHE_PROPRIETAIRE_locat, self.bob).pk}
        for name in ("capital", "interet", "frais", "assur_empr"):
            mine[f"cpt_comptable_{name}"] = make(FICHE_COMPTE_COMPTABLE, self.bob).pk
        return {"code": "PRET-F", "designation": "Prêt forgé", "montant": "1000", "date_pret": "2026-01-01",
                "taux_interet": "2", "duree_pret": "12", **mine, **forged}

    def test_loan_cannot_reference_another_accounts_objects(self):
        forged = {
            "proprio": make(FICHE_PROPRIETAIRE_locat, self.alice).pk,
            "cpt_comptable_capital": make(FICHE_COMPTE_COMPTABLE, self.alice).pk,
            "cpt_comptable_interet": make(FICHE_COMPTE_COMPTABLE, self.alice).pk,
            "cpt_comptable_frais": make(FICHE_COMPTE_COMPTABLE, self.alice).pk,
            "cpt_comptable_assur_empr": make(FICHE_COMPTE_COMPTABLE, self.alice).pk,
        }
        for field, value in forged.items():
            with self.subTest(champ=field):
                response = self.client.post(reverse("ajouter_pret_md_finance"), self._loan_data(**{field: value}))
                self.assertEqual(response.status_code, 200)
                self.assertFalse(FICHE_PRET_IMMOBILIER.objects.filter(code="PRET-F").exists())

    def test_the_account_can_still_create_a_loan_with_its_own_objects(self):
        response = self.client.post(reverse("ajouter_pret_md_finance"), self._loan_data())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(FICHE_PRET_IMMOBILIER.objects.filter(code="PRET-F").exists())

    def test_installment_cannot_be_moved_to_another_accounts_loan(self):
        mine = make(FICHE_ECHEANCE, self.bob)
        loan_alice = make(FICHE_PRET_IMMOBILIER, self.alice)
        self.client.post(
            reverse("update_echeance_immo", args=[mine.pret_immo_id, mine.pk]),
            {"pret_immo": loan_alice.pk, "numero_echeance": mine.numero_echeance, "date_echeance": "2026-02-01",
             "capital": "1", "interet": "1", "assurance": "0", "echeance": "2", "capital_restant": "9"},
        )
        mine.refresh_from_db()
        self.assertNotEqual(mine.pret_immo_id, loan_alice.pk)


class ForgedReferenceTravauxTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")

    def setUp(self):
        self.client.raise_request_exception = False
        self.client.force_login(self.bob)

    def _data(self, owner):
        return {"reference_travaux": "TRV-F", "designation": "Dossier forgé", "date_deb": "2026-01-01",
                "date_fin": "2026-02-01", "statut": "prevision", "proprietaire": owner.pk,
                "type_travaux": make(FICHE_TYPE_TRAVAUX, self.bob).pk}

    def test_dossier_cannot_reference_another_accounts_owner(self):
        response = self.client.post(reverse("add_dossier_travaux"),
                                    self._data(make(FICHE_PROPRIETAIRE_locat, self.alice)))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(FICHE_DOSSIER_TRAVAUX.objects.filter(reference_travaux="TRV-F").exists())

    def test_the_account_can_still_use_its_own_owner(self):
        response = self.client.post(reverse("add_dossier_travaux"),
                                    self._data(make(FICHE_PROPRIETAIRE_locat, self.bob)))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(FICHE_DOSSIER_TRAVAUX.objects.filter(reference_travaux="TRV-F").exists())
