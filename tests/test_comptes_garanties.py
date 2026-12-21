"""Garanties transverses des transformations : préservation des données, atomicité, concurrence, journal immuable, isolation entre agences."""
import threading
import unittest
import uuid
from unittest import mock

from django.db import connection, connections
from django.test import TestCase, TransactionTestCase

from comptes.erreurs import TransformationRefuseeError
from comptes.models import EvenementCompte
from comptes.transformations import (
    EquipeVersEntreprise,
    PersonnelVersProfessionnel,
    ProfessionnelVersEquipe,
    PromotionAdministrateur,
    RattachementOrganisation,
)
from comptes.transformations.personnel_pro import (
    PERIMETRE_NOUVELLE_AGENCE,
    PERIMETRE_TOUT_CONSERVER,
)
from core.autorisation import role_et_permissions
from core.immuable import ImmuabiliteError
from core.models import Invitation, Membre, Organisation, Role, TypeCompte
from md_locative.models import MouvementLoyer
from tests.support_comptes import (
    agence_de,
    ajouter_membre,
    compteurs_metier,
    creer_compte,
    inviter_dans,
    semer_donnees,
)
from tests.test_comptes_transformations import PROFIL, passer_pro


class PreservationTests(TestCase):
    def setUp(self):
        self.ana = creer_compte("ana")
        self.fiches = semer_donnees(self.ana)
        self.avant = compteurs_metier()
        self.permissions_avant = role_et_permissions(self.ana)

    def verifier(self):
        self.assertEqual(compteurs_metier(), self.avant)
        for fiche in self.fiches:
            self.assertTrue(type(fiche)._base_manager.filter(pk=fiche.pk).exists())
        self.assertEqual(role_et_permissions(type(self.ana).objects.get(pk=self.ana.pk)), self.permissions_avant)

    def test_the_whole_ladder_loses_nothing_and_keeps_the_manager_permissions(self):
        agence = agence_de(self.ana)
        passer_pro(self.ana)
        self.verifier()
        ProfessionnelVersEquipe(auteur=self.ana, organisation=agence).appliquer(motif="x")
        self.verifier()
        EquipeVersEntreprise(auteur=self.ana, organisation=agence).appliquer(motif="x")
        self.verifier()
        self.assertEqual(Organisation.objects.get(pk=agence.pk).type_compte, TypeCompte.ENTREPRISE)

    def test_new_agency_variant_leaves_personal_data_in_place(self):
        passer_pro(self.ana, PERIMETRE_NOUVELLE_AGENCE)
        self.verifier()
        for fiche in self.fiches:
            self.assertEqual(type(fiche).objects.get(pk=fiche.pk).organisation_id, agence_de(self.ana).pk)

    def test_joining_an_agency_keeps_personal_data_and_does_not_share_it(self):
        gerant = creer_compte("gerant")
        agence = agence_de(gerant)
        _, jeton = inviter_dans(agence, gerant, "ana@x.fr")
        RattachementOrganisation(auteur=self.ana, jeton=jeton).appliquer(motif="x")
        self.verifier()
        from core.scope import fiches_de_l_agence
        ana = type(self.ana).objects.get(pk=self.ana.pk)
        ana.agence_active_id = agence.pk
        self.assertEqual(fiches_de_l_agence(type(self.fiches[0]).objects.all(), ana).count(), 0)

    def test_immutable_movements_stay_immutable_through_a_transformation(self):
        passer_pro(self.ana)
        mouvement = next(f for f in self.fiches if isinstance(f, MouvementLoyer))
        with self.assertRaises(ImmuabiliteError):
            MouvementLoyer.objects.filter(pk=mouvement.pk).update(montant=1)


class IsolationTests(TestCase):
    def test_transforming_one_agency_never_touches_another(self):
        ana, eve = creer_compte("ana"), creer_compte("eve")
        agence_eve = agence_de(eve)
        passer_pro(ana)
        agence_eve.refresh_from_db()
        self.assertEqual(agence_eve.type_compte, TypeCompte.PERSONNEL)
        self.assertEqual(EvenementCompte.objects.filter(organisation=agence_eve).count(), 0)


class AtomiciteTests(TestCase):
    def test_a_failure_while_logging_rolls_back_the_type_and_the_profile(self):
        ana = creer_compte("ana")
        agence = agence_de(ana)
        with mock.patch.object(EvenementCompte.objects, "create", side_effect=RuntimeError("panne")), self.assertRaises(RuntimeError):
            PersonnelVersProfessionnel(auteur=ana, organisation=agence, profil=PROFIL, perimetre=PERIMETRE_TOUT_CONSERVER).appliquer(motif="x")
        agence.refresh_from_db()
        self.assertEqual(agence.type_compte, TypeCompte.PERSONNEL)
        self.assertFalse(hasattr(agence, "profil_professionnel") and agence.profil_professionnel)
        self.assertEqual(EvenementCompte.objects.count(), 0)

    def test_a_failure_after_creating_the_new_agency_rolls_the_agency_back(self):
        ana = creer_compte("ana")
        avant = Organisation.objects.count()
        with mock.patch.object(EvenementCompte.objects, "create", side_effect=RuntimeError("panne")), self.assertRaises(RuntimeError):
            PersonnelVersProfessionnel(auteur=ana, organisation=agence_de(ana), profil=PROFIL, perimetre=PERIMETRE_NOUVELLE_AGENCE).appliquer(motif="x")
        self.assertEqual(Organisation.objects.count(), avant)

    def test_a_failure_while_joining_leaves_the_invitation_usable_and_no_membership(self):
        gerant, zoe = creer_compte("gerant"), creer_compte("zoe")
        agence = agence_de(gerant)
        invitation, jeton = inviter_dans(agence, gerant, "zoe@x.fr")
        with mock.patch.object(EvenementCompte.objects, "create", side_effect=RuntimeError("panne")), self.assertRaises(RuntimeError):
            RattachementOrganisation(auteur=zoe, jeton=jeton).appliquer(motif="x")
        self.assertFalse(Membre.objects.filter(user=zoe, organisation=agence).exists())
        self.assertIsNone(Invitation.objects.get(pk=invitation.pk).utilisee_le)
        RattachementOrganisation(auteur=zoe, jeton=jeton).appliquer(motif="x")      # rejouable après la panne

    def test_a_failure_while_promoting_keeps_the_old_role(self):
        gerant = creer_compte("gerant")
        agence = agence_de(gerant)
        bob = ajouter_membre(agence, "bob")
        with mock.patch.object(EvenementCompte.objects, "create", side_effect=RuntimeError("panne")), self.assertRaises(RuntimeError):
            PromotionAdministrateur(auteur=gerant, organisation=agence, cible=bob).appliquer(motif="x")
        self.assertEqual(Membre.objects.get(user=bob).role, Role.COLLABORATEUR)

    def test_a_refusal_writes_nothing(self):
        ana = creer_compte("ana")
        with self.assertRaises(TransformationRefuseeError):
            ProfessionnelVersEquipe(auteur=ana, organisation=agence_de(ana)).appliquer(motif="x")
        self.assertEqual(EvenementCompte.objects.count(), 0)


class JournalImmuableTests(TestCase):
    def test_events_cannot_be_modified_or_deleted(self):
        ana = creer_compte("ana")
        passer_pro(ana)
        ev = EvenementCompte.objects.get()
        ev.motif = "autre"
        with self.assertRaises(ImmuabiliteError):
            ev.save()
        with self.assertRaises(ImmuabiliteError):
            ev.delete()
        with self.assertRaises(ImmuabiliteError):
            EvenementCompte.objects.all().update(motif="x")
        with self.assertRaises(ImmuabiliteError):
            EvenementCompte.objects.all().delete()


@unittest.skipUnless(connection.vendor == "postgresql", "la concurrence réelle ne se prouve que sur PostgreSQL")
class ConcurrenceTests(TransactionTestCase):
    def _fixture_teardown(self):
        pass      # le nettoyage global viderait aussi les journaux protégés (immuables) : la base de test est détruite en fin de lot

    def test_two_simultaneous_applications_yield_one_effective_transformation(self):
        ana = creer_compte(f"ana{uuid.uuid4().hex[:8]}")
        agence = agence_de(ana)
        passer_pro(ana)
        depart = threading.Barrier(2, timeout=30)
        resultats = [None, None]

        def agir(i):
            try:
                depart.wait()
                resultats[i] = ProfessionnelVersEquipe(auteur=ana, organisation=agence).appliquer(motif="x")
            except Exception as erreur:  # noqa: BLE001
                resultats[i] = erreur
            finally:
                connections.close_all()

        fils = [threading.Thread(target=agir, args=(i,)) for i in range(2)]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(30)
        self.assertFalse(any(isinstance(r, Exception) for r in resultats), resultats)
        self.assertEqual(sorted(r.deja_applique for r in resultats), [False, True])
        self.assertEqual(EvenementCompte.objects.filter(scenario="professionnel_vers_equipe", organisation=agence).count(), 1)


class RejeuSequentielTests(TestCase):
    """Sous SQLite les écritures sont sérialisées : le second appel voit l'état du premier et ne fait rien (même résultat qu'avec le verrou sous PostgreSQL)."""

    def test_second_call_after_first_is_a_no_op(self):
        ana = creer_compte("ana")
        passer_pro(ana)
        agence = agence_de(ana)
        premier = ProfessionnelVersEquipe(auteur=ana, organisation=agence).appliquer(motif="x")
        second = ProfessionnelVersEquipe(auteur=ana, organisation=agence).appliquer(motif="x")
        self.assertEqual((premier.deja_applique, second.deja_applique), (False, True))
