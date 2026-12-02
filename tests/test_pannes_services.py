"""Pannes de base de données sur les services du grand livre et des abonnements : une erreur MÉTIER lisible, journalisée, sans détail technique.

Un futur écran n'aura qu'une erreur à afficher. Les violations de contrainte (`IntegrityError`) ne sont PAS traduites : ce sont des défauts de logique ou des
courses, jamais « réessayez dans un instant ». Les fautes sont injectées (aucune vraie panne PostgreSQL n'est simulée : dette D-QA-2).
"""
import datetime
from decimal import Decimal
from unittest import mock

from django.db import DatabaseError, IntegrityError

from abonnements.models import Abonnement, AbonnementRefuseError, Plan
from abonnements.services import acces, changer_statut, souscrire_essai, verifier_quota
from core.models import Role
from md_cptable.grand_livre import (EcritureRefuseeError, balance, cloturer_periode, detail_du_compte, extourner, ouvrir_periode,
                                    passer_ecriture)
from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, LigneEcriture
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour, membre

PANNE = DatabaseError("panne-secrete-hote-db")
D = Decimal


class PannesDuGrandLivreTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.gerant = membre("gerant", self.agence, Role.GERANT)
        classe = make(FICHE_CLASSE_COMPTABLE, self.moi)
        self.banque = make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=classe)
        self.produit = make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=classe)
        self.journal = make(FICHE_JOURNAL_COMPTABLE, self.moi)
        self.periode = ouvrir_periode(self.moi, jour(1, 1), jour(12, 31))
        self.lignes = [(self.banque, D("5"), D("0")), (self.produit, D("0"), D("5"))]

    def verifier(self, appel, patch):
        with patch, self.assertLogs("md_cptable.grand_livre", level="ERROR"):
            with self.assertRaises(EcritureRefuseeError) as contexte:
                appel()
        message = str(contexte.exception)
        self.assertIn("réessayez", message)
        self.assertNotIn("panne-secrete", message)

    def test_every_write_service_turns_a_database_failure_into_a_readable_domain_error(self):
        ecriture = passer_ecriture(self.moi, self.journal, jour(6, 1), "x", self.lignes)
        panne = mock.patch("md_cptable.grand_livre.utilisateurs_du_perimetre", side_effect=PANNE)
        cas = {
            "ouvrir_periode": lambda: ouvrir_periode(self.moi, jour(1, 1, 2030), jour(12, 31, 2030)),
            "passer_ecriture": lambda: passer_ecriture(self.moi, self.journal, jour(6, 2), "y", self.lignes),
            "extourner": lambda: extourner(self.moi, ecriture.pk, jour(6, 3), "erreur"),
            "cloturer_periode": lambda: cloturer_periode(self.gerant, self.periode.pk),
        }
        for nom, appel in cas.items():
            with self.subTest(nom):
                self.verifier(appel, panne)

    def test_the_read_services_do_the_same(self):
        panne = mock.patch.object(LigneEcriture.objects, "filter", side_effect=PANNE)
        self.verifier(lambda: balance([self.moi], jour(1, 1), jour(12, 31)), panne)
        self.verifier(lambda: detail_du_compte([self.moi], self.banque, jour(1, 1), jour(12, 31)), panne)

    def test_a_failed_write_leaves_nothing_behind(self):
        with mock.patch("md_cptable.grand_livre._enregistrer", side_effect=PANNE), self.assertLogs("md_cptable.grand_livre", level="ERROR"):
            with self.assertRaises(EcritureRefuseeError):
                passer_ecriture(self.moi, self.journal, jour(6, 1), "x", self.lignes)
        self.assertEqual(LigneEcriture.objects.count(), 0)

    def test_a_constraint_violation_is_not_disguised_as_a_temporary_outage(self):
        with mock.patch("md_cptable.grand_livre._enregistrer", side_effect=IntegrityError("contrainte")):
            with self.assertRaises(IntegrityError):
                passer_ecriture(self.moi, self.journal, jour(6, 1), "x", self.lignes)

    def test_a_business_refusal_is_unchanged_by_the_translation(self):
        with self.assertRaisesMessage(EcritureRefuseeError, "équilibr"):
            passer_ecriture(self.moi, self.journal, jour(6, 1), "x", [(self.banque, D("5"), D("0")), (self.produit, D("0"), D("4"))])


class PannesDesAbonnementsTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User
        self.exploitant = User.objects.create_superuser("exploitant", "ops@x.fr", "x")
        self.plan = Plan.objects.create(code="pro", nom="Pro", prix_mensuel=D("10"), essai_jours=14)

    def verifier(self, appel, patch):
        with patch, self.assertLogs("abonnements.services", level="ERROR"):
            with self.assertRaises(AbonnementRefuseError) as contexte:
                appel()
        self.assertIn("réessayez", str(contexte.exception))
        self.assertNotIn("panne-secrete", str(contexte.exception))

    def test_every_service_turns_a_database_failure_into_a_readable_domain_error(self):
        abonnement = souscrire_essai(self.agence, self.plan, datetime.date(2026, 12, 1))
        verrou = mock.patch.object(Abonnement.objects, "select_for_update", side_effect=PANNE)
        lecture = mock.patch("abonnements.services._abonnement", side_effect=PANNE)
        self.verifier(lambda: souscrire_essai(self.autre_agence, self.plan, datetime.date(2026, 12, 1)), verrou)
        self.verifier(lambda: changer_statut(abonnement.pk, Abonnement.ACTIF, self.exploitant, "payé"), verrou)
        self.verifier(lambda: verifier_quota(self.agence, "utilisateurs"), lecture)
        self.verifier(lambda: acces(self.agence, datetime.date(2026, 12, 1)), lecture)
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, Abonnement.ESSAI)
