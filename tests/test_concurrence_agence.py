"""D-QA-2 : le verrou d'agence sérialise VRAIMENT deux appels simultanés (invitations à la limite du plan, ouvertures de périodes qui se chevauchent).

Sous SQLite les écritures sont déjà sérialisées : ces tests ne prouvent la concurrence que sur PostgreSQL (CI, ou le kit local).
Sans le verrou, les deux appels voient « une place libre » / « aucune période » en même temps et réussissent tous les deux.
"""
import datetime
import threading
import unittest
import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import connection, connections
from django.test import TransactionTestCase

from abonnements.models import Abonnement, Plan, QuotaPlan
from core.invitations import inviter
from core.models import Membre, Organisation, Role
from core.politiques import InvitationRefuseeError
from md_cptable.grand_livre import EcritureRefuseeError, ouvrir_periode
from md_cptable.models import PeriodeComptable

DELAI_MAXIMAL = 30


def lancer_ensemble(actions):
    """Exécute chaque action dans son fil, en départ simultané ; renvoie pour chacune sa valeur ou l'exception levée."""
    depart = threading.Barrier(len(actions), timeout=DELAI_MAXIMAL)
    resultats = [None] * len(actions)

    def executer(i, action):
        try:
            depart.wait()
            resultats[i] = action()
        except Exception as erreur:  # noqa: BLE001 - on veut VOIR toute panne d'un fil, pas la perdre
            resultats[i] = erreur
        finally:
            connections.close_all()

    fils = [threading.Thread(target=executer, args=(i, a)) for i, a in enumerate(actions)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(DELAI_MAXIMAL)
    return resultats, any(fil.is_alive() for fil in fils)


@unittest.skipUnless(connection.vendor == "postgresql", "la concurrence réelle ne se prouve que sur PostgreSQL")
class VerrouDAgenceConcurrenceTests(TransactionTestCase):
    def _fixture_teardown(self):
        pass      # le nettoyage global viderait aussi le journal d'audit protégé : on supprime seulement les lignes du test

    def setUp(self):
        marque = uuid.uuid4().hex[:8]
        self.agence = Organisation.objects.create(nom=f"Agence {marque}")
        self.gerant = User.objects.create_user(f"gerant-{marque}", f"gerant-{marque}@x.fr")
        Membre.objects.filter(user=self.gerant).update(organisation=self.agence, role=Role.GERANT)
        self.plan = Plan.objects.create(code=f"plan-{marque}", nom="Plan", prix_mensuel=Decimal("10.00"), essai_jours=14)
        QuotaPlan.objects.create(plan=self.plan, ressource="utilisateurs", limite=2)     # gérant + une place
        Abonnement.objects.create(organisation=self.agence, plan=self.plan, statut=Abonnement.ACTIF, debut=datetime.date(2026, 12, 1))   # sans événement : ils sont immuables

    def tearDown(self):
        PeriodeComptable.objects.filter(user=self.gerant).delete()
        Abonnement.objects.filter(organisation=self.agence).delete()
        self.agence.delete()
        User.objects.filter(pk=self.gerant.pk).delete()
        self.plan.delete()

    def test_two_simultaneous_invitations_for_the_last_seat_let_exactly_one_through(self):
        marque = uuid.uuid4().hex[:8]
        actions = [lambda i=i: inviter(organisation=self.agence, email=f"i{i}-{marque}@x.fr", role="collaborateur", invite_par=self.gerant)
                   for i in range(2)]
        resultats, bloque = lancer_ensemble(actions)
        self.assertFalse(bloque, "un appel ne s'est jamais terminé (verrou bloqué ?)")
        refus = [r for r in resultats if isinstance(r, InvitationRefuseeError)]
        autres_erreurs = [r for r in resultats if isinstance(r, Exception) and not isinstance(r, InvitationRefuseeError)]
        self.assertEqual(autres_erreurs, [])
        self.assertEqual(len(refus), 1, resultats)

    def test_two_simultaneous_overlapping_periods_create_exactly_one(self):
        actions = [lambda: ouvrir_periode(self.gerant, datetime.date(2031, 1, 1), datetime.date(2031, 12, 31)) for _ in range(2)]
        resultats, bloque = lancer_ensemble(actions)
        self.assertFalse(bloque, "un appel ne s'est jamais terminé (verrou bloqué ?)")
        refus = [r for r in resultats if isinstance(r, EcritureRefuseeError)]
        autres_erreurs = [r for r in resultats if isinstance(r, Exception) and not isinstance(r, EcritureRefuseeError)]
        self.assertEqual(autres_erreurs, [])
        self.assertEqual(len(refus), 1, resultats)
