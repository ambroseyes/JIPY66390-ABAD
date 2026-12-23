"""IAM 1 : modèle de permissions et contrôle unique `peut(...)`, refus par défaut (ADR-0005).

Les trois rôles actuels (gérant, collaborateur, lecture seule) deviennent des rôles « système » qui portent des permissions
en base. Aucun changement de comportement pour les utilisateurs actuels : le catalogue reproduit exactement les règles de
`core.middleware` (lecture / écriture / suppression) et de `core.permissions` (gestion de l'équipe).
"""
from unittest import mock

from django.contrib.auth.models import AnonymousUser, User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from core.autorisation import peut
from core.catalogue import (COMPTA_CLOTURER, DONNEES_ECRIRE, DONNEES_LIRE, DONNEES_SUPPRIMER, EQUIPE_GERER, FINANCE_CONSULTER, PERMISSIONS, ROLES_SYSTEME, TACHES_CONFIGURER,
                            TACHES_VALIDER, TACHES_VALIDER_SENSIBLE, _tables_presentes, assurer_catalogue)
from core.models import Membre, Organisation, Permission, Role, RoleDefini
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from tests.factories import make


def utilisateur(nom, role, organisation=None):
    user = User.objects.create_user(nom, f"{nom}@agence.fr")
    membre = Membre.objects.get(user=user)
    membre.role = role
    if organisation is not None:
        membre.organisation = organisation
    membre.save()
    return user


class CatalogueTests(TestCase):
    def test_every_permission_is_in_the_database(self):
        self.assertEqual(set(Permission.objects.values_list("code", flat=True)), {p for p, _ in PERMISSIONS})

    def test_system_roles_carry_exactly_the_catalogue_permissions(self):
        for code, attendues in ROLES_SYSTEME.items():
            with self.subTest(role=code):
                role = RoleDefini.objects.get(organisation__isnull=True, code=code)
                self.assertTrue(role.systeme)
                self.assertEqual(set(role.permissions.values_list("code", flat=True)), set(attendues))

    def test_the_three_current_roles_keep_their_current_rights(self):
        self.assertEqual(set(ROLES_SYSTEME[Role.GERANT]), {DONNEES_LIRE, DONNEES_ECRIRE, DONNEES_SUPPRIMER, EQUIPE_GERER,
                                                           TACHES_VALIDER, TACHES_VALIDER_SENSIBLE, TACHES_CONFIGURER, COMPTA_CLOTURER, FINANCE_CONSULTER})
        self.assertEqual(set(ROLES_SYSTEME[Role.COLLABORATEUR]), {DONNEES_LIRE, DONNEES_ECRIRE, TACHES_VALIDER, FINANCE_CONSULTER})
        self.assertEqual(set(ROLES_SYSTEME[Role.LECTURE_SEULE]), {DONNEES_LIRE, FINANCE_CONSULTER})

    def test_syncing_is_idempotent(self):
        avant = (Permission.objects.count(), RoleDefini.objects.count(), RoleDefini.permissions.through.objects.count())
        assurer_catalogue()
        assurer_catalogue()
        self.assertEqual(
            (Permission.objects.count(), RoleDefini.objects.count(), RoleDefini.permissions.through.objects.count()), avant)

    def test_syncing_restores_a_tampered_system_role(self):
        role = RoleDefini.objects.get(organisation__isnull=True, code=Role.LECTURE_SEULE)
        role.permissions.add(Permission.objects.get(code=DONNEES_SUPPRIMER))
        assurer_catalogue()
        self.assertEqual(set(role.permissions.values_list("code", flat=True)), {DONNEES_LIRE, FINANCE_CONSULTER})

    def test_the_tables_are_detected_on_a_migrated_database(self):
        self.assertTrue(_tables_presentes("default"))

    def test_syncing_does_nothing_while_the_tables_do_not_exist(self):
        """Un retour arrière de migration déclenche aussi `post_migrate` : le catalogue ne doit alors rien écrire (ni échouer)."""
        Permission.objects.all().delete()
        with mock.patch("core.catalogue._tables_presentes", return_value=False):
            assurer_catalogue()
        self.assertEqual(Permission.objects.count(), 0)
        assurer_catalogue()
        self.assertEqual(Permission.objects.count(), len(PERMISSIONS))

    def test_a_system_role_code_exists_once(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RoleDefini.objects.create(organisation=None, code=Role.GERANT, nom="Doublon", systeme=True)

    def test_an_organisation_can_define_its_own_role_with_a_system_code_free_name(self):
        agence = Organisation.objects.create(nom="Agence A")
        RoleDefini.objects.create(organisation=agence, code="comptable", nom="Comptable")
        with self.assertRaises(IntegrityError), transaction.atomic():
            RoleDefini.objects.create(organisation=agence, code="comptable", nom="Comptable bis")
        autre = Organisation.objects.create(nom="Agence B")
        RoleDefini.objects.create(organisation=autre, code="comptable", nom="Comptable")


class PeutTests(TestCase):
    def test_manager_can_everything(self):
        gerant = utilisateur("gerant", Role.GERANT)
        for code, _ in PERMISSIONS:
            with self.subTest(permission=code):
                self.assertTrue(peut(gerant, code))

    def test_collaborator_reads_and_writes_but_neither_deletes_nor_manages_the_team(self):
        collab = utilisateur("collab", Role.COLLABORATEUR)
        self.assertTrue(peut(collab, DONNEES_LIRE))
        self.assertTrue(peut(collab, DONNEES_ECRIRE))
        self.assertFalse(peut(collab, DONNEES_SUPPRIMER))
        self.assertFalse(peut(collab, EQUIPE_GERER))
        self.assertTrue(peut(collab, TACHES_VALIDER), "un collaborateur valide les actions à faible risque")
        self.assertFalse(peut(collab, TACHES_VALIDER_SENSIBLE), "une action sensible exige le gérant")
        self.assertFalse(peut(collab, TACHES_CONFIGURER))

    def test_read_only_can_only_read(self):
        lecteur = utilisateur("lecteur", Role.LECTURE_SEULE)
        self.assertTrue(peut(lecteur, DONNEES_LIRE))
        for code in (DONNEES_ECRIRE, DONNEES_SUPPRIMER, EQUIPE_GERER, TACHES_VALIDER, TACHES_VALIDER_SENSIBLE, TACHES_CONFIGURER):
            with self.subTest(permission=code):
                self.assertFalse(peut(lecteur, code))

    def test_deny_by_default_for_anonymous_none_and_unknown_permission(self):
        gerant = utilisateur("gerant", Role.GERANT)
        self.assertFalse(peut(AnonymousUser(), DONNEES_LIRE))
        self.assertFalse(peut(None, DONNEES_LIRE))
        self.assertFalse(peut(gerant, "inconnue.permission"))
        self.assertFalse(peut(gerant, ""))

    def test_user_without_membership_has_no_right(self):
        orphelin = User.objects.create_user("orphelin", "orphelin@agence.fr")
        Membre.objects.filter(user=orphelin).delete()
        for code, _ in PERMISSIONS:
            with self.subTest(permission=code):
                self.assertFalse(peut(orphelin, code))

    def test_inactive_user_has_no_right(self):
        gerant = utilisateur("gerant", Role.GERANT)
        User.objects.filter(pk=gerant.pk).update(is_active=False)
        gerant.refresh_from_db()
        self.assertFalse(peut(gerant, DONNEES_LIRE))

    def test_a_missing_system_role_denies_instead_of_allowing(self):
        gerant = utilisateur("gerant", Role.GERANT)
        RoleDefini.objects.filter(organisation__isnull=True, code=Role.GERANT).delete()
        self.assertFalse(peut(gerant, DONNEES_LIRE))

    def test_a_right_in_another_organisation_is_not_a_right_here(self):
        agence_a, agence_b = Organisation.objects.create(nom="A"), Organisation.objects.create(nom="B")
        gerant_a = utilisateur("gerant_a", Role.GERANT, agence_a)
        self.assertTrue(peut(gerant_a, DONNEES_SUPPRIMER, organisation=agence_a))
        self.assertFalse(peut(gerant_a, DONNEES_SUPPRIMER, organisation=agence_b))
        self.assertFalse(peut(gerant_a, DONNEES_LIRE, organisation=agence_b))

    def test_organisation_can_be_given_as_an_identifier(self):
        agence = Organisation.objects.create(nom="A")
        gerant = utilisateur("gerant", Role.GERANT, agence)
        self.assertTrue(peut(gerant, DONNEES_LIRE, organisation=agence.pk))
        self.assertFalse(peut(gerant, DONNEES_LIRE, organisation=agence.pk + 1))


class MiddlewareUsesThePermissionTableTests(TestCase):
    """Le contrôle central lit les permissions en base : changer le catalogue change la décision, sans toucher au code."""

    def setUp(self):
        self.client.raise_request_exception = False

    def test_collaborator_cannot_delete_until_the_role_is_granted_the_permission(self):
        collab = utilisateur("collab", Role.COLLABORATEUR)
        classe = make(FICHE_CLASSE_COMPTABLE, collab)
        self.client.force_login(collab)
        url = reverse("supprimer_classe_comptable", args=[classe.pk])
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe.pk).exists())

        role = RoleDefini.objects.get(organisation__isnull=True, code=Role.COLLABORATEUR)
        role.permissions.add(Permission.objects.get(code=DONNEES_SUPPRIMER))
        self.assertNotEqual(self.client.post(url).status_code, 403)
        self.assertFalse(FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe.pk).exists())

    def test_manager_loses_writing_when_the_permission_is_removed(self):
        gerant = utilisateur("gerant", Role.GERANT)
        self.client.force_login(gerant)
        url = reverse("add_classe_comptable")
        self.assertNotEqual(self.client.post(url, {"designation": "Une"}).status_code, 403)
        role = RoleDefini.objects.get(organisation__isnull=True, code=Role.GERANT)
        role.permissions.remove(Permission.objects.get(code=DONNEES_ECRIRE))
        self.assertEqual(self.client.post(url, {"designation": "Deux"}).status_code, 403)
        self.assertFalse(FICHE_CLASSE_COMPTABLE.objects.filter(designation="Deux").exists())

    def test_team_screens_follow_the_team_permission(self):
        collab = utilisateur("collab", Role.COLLABORATEUR)
        self.client.force_login(collab)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 403)
        role = RoleDefini.objects.get(organisation__isnull=True, code=Role.COLLABORATEUR)
        role.permissions.add(Permission.objects.get(code=EQUIPE_GERER))
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 200)
