"""Cycle de vie (suspension, résiliation, renouvellement) et droits fonctionnels = fonctionnalités du plan ∩ permissions du rôle, jamais le nom de l'offre."""
import datetime

from django.contrib.auth.models import User
from django.urls import reverse

from abonnements.cycle_de_vie import renouveler, resilier
from abonnements.droits import droits_fonctionnels
from abonnements.models import (
    Abonnement,
    AbonnementRefuseError,
    EvenementAbonnement,
)
from abonnements.services import acces, changer_statut
from core.models import Membre
from tests.test_changement_formule import JOUR, Base, plan


class CycleDeVieTests(Base):
    def setUp(self):
        super().setUp()
        self.ab = self.abonner(self.pro)
        self.exploitant = User.objects.create_superuser("exploitant", "ops@x.fr", "x")

    def test_manager_cancels_then_access_is_read_only_and_data_is_kept(self):
        membres = Membre.objects.count()
        resilier(self.agence, self.gerant, "départ", JOUR)
        self.ab.refresh_from_db()
        self.assertEqual(self.ab.statut, Abonnement.RESILIE)
        self.assertEqual(acces(self.agence, JOUR), "lecture")
        self.assertEqual(Membre.objects.count(), membres)
        evenement = EvenementAbonnement.objects.get()
        self.assertEqual((evenement.de_statut, evenement.vers_statut, evenement.auteur), ("actif", "resilie", self.gerant))

    def test_cancelling_twice_is_idempotent(self):
        resilier(self.agence, self.gerant, "x", JOUR)
        resilier(self.agence, self.gerant, "x", JOUR)
        self.assertEqual(EvenementAbonnement.objects.count(), 1)

    def test_only_a_manager_of_this_agency_cancels_or_renews(self):
        for auteur in (self.collab, self.gerant_b, None):
            with self.assertRaises(AbonnementRefuseError):
                resilier(self.agence, auteur, "x", JOUR)
        self.assertEqual(Abonnement.objects.get().statut, Abonnement.ACTIF)

    def test_renewal_reactivates_a_cancelled_subscription_without_any_payment(self):
        from abonnements.models import PaiementRecu
        resilier(self.agence, self.gerant, "x", JOUR)
        renouveler(self.agence, self.gerant, JOUR)
        renouveler(self.agence, self.gerant, JOUR)               # idempotent
        self.assertEqual(Abonnement.objects.get().statut, Abonnement.ACTIF)
        self.assertEqual(acces(self.agence, JOUR), "complet")
        self.assertEqual(EvenementAbonnement.objects.count(), 2)
        self.assertEqual(PaiementRecu.objects.count(), 0)
        self.assertIn("aucun paiement", EvenementAbonnement.objects.last().motif)

    def test_renewal_of_a_suspended_subscription_is_refused_it_is_the_operators_decision(self):
        changer_statut(self.ab.pk, Abonnement.SUSPENDU, self.exploitant, "fraude")
        with self.assertRaises(AbonnementRefuseError):
            renouveler(self.agence, self.gerant, JOUR)

    def test_suspension_is_the_operators_and_reads_stay_open(self):
        with self.assertRaises(AbonnementRefuseError):
            changer_statut(self.ab.pk, Abonnement.SUSPENDU, self.gerant, "x")
        changer_statut(self.ab.pk, Abonnement.SUSPENDU, self.exploitant, "impayé prolongé")
        self.assertEqual(acces(self.agence, JOUR), "lecture")

    def test_journal_is_immutable(self):
        resilier(self.agence, self.gerant, "x", JOUR)
        with self.assertRaises(AbonnementRefuseError):
            EvenementAbonnement.objects.all().delete()

    def test_screen_cancel_and_renew_need_explicit_confirmation_and_a_manager(self):
        self.client.force_login(self.gerant)
        self.client.post(reverse("offre_resilier"), {})
        self.assertEqual(Abonnement.objects.get().statut, Abonnement.ACTIF)
        self.client.post(reverse("offre_resilier"), {"confirmer": "1"})
        self.assertEqual(Abonnement.objects.get().statut, Abonnement.RESILIE)
        self.assertContains(self.client.get(reverse("offre_abonnement")), "Renouveler")
        self.client.force_login(self.collab)
        self.assertEqual(self.client.post(reverse("offre_renouveler"), {"confirmer": "1"}).status_code, 403)
        self.client.force_login(self.gerant)
        self.client.post(reverse("offre_renouveler"), {"confirmer": "1"})
        self.assertEqual(Abonnement.objects.get().statut, Abonnement.ACTIF)


class DroitsFonctionnelsTests(Base):
    def test_rights_are_plan_features_intersected_with_role_permissions(self):
        self.abonner(self.equipe)                # graphe, export, api (codes non cartographiés : refusés)
        p = plan("x", 9, "1.00", "equipe", fonctions=("roles_agence", "graphe", "inconnue"))
        Abonnement.objects.update(plan=p)
        gerant = droits_fonctionnels(self.gerant, self.agence, JOUR)
        collab = droits_fonctionnels(self.collab, self.agence, JOUR)
        self.assertEqual(gerant.fonctionnalites, frozenset({"roles_agence", "graphe"}))
        self.assertEqual(collab.fonctionnalites, frozenset({"graphe"}))          # le plan l'offre, le rôle ne le permet pas
        self.assertFalse(gerant.autorise("inconnue"))                            # refus par défaut

    def test_rights_never_depend_on_the_plan_name_or_family(self):
        p = plan("professionnel-bis", 2, "1.00", "entreprise", fonctions=("graphe",))
        p.nom = "Entreprise"
        p.save()
        self.abonner(p)
        self.assertEqual(droits_fonctionnels(self.collab, self.agence, JOUR).fonctionnalites, frozenset({"graphe"}))
        self.assertFalse(droits_fonctionnels(self.gerant, self.agence, JOUR).autorise("multi_agences"))

    def test_another_agency_or_a_stranger_gets_nothing(self):
        self.abonner(self.pro)
        self.assertEqual(droits_fonctionnels(self.gerant_b, self.agence, JOUR).fonctionnalites, frozenset())
        self.assertEqual(droits_fonctionnels(None, self.agence, JOUR).fonctionnalites, frozenset())

    def test_read_only_access_keeps_only_read_rights_and_closed_access_none(self):
        p = plan("y", 9, "1.00", "equipe", fonctions=("roles_agence", "graphe"))
        self.abonner(p)
        Abonnement.objects.update(statut=Abonnement.SUSPENDU)
        self.assertEqual(droits_fonctionnels(self.gerant, self.agence, JOUR).fonctionnalites, frozenset({"graphe"}))
        Abonnement.objects.update(statut=Abonnement.ESSAI, essai_fin=JOUR - datetime.timedelta(days=1))
        self.assertEqual(droits_fonctionnels(self.gerant, self.agence, JOUR).fonctionnalites, frozenset())

    def test_without_subscription_all_mapped_features_follow_the_role(self):
        self.assertTrue(droits_fonctionnels(self.gerant, self.agence, JOUR).autorise("roles_agence"))
        self.assertFalse(droits_fonctionnels(self.collab, self.agence, JOUR).autorise("roles_agence"))

    def test_deactivated_user_has_no_rights(self):
        self.abonner(self.pro)
        User.objects.filter(pk=self.gerant.pk).update(is_active=False)
        self.assertEqual(droits_fonctionnels(User.objects.get(pk=self.gerant.pk), self.agence, JOUR).fonctionnalites, frozenset())
