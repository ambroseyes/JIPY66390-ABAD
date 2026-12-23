"""SEC-14 : concurrence réelle sur PostgreSQL (verrous de ligne). Sous SQLite le verrou n'existe pas : ces tests s'ignorent et ne prouvent RIEN là-bas.

Trois courses : double clic sur un règlement (même clé), même notification de paiement reçue en parallèle, numérotation d'écritures du même journal.
Les données sont validées (TransactionTestCase) pour que les connexions des fils les voient ; chaque fil ferme sa connexion.
"""
import datetime
import threading
import uuid
from decimal import Decimal

from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone

from abonnements.models import Abonnement, EvenementAbonnement, PaiementRecu, Plan
from abonnements.paiement import NotificationPaiement, confirmer_paiement
from core.models import Organisation, Role
from md_cptable.grand_livre import ouvrir_periode, passer_ecriture
from md_cptable.models import (EcritureComptable, FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, LigneEcriture,
                               PeriodeComptable)
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, MouvementLoyer
from md_locative.reglements import enregistrer_reglement
from tests.factories import make
from tests.support_graphe import membre
from tests.support_nettoyage import supprimer_brut

FILS = 6
AUJOURDHUI = datetime.date(2026, 12, 15)


def courir(nombre, travail):
    """Lance `nombre` fils derrière une barrière (départ simultané) ; renvoie (résultats, exceptions)."""
    depart = threading.Barrier(nombre, timeout=30)
    resultats, exceptions = [], []

    def fil(rang):
        try:
            depart.wait()
            resultats.append(travail(rang))
        except Exception as erreur:  # noqa: BLE001 - toute panne de fil doit être vue par le test
            exceptions.append(erreur)
        finally:
            connection.close()

    fils = [threading.Thread(target=fil, args=(i,)) for i in range(nombre)]
    [f.start() for f in fils]
    [f.join(60) for f in fils]
    return resultats, exceptions


class BaseConcurrence(TransactionTestCase):
    def _fixture_teardown(self):
        pass      # le TRUNCATE habituel échouerait sur le journal d'audit en ajout seul

    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("verrous de ligne : PostgreSQL uniquement")
        self.agence = Organisation.objects.create(nom=f"Conc {uuid.uuid4().hex[:8]}")
        self.gerant = membre(f"cf-{uuid.uuid4().hex[:8]}", self.agence, Role.GERANT)


class ReglementDoubleClicTests(BaseConcurrence):
    def tearDown(self):
        if getattr(self, "agence", None) is not None:
            supprimer_brut(MouvementLoyer.objects.filter(organisation=self.agence), EcheanceLoyer.objects.filter(organisation=self.agence),
                           FICHE_CONTRAT_BAIL_locat.objects.filter(organisation=self.agence))

    def test_the_same_key_sent_in_parallel_records_one_payment_and_never_fails(self):
        bail = make(FICHE_CONTRAT_BAIL_locat, self.gerant, adresse_du_bien="1 rue Test")
        echeance = make(EcheanceLoyer, self.gerant, bail=bail, numero=1, montant=Decimal("100.00"), montant_regle=Decimal("0.00"),
                        date_echeance=datetime.date(2026, 1, 1))
        resultats, exceptions = courir(FILS, lambda i: enregistrer_reglement(
            echeance.pk, Decimal("60.00"), datetime.date(2026, 12, 10), "clic", self.gerant, AUJOURDHUI))
        echeance.refresh_from_db()
        self.assertEqual(exceptions, [])
        self.assertEqual(sorted(r.rejoue for r in resultats), [False] + [True] * (FILS - 1))
        self.assertEqual((MouvementLoyer.objects.filter(echeance=echeance).count(), echeance.montant_regle), (1, Decimal("60.00")))


class NotificationEnParalleleTests(BaseConcurrence):
    def tearDown(self):
        if getattr(self, "agence", None) is not None:
            supprimer_brut(EvenementAbonnement.objects.filter(abonnement__organisation=self.agence),
                           PaiementRecu.objects.filter(abonnement__organisation=self.agence),
                           Abonnement.objects.filter(organisation=self.agence), Plan.objects.filter(code=self.code_plan))

    def test_the_same_notification_received_in_parallel_activates_and_records_once(self):
        self.code_plan = f"p{uuid.uuid4().hex[:8]}"
        plan = Plan.objects.create(code=self.code_plan, nom="P", prix_mensuel=Decimal("49.90"))
        abonnement = Abonnement.objects.create(organisation=self.agence, plan=plan, statut=Abonnement.ESSAI, debut=timezone.localdate())
        notification = NotificationPaiement("evt_conc", abonnement.pk, Decimal("49.90"), "EUR")
        _, exceptions = courir(FILS, lambda i: confirmer_paiement(notification, "signe"))
        abonnement.refresh_from_db()
        self.assertEqual(exceptions, [])
        self.assertEqual((PaiementRecu.objects.filter(abonnement=abonnement).count(), EvenementAbonnement.objects.filter(abonnement=abonnement).count(),
                          abonnement.statut), (1, 1, Abonnement.ACTIF))


class NumerotationEcrituresTests(BaseConcurrence):
    def tearDown(self):
        if getattr(self, "agence", None) is not None:
            supprimer_brut(LigneEcriture.objects.filter(ecriture__journal=self.journal), EcritureComptable.objects.filter(journal=self.journal),
                           PeriodeComptable.objects.filter(user=self.gerant), FICHE_JOURNAL_COMPTABLE.objects.filter(pk=self.journal.pk),
                           FICHE_COMPTE_COMPTABLE.objects.filter(classe_comptable=self.classe), FICHE_CLASSE_COMPTABLE.objects.filter(pk=self.classe.pk))

    def test_parallel_entries_in_one_journal_get_distinct_consecutive_numbers_without_duplicates(self):
        self.classe = make(FICHE_CLASSE_COMPTABLE, self.gerant)
        banque = make(FICHE_COMPTE_COMPTABLE, self.gerant, classe_comptable=self.classe, code=512, designation="Banque")
        loyers = make(FICHE_COMPTE_COMPTABLE, self.gerant, classe_comptable=self.classe, code=706, designation="Loyers")
        self.journal = make(FICHE_JOURNAL_COMPTABLE, self.gerant)
        ouvrir_periode(self.gerant, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))
        _, exceptions = courir(FILS, lambda i: passer_ecriture(
            self.gerant, self.journal, datetime.date(2026, 6, 1), f"Loyer {i}",
            [(banque, Decimal("10.00"), Decimal("0")), (loyers, Decimal("0"), Decimal("10.00"))], cle_idempotence=f"cle-{i}"))
        numeros = sorted(EcritureComptable.objects.filter(journal=self.journal).values_list("numero", flat=True))
        self.assertEqual(exceptions, [])
        self.assertEqual(numeros, list(range(1, FILS + 1)))
