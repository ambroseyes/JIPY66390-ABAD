"""Compatibilité des comptes existants : la reprise ne fusionne rien, préserve les identifiants, les adhésions, les abonnements et les historiques immuables."""
import datetime
import secrets
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.test import TestCase

from abonnements.models import (
    Abonnement,
    AbonnementRefuseError,
    EvenementAbonnement,
    Plan,
)
from abonnements.services import changer_statut, souscrire_essai
from core import members
from core.models import Membre, Organisation, Role
from core.services import reprise_des_comptes

User = get_user_model()


def _ancien_compte(username, email=""):
    """Compte tel qu'il existait avant les agences : aucune adhésion."""
    user = User(username=username, email=email)
    user.set_password(secrets.token_urlsafe(12))
    user.sans_agence_automatique = True
    user.save()
    return user


class JeuRepresentatif(TestCase):
    def setUp(self):
        self.incomplet = _ancien_compte("incomplet")                       # ni e-mail ni profil
        self.doublon_1 = _ancien_compte("d1", "Dup@x.fr")
        self.doublon_2 = _ancien_compte("d2", "dup@x.fr")
        self.multi = _ancien_compte("multi", "multi@x.fr")
        self.alpha = Organisation.objects.create(nom="Alpha")
        self.bravo = Organisation.objects.create(nom="Bravo")
        Membre.objects.create(user=self.multi, organisation=self.alpha, role=Role.GERANT)
        Membre.objects.create(user=self.multi, organisation=self.bravo, role=Role.COLLABORATEUR)
        self.plan = Plan.objects.create(code="p", nom="P", prix_mensuel=Decimal(5))
        self.abonnement = souscrire_essai(self.alpha, self.plan, datetime.date(2026, 12, 1))
        self.root = User.objects.create_superuser("root", "root@x.fr", secrets.token_urlsafe(16))
        changer_statut(self.abonnement.pk, Abonnement.ACTIF, self.root, "ouverture")


class ReprisePreserveLesDonneesTests(JeuRepresentatif):
    def test_the_recovery_gives_each_orphan_its_own_agency_and_never_merges_duplicates(self):
        avant_utilisateurs = set(User.objects.values_list("pk", "username", "email"))
        traites = reprise_des_comptes()
        self.assertEqual(traites, 3)                                      # incomplet, doublon_1, doublon_2 (root a déjà son agence)
        self.assertEqual(set(User.objects.values_list("pk", "username", "email")), avant_utilisateurs)     # identifiants et adresses intacts
        agences = {Membre.objects.get(user=u).organisation_id for u in (self.doublon_1, self.doublon_2)}
        self.assertEqual(len(agences), 2)                                 # jamais la même agence pour une même adresse

    def test_the_recovery_is_replayable_and_touches_nothing_that_already_exists(self):
        reprise_des_comptes()
        etat = (set(Membre.objects.values_list("pk", "user_id", "organisation_id", "role")), Organisation.objects.count())
        self.assertEqual(reprise_des_comptes(), 0)
        self.assertEqual((set(Membre.objects.values_list("pk", "user_id", "organisation_id", "role")), Organisation.objects.count()), etat)

    def test_a_multi_agency_account_keeps_both_memberships_and_roles(self):
        reprise_des_comptes()
        self.assertEqual(dict(Membre.objects.filter(user=self.multi).values_list("organisation_id", "role")),
                         {self.alpha.pk: Role.GERANT, self.bravo.pk: Role.COLLABORATEUR})

    def test_the_subscription_and_its_history_survive_the_recovery_and_a_removal(self):
        reprise_des_comptes()
        collaborateur_a_retirer = Membre.objects.get(user=self.multi, organisation=self.bravo)
        autre_gerant = Membre.objects.get(user=self.multi, organisation=self.alpha)
        members.retirer(collaborateur_a_retirer.pk, acteur=self.root)
        self.assertTrue(Abonnement.objects.filter(pk=self.abonnement.pk, statut=Abonnement.ACTIF).exists())
        self.assertEqual(EvenementAbonnement.objects.filter(abonnement=self.abonnement).count(), 1)
        self.assertTrue(Membre.objects.filter(pk=autre_gerant.pk).exists())


class HistoriqueImmuableTests(JeuRepresentatif):
    def test_the_subscription_history_cannot_be_rewritten_or_dropped_with_the_author_account(self):
        evenement = EvenementAbonnement.objects.get(abonnement=self.abonnement)
        evenement.motif = "falsifié"
        with self.assertRaises(AbonnementRefuseError):
            evenement.save()
        with self.assertRaises(AbonnementRefuseError):
            evenement.delete()
        with self.assertRaises(ProtectedError):
            self.root.delete()                                           # l'auteur d'un historique est protégé (PROTECT)
        self.assertEqual(EvenementAbonnement.objects.get(pk=evenement.pk).motif, "ouverture")
