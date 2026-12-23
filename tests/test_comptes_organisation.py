"""Départ d'une organisation, transfert de propriété et révocation d'invitation : règles, atomicité, concurrence, vues."""
import threading
import unittest
import uuid
from unittest import mock

from django.db import connection, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from comptes import droits
from comptes.erreurs import TransformationNonAutoriseeError, TransformationRefuseeError
from comptes.models import EvenementCompte, ProprieteOrganisation
from comptes.transformations import (
    DepartOrganisation,
    RevocationInvitation,
    TransfertPropriete,
)
from core.invitations import InvitationInvalideError, accepter_pour_compte_existant
from core.models import Invitation, Membre, Role
from tests.support_nettoyage import RetireLesMembresCrees
from tests.support_comptes import (
    agence_de,
    ajouter_membre,
    compteurs_metier,
    creer_compte,
    inviter_dans,
    mot_de_passe,
    semer_donnees,
)
from tests.test_comptes_vues import VuesBase

CONFIRMATION = {"accepte": "on", "confirmation": "CONFIRMER"}


def equipe():
    """Une agence d'équipe : gérant (propriétaire implicite), second gérant, collaborateur."""
    chef = creer_compte("chef")
    agence = agence_de(chef)
    return agence, chef, ajouter_membre(agence, "second", Role.GERANT), ajouter_membre(agence, "collab")


def avec_mdp(user):
    mdp = mot_de_passe()
    user.set_password(mdp)
    user.save()
    return mdp


class DepartTests(TestCase):
    def test_member_leaves_and_keeps_personal_data_and_other_memberships(self):
        agence, _chef, _, _collab = equipe()
        perso = agence_de(creer_compte("zoe"))
        zoe = Membre.objects.get(organisation=perso).user
        Membre.objects.create(user=zoe, organisation=agence, role=Role.COLLABORATEUR)
        semer_donnees(zoe)
        avant = compteurs_metier()
        DepartOrganisation(auteur=zoe, organisation=agence).appliquer()
        self.assertFalse(Membre.objects.filter(user=zoe, organisation=agence).exists())
        self.assertTrue(Membre.objects.filter(user=zoe, organisation=perso).exists())
        self.assertEqual(compteurs_metier(), avant)
        self.assertFalse(droits.peut_dans(zoe, agence))
        self.assertEqual(EvenementCompte.objects.get(scenario="depart_organisation").auteur_identifiant, zoe.pk)

    def test_owner_cannot_leave_without_transfer(self):
        agence, chef, _, _ = equipe()
        Membre.objects.create(user=chef, organisation=agence_de(creer_compte("autre")), role=Role.GERANT)
        with self.assertRaises(TransformationRefuseeError) as e:
            DepartOrganisation(auteur=chef, organisation=agence).appliquer()
        self.assertIn("propriétaire", str(e.exception))
        self.assertTrue(Membre.objects.filter(user=chef, organisation=agence).exists())

    def test_last_manager_cannot_leave(self):
        chef = creer_compte("chef")
        agence = agence_de(chef)
        collab = ajouter_membre(agence, "collab")
        Membre.objects.create(user=collab, organisation=agence_de(creer_compte("x")), role=Role.GERANT)
        ProprieteOrganisation.objects.create(organisation=agence, proprietaire=collab)
        with self.assertRaises(TransformationRefuseeError) as e:
            DepartOrganisation(auteur=chef, organisation=agence).appliquer()
        self.assertIn("dernier gérant", str(e.exception))

    def test_only_organisation_cannot_be_left(self):
        agence, _, _, collab = equipe()
        with self.assertRaises(TransformationRefuseeError):
            DepartOrganisation(auteur=collab, organisation=agence).appliquer()
        self.assertTrue(Membre.objects.filter(user=collab, organisation=agence).exists())

    def test_non_member_is_refused_and_second_call_is_a_no_op(self):
        agence, _, second, _ = equipe()
        with self.assertRaises(TransformationNonAutoriseeError):
            DepartOrganisation(auteur=creer_compte("eve"), organisation=agence).appliquer()
        Membre.objects.create(user=second, organisation=agence_de(creer_compte("y")), role=Role.GERANT)
        DepartOrganisation(auteur=second, organisation=agence).appliquer()
        self.assertTrue(DepartOrganisation(auteur=second, organisation=agence).appliquer().deja_applique)
        self.assertEqual(EvenementCompte.objects.filter(scenario="depart_organisation").count(), 1)

    def test_failure_while_journaling_rolls_the_departure_back(self):
        agence, _, second, _ = equipe()
        Membre.objects.create(user=second, organisation=agence_de(creer_compte("y")), role=Role.GERANT)
        with mock.patch("comptes.base.EvenementCompte.objects.create", side_effect=RuntimeError("journal")), self.assertRaises(RuntimeError):
            DepartOrganisation(auteur=second, organisation=agence).appliquer()
        self.assertTrue(Membre.objects.filter(user=second, organisation=agence).exists())


class TransfertTests(TestCase):
    def test_transfer_needs_the_right_password(self):
        agence, chef, second, _ = equipe()
        with self.assertRaises(TransformationRefuseeError) as e:
            TransfertPropriete(auteur=chef, organisation=agence, cible=second, mot_de_passe="faux").appliquer(motif="x")
        self.assertIn("ré-authentification", str(e.exception))
        self.assertEqual(droits.proprietaire_de(agence), chef)
        self.assertFalse(EvenementCompte.objects.filter(scenario="transfert_propriete").exists())

    def test_transfer_changes_owner_promotes_target_and_is_journaled(self):
        agence, chef, _, collab = equipe()
        mdp = avec_mdp(chef)
        TransfertPropriete(auteur=chef, organisation=agence, cible=collab, mot_de_passe=mdp).appliquer(motif="départ en retraite")
        self.assertEqual(droits.proprietaire_de(agence), collab)
        self.assertEqual(Membre.objects.get(user=collab, organisation=agence).role, Role.GERANT)
        self.assertEqual(Membre.objects.get(user=chef, organisation=agence).role, Role.GERANT)
        evenement = EvenementCompte.objects.get(scenario="transfert_propriete")
        self.assertEqual((evenement.auteur, evenement.cible, evenement.motif), (chef, collab, "départ en retraite"))
        self.assertEqual(evenement.apres["proprietaire"], collab.pk)

    def test_motive_is_mandatory(self):
        agence, chef, second, _ = equipe()
        mdp = avec_mdp(chef)
        with self.assertRaises(TransformationRefuseeError):
            TransfertPropriete(auteur=chef, organisation=agence, cible=second, mot_de_passe=mdp).appliquer(motif="")
        self.assertEqual(droits.proprietaire_de(agence), chef)

    def test_only_the_owner_can_transfer(self):
        agence, chef, second, collab = equipe()
        mdp = avec_mdp(second)
        with self.assertRaises(TransformationNonAutoriseeError):
            TransfertPropriete(auteur=second, organisation=agence, cible=collab, mot_de_passe=mdp).appliquer(motif="x")
        self.assertEqual(droits.proprietaire_de(agence), chef)

    def test_target_must_be_an_active_member_of_the_same_organisation(self):
        agence, chef, _, _ = equipe()
        mdp = avec_mdp(chef)
        etranger = creer_compte("etranger")
        with self.assertRaises(TransformationRefuseeError):
            TransfertPropriete(auteur=chef, organisation=agence, cible=etranger, mot_de_passe=mdp).appliquer(motif="x")
        with self.assertRaises(TransformationRefuseeError):
            TransfertPropriete(auteur=chef, organisation=agence, cible=chef, mot_de_passe=mdp).appliquer(motif="x")

    def test_failure_while_journaling_leaves_ownership_and_roles_unchanged(self):
        agence, chef, _, collab = equipe()
        mdp = avec_mdp(chef)
        with mock.patch("comptes.base.EvenementCompte.objects.create", side_effect=RuntimeError("journal")), self.assertRaises(RuntimeError):
            TransfertPropriete(auteur=chef, organisation=agence, cible=collab, mot_de_passe=mdp).appliquer(motif="x")
        self.assertEqual(droits.proprietaire_de(agence), chef)
        self.assertEqual(Membre.objects.get(user=collab, organisation=agence).role, Role.COLLABORATEUR)
        self.assertFalse(ProprieteOrganisation.objects.exists())

    def test_old_owner_can_leave_after_transfer(self):
        agence, chef, second, _ = equipe()
        mdp = avec_mdp(chef)
        Membre.objects.create(user=chef, organisation=agence_de(creer_compte("z")), role=Role.GERANT)
        TransfertPropriete(auteur=chef, organisation=agence, cible=second, mot_de_passe=mdp).appliquer(motif="x")
        DepartOrganisation(auteur=chef, organisation=agence).appliquer()
        self.assertFalse(Membre.objects.filter(user=chef, organisation=agence).exists())


class RevocationTests(TestCase):
    def test_manager_revokes_and_the_token_stops_working(self):
        agence, chef, _, _ = equipe()
        invitation, jeton = inviter_dans(agence, chef, "zoe@x.fr")
        RevocationInvitation(auteur=chef, organisation=agence, invitation_id=invitation.pk).appliquer()
        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.revoquee_le)
        with self.assertRaises(InvitationInvalideError):
            accepter_pour_compte_existant(jeton, creer_compte("zoe"))
        self.assertTrue(RevocationInvitation(auteur=chef, organisation=agence, invitation_id=invitation.pk).appliquer().deja_applique)
        self.assertEqual(EvenementCompte.objects.filter(scenario="revocation_invitation").count(), 1)

    def test_simple_member_cannot_revoke(self):
        agence, chef, _, collab = equipe()
        invitation, _ = inviter_dans(agence, chef, "zoe@x.fr")
        with self.assertRaises(TransformationNonAutoriseeError):
            RevocationInvitation(auteur=collab, organisation=agence, invitation_id=invitation.pk).appliquer()
        invitation.refresh_from_db()
        self.assertIsNone(invitation.revoquee_le)

    def test_another_organisations_invitation_is_not_reachable(self):
        agence, chef, _, _ = equipe()
        autre = creer_compte("autre")
        invitation, _ = inviter_dans(agence_de(autre), autre, "zoe@x.fr")
        with self.assertRaises(TransformationRefuseeError):
            RevocationInvitation(auteur=chef, organisation=agence, invitation_id=invitation.pk).appliquer()
        invitation.refresh_from_db()
        self.assertIsNone(invitation.revoquee_le)

    def test_accepted_invitation_cannot_be_revoked(self):
        agence, chef, _, _ = equipe()
        invitation, jeton = inviter_dans(agence, chef, "zoe@x.fr")
        accepter_pour_compte_existant(jeton, creer_compte("zoe"))
        with self.assertRaises(TransformationRefuseeError):
            RevocationInvitation(auteur=chef, organisation=agence, invitation_id=invitation.pk).appliquer()

    def test_failure_while_journaling_rolls_the_revocation_back(self):
        agence, chef, _, _ = equipe()
        invitation, _ = inviter_dans(agence, chef, "zoe@x.fr")
        with mock.patch("comptes.base.EvenementCompte.objects.create", side_effect=RuntimeError("journal")), self.assertRaises(RuntimeError):
            RevocationInvitation(auteur=chef, organisation=agence, invitation_id=invitation.pk).appliquer()
        invitation.refresh_from_db()
        self.assertIsNone(invitation.revoquee_le)


class VuesOrganisationTests(VuesBase):
    def setUp(self):
        self.chef, self.client = self.connecte("chef")
        self.agence = agence_de(self.chef)
        self.second = ajouter_membre(self.agence, "second", Role.GERANT)

    def test_leave_requires_confirmation_then_refuses_the_owner(self):
        reponse = self.client.post(reverse("comptes_quitter"), {}, follow=True)
        self.assertTrue(Membre.objects.filter(user=self.chef, organisation=self.agence).exists())
        reponse = self.client.post(reverse("comptes_quitter"), CONFIRMATION, follow=True)
        self.assertContains(reponse, "propriétaire")
        self.assertTrue(Membre.objects.filter(user=self.chef, organisation=self.agence).exists())

    def test_transfer_view_checks_password_and_ignores_foreign_members(self):
        membre = Membre.objects.get(user=self.second)
        donnees = {"membre_id": membre.pk, "mot_de_passe": "faux", "motif": "x", **CONFIRMATION}
        self.client.post(reverse("comptes_transferer"), donnees)
        self.assertEqual(droits.proprietaire_de(self.agence), self.chef)
        étranger = Membre.objects.get(user=creer_compte("eve"))
        reponse = self.client.post(reverse("comptes_transferer"), {**donnees, "membre_id": étranger.pk})
        self.assertEqual(reponse.status_code, 404)

    def test_transfer_view_succeeds_with_right_password(self):
        mdp = avec_mdp(self.chef)
        self.client.force_login(self.chef)
        membre = Membre.objects.get(user=self.second)
        self.client.post(reverse("comptes_transferer"), {"membre_id": membre.pk, "mot_de_passe": mdp, "motif": "x", **CONFIRMATION})
        self.assertEqual(droits.proprietaire_de(self.agence), self.second)

    def test_revoke_view_is_scoped_to_the_active_organisation(self):
        autre = creer_compte("autre")
        invitation, _ = inviter_dans(agence_de(autre), autre, "zoe@x.fr")
        reponse = self.client.post(reverse("comptes_revoquer_invitation", args=[invitation.pk]), CONFIRMATION)
        self.assertEqual(reponse.status_code, 404)
        propre, _ = inviter_dans(self.agence, self.chef, "yan@x.fr")
        self.client.post(reverse("comptes_revoquer_invitation", args=[propre.pk]), CONFIRMATION)
        propre.refresh_from_db()
        self.assertIsNotNone(propre.revoquee_le)

    def test_organisation_page_lists_invitations_and_forms(self):
        inviter_dans(self.agence, self.chef, "yan@x.fr")
        page = self.client.get(reverse("comptes_organisation")).content.decode()
        for attendu in ("yan@x.fr", "Quitter l'organisation", "Transférer la propriété"):
            self.assertIn(attendu, page)


@unittest.skipUnless(connection.vendor == "postgresql", "la concurrence réelle ne se prouve que sur PostgreSQL")
class ConcurrenceOrganisationTests(RetireLesMembresCrees, TransactionTestCase):
    def _fixture_teardown(self):
        pass      # le nettoyage global viderait aussi les journaux immuables : la base de test est détruite en fin de lot

    def _en_parallele(self, *actions):
        depart = threading.Barrier(len(actions), timeout=30)
        resultats = [None] * len(actions)

        def agir(i):
            try:
                depart.wait()
                resultats[i] = actions[i]()
            except Exception as erreur:  # noqa: BLE001
                resultats[i] = erreur
            finally:
                connections.close_all()

        fils = [threading.Thread(target=agir, args=(i,)) for i in range(len(actions))]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(30)
        return resultats

    def _agence_a_deux_gerants(self):
        suffixe = uuid.uuid4().hex[:8]
        a, b = creer_compte(f"a{suffixe}"), creer_compte(f"b{suffixe}")
        agence = agence_de(a)
        Membre.objects.filter(user=b).update(organisation=agence, role=Role.GERANT)
        ProprieteOrganisation.objects.create(organisation=agence, proprietaire=a)
        for u in (a, b):
            Membre.objects.get_or_create(user=u, organisation=agence_de(creer_compte(f"p{u.pk}{suffixe}")), defaults={"role": Role.GERANT})
        return agence, a, b

    def test_two_managers_leaving_together_never_leave_the_organisation_without_manager(self):
        agence, a, b = self._agence_a_deux_gerants()
        proprietaire = ajouter_membre(agence, f"o{uuid.uuid4().hex[:6]}")           # propriétaire non gérant : seul le garde-fou « dernier gérant » joue
        ProprieteOrganisation.objects.filter(organisation=agence).update(proprietaire=proprietaire)
        resultats = self._en_parallele(lambda: DepartOrganisation(auteur=a, organisation=agence).appliquer(),
                                       lambda: DepartOrganisation(auteur=b, organisation=agence).appliquer())
        self.assertEqual(len([r for r in resultats if isinstance(r, TransformationRefuseeError)]), 1, resultats)
        self.assertEqual(Membre.objects.filter(organisation=agence, role=Role.GERANT).count(), 1)

    def test_revocation_and_acceptance_never_both_succeed(self):
        suffixe = uuid.uuid4().hex[:8]
        chef = creer_compte(f"c{suffixe}")
        agence = agence_de(chef)
        invitation, jeton = inviter_dans(agence, chef, f"zoe{suffixe}@x.fr")
        zoe = creer_compte(f"zoe{suffixe}")
        resultats = self._en_parallele(lambda: RevocationInvitation(auteur=chef, organisation=agence, invitation_id=invitation.pk).appliquer(),
                                       lambda: accepter_pour_compte_existant(jeton, zoe))
        invitation = Invitation.objects.get(pk=invitation.pk)
        reussies = [r for r in resultats if not isinstance(r, Exception)]
        self.assertEqual(len(reussies), 1, resultats)
        self.assertEqual(Membre.objects.filter(user=zoe, organisation=agence).exists(), invitation.utilisee_le is not None)
        self.assertFalse(invitation.utilisee_le is not None and invitation.revoquee_le is not None)

    def test_two_simultaneous_transfers_yield_one_owner(self):
        agence, a, b = self._agence_a_deux_gerants()
        mdp = avec_mdp(a)
        c = ajouter_membre(agence, f"c{uuid.uuid4().hex[:6]}")
        resultats = self._en_parallele(
            lambda: TransfertPropriete(auteur=a, organisation=agence, cible=b, mot_de_passe=mdp).appliquer(motif="x"),
            lambda: TransfertPropriete(auteur=a, organisation=agence, cible=c, mot_de_passe=mdp).appliquer(motif="x"))
        self.assertEqual(len([r for r in resultats if not isinstance(r, Exception)]), 1, resultats)
        self.assertEqual(EvenementCompte.objects.filter(scenario="transfert_propriete", organisation=agence).count(), 1)
        self.assertIn(droits.proprietaire_de(agence), (b, c))
