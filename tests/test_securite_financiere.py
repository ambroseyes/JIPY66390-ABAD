"""SEC-14 : le serveur recalcule ce qui se déduit, les contraintes de base refusent le négatif, et une valeur du navigateur ne remplace pas un calcul.

Chaque test échoue d'abord (RED) sur le défaut qu'il décrit, puis passe après la correction ; les assertions restent exactes (valeur attendue, pas « ne plante pas »).
"""
import datetime
import decimal

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from abonnements.formule import evaluer
from abonnements.models import Abonnement, ChangementFormule
from abonnements.services import date_du_jour
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_locative.models import FICHE_CONTRAT_BAIL_locat
from tests.factories import make
from tests.test_changement_formule import Base

D = decimal.Decimal


def echeance_postee(**changes):
    return {"numero_echeance": "1", "date_echeance": "2026-02-01", "capital": "700", "interet": "300", "assurance": "25.50",
            "echeance": "1025.5", "capital_restant": "9300", **changes}


class TotalDEcheanceDePretTests(TestCase):
    """FIN-01 : le total d'une échéance de prêt est capital + intérêts + assurance, calculé côté serveur."""

    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice-fin", "alice-fin@agence-a.fr")
        cls.pret = make(FICHE_PRET_IMMOBILIER, cls.alice)

    def setUp(self):
        self.client.force_login(self.alice)

    def test_a_forged_total_in_the_post_is_replaced_by_the_computed_sum(self):
        reponse = self.client.post(reverse("ajouter_echeance", args=[self.pret.pk]), echeance_postee(echeance="1"))
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(FICHE_ECHEANCE.objects.get(pret_immo=self.pret).echeance, D("1025.500"))

    def test_an_omitted_total_is_computed_by_the_server(self):
        donnees = echeance_postee()
        del donnees["echeance"]
        self.assertEqual(self.client.post(reverse("ajouter_echeance", args=[self.pret.pk]), donnees).status_code, 302)
        self.assertEqual(FICHE_ECHEANCE.objects.get(pret_immo=self.pret).echeance, D("1025.500"))

    def test_editing_cannot_forge_the_total_either(self):
        self.client.post(reverse("ajouter_echeance", args=[self.pret.pk]), echeance_postee())
        saisie = FICHE_ECHEANCE.objects.get(pret_immo=self.pret)
        url = reverse("update_echeance_immo", args=[self.pret.pk, saisie.pk])
        reponse = self.client.post(url, {**echeance_postee(echeance="0.01", interet="310"), "pret_immo": self.pret.pk})
        self.assertEqual(reponse.status_code, 302)
        saisie.refresh_from_db()
        self.assertEqual(saisie.echeance, D("1035.500"))

    def test_a_sum_too_large_for_the_column_is_a_form_error_not_a_500(self):
        reponse = self.client.post(reverse("ajouter_echeance", args=[self.pret.pk]),
                                   echeance_postee(capital="9999999.999", interet="9999999.999", assurance="9999999.999", echeance="1"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(FICHE_ECHEANCE.objects.count(), 0)


class ContraintesDeBailTests(TestCase):
    """FIN-02 : charges et dépôt de garantie négatifs refusés par la base, comme le loyer (aucun chemin d'écriture ne contourne le formulaire)."""

    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice-bail", "alice-bail@agence-a.fr")

    def test_negative_charges_or_deposit_are_refused_by_the_database(self):
        for champ in ("charges_mensuelles", "depot_garantie", "loyer_mensuel"):
            with self.subTest(champ=champ), self.assertRaises(IntegrityError), transaction.atomic():
                make(FICHE_CONTRAT_BAIL_locat, self.alice, **{champ: D("-0.01")})

    def test_zero_remains_valid(self):
        bail = make(FICHE_CONTRAT_BAIL_locat, self.alice, loyer_mensuel=D("0"), charges_mensuelles=D("0"), depot_garantie=D("0"))
        self.assertEqual(bail.depot_garantie, 0)


class PrixDeModuleTests(TestCase):
    """FIN-03 : le prix d'un module (catalogue) ne peut pas être négatif."""

    def test_a_negative_module_price_is_refused_by_the_database(self):
        from accounts.models import Module
        with self.assertRaises(IntegrityError), transaction.atomic():
            Module.objects.create(name_module="neg", slug="neg", prix=D("-1.00"))


class ChangementDeFormuleSansPrixClientTests(Base):
    """Un prix, des frais, un statut ou un total envoyés par le navigateur n'ont aucun effet sur un changement de formule (frais calculés par le serveur)."""

    def test_forged_price_fee_status_and_total_fields_are_ignored(self):
        self.abonner(self.pro)
        attendu = evaluer(self.agence, self.equipe, date_du_jour()).frais
        self.assertGreater(attendu, 0)
        self.client.force_login(self.gerant)
        reponse = self.client.post(reverse("offre_changer"), {"cible": "equipe", "cle": "k-forge", "confirmer": "1", "frais": "0", "prix": "0",
                                                              "prix_mensuel": "0", "montant": "0", "total": "0", "remise": "100", "statut": "suspendu",
                                                              "reglement": "sans_frais"})
        self.assertEqual(reponse.status_code, 302)
        changement = ChangementFormule.objects.get()
        self.assertEqual((changement.frais, changement.reglement), (attendu, ChangementFormule.A_REGLER))
        self.assertEqual(Abonnement.objects.get().statut, Abonnement.ACTIF)
