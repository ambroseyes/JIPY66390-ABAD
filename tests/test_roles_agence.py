"""IAM-2 : rôles d'agence configurables. Une agence compose un rôle à partir de permissions DÉLÉGABLES (jamais la gestion de l'équipe ni les tâches
sensibles) ; un membre non gérant le reçoit ; supprimer le rôle ramène le membre en lecture seule (moindre privilège). Refus par défaut partout.
"""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core import roles_agence
from core.autorisation import peut, role_et_permissions
from core.catalogue import (
    DONNEES_ECRIRE,
    DONNEES_LIRE,
    DONNEES_SUPPRIMER,
    EQUIPE_GERER,
    TACHES_CONFIGURER,
    TACHES_VALIDER_SENSIBLE,
)
from core.models import Membre, Organisation, Role, RoleDefini


def utilisateur(nom, role, agence):
    user = User.objects.create_user(nom, f"{nom}@x.fr")
    Membre.objects.filter(user=user).update(role=role, organisation=agence)
    return User.objects.get(pk=user.pk)


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.autre = Organisation.objects.create(nom="B")
        self.gerant = utilisateur("gerant", Role.GERANT, self.agence)
        self.collab = utilisateur("collab", Role.COLLABORATEUR, self.agence)
        self.etranger = utilisateur("etranger", Role.GERANT, self.autre)

    def membre(self, user):
        return Membre.objects.get(user=user)

    def role(self, nom="Comptable", permissions=(DONNEES_LIRE, DONNEES_ECRIRE, DONNEES_SUPPRIMER), acteur=None):
        return roles_agence.creer(acteur or self.gerant, nom, permissions)

    def donner(self, user, role):
        roles_agence.attribuer(self.gerant, self.membre(user), role)
        return User.objects.get(pk=user.pk)


class ServiceTests(Base):
    def test_a_role_is_created_for_the_agency_of_the_manager_only(self):
        role = self.role()
        self.assertEqual((role.organisation, role.systeme), (self.agence, False))
        self.assertEqual(set(role.permissions.values_list("code", flat=True)), {DONNEES_LIRE, DONNEES_ECRIRE, DONNEES_SUPPRIMER})

    def test_only_a_manager_creates_roles(self):
        with self.assertRaises(roles_agence.RoleRefuse):
            self.role(acteur=self.collab)

    def test_sensitive_permissions_cannot_be_delegated_and_reading_is_required(self):
        for interdit in (EQUIPE_GERER, TACHES_VALIDER_SENSIBLE, TACHES_CONFIGURER):
            with self.subTest(interdit=interdit), self.assertRaises(roles_agence.RoleRefuse):
                self.role(permissions=(DONNEES_LIRE, interdit))
        with self.assertRaises(roles_agence.RoleRefuse):
            self.role(permissions=(DONNEES_ECRIRE,))
        with self.assertRaises(roles_agence.RoleRefuse):
            self.role(permissions=(DONNEES_LIRE, "inconnue.permission"))

    def test_names_are_bounded_and_unique_per_agency(self):
        self.role("Comptable")
        for mauvais in ("", "   ", "x" * 101, "comptable"):
            with self.subTest(nom=mauvais), self.assertRaises(roles_agence.RoleRefuse):
                self.role(mauvais)
        autre = roles_agence.creer(self.etranger, "Comptable", (DONNEES_LIRE,))
        self.assertEqual(autre.organisation, self.autre)

    def test_assigning_grants_exactly_the_permissions_of_the_role_and_nothing_more(self):
        user = self.donner(self.collab, self.role())
        self.assertTrue(peut(user, DONNEES_SUPPRIMER))
        self.assertFalse(peut(user, EQUIPE_GERER))
        self.assertFalse(peut(user, TACHES_VALIDER_SENSIBLE))
        self.assertFalse(peut(user, DONNEES_ECRIRE, self.autre))

    def test_a_role_without_writing_makes_a_read_only_member(self):
        user = self.donner(self.collab, self.role("Consultant", (DONNEES_LIRE,)))
        self.assertTrue(peut(user, DONNEES_LIRE))
        self.assertFalse(peut(user, DONNEES_ECRIRE))

    def test_the_profile_helper_agrees_with_peut(self):
        user = self.donner(self.collab, self.role())
        _, permissions = role_et_permissions(user)
        for code in (DONNEES_LIRE, DONNEES_ECRIRE, DONNEES_SUPPRIMER, EQUIPE_GERER, TACHES_VALIDER_SENSIBLE):
            self.assertEqual(code in permissions, peut(user, code), code)

    def test_a_role_of_another_agency_or_a_manager_target_is_refused(self):
        role_b = roles_agence.creer(self.etranger, "Chez B", (DONNEES_LIRE,))
        with self.assertRaises(roles_agence.RoleRefuse):
            roles_agence.attribuer(self.gerant, self.membre(self.collab), role_b)
        with self.assertRaises(roles_agence.RoleRefuse):
            roles_agence.attribuer(self.gerant, self.membre(self.gerant), self.role())
        with self.assertRaises(roles_agence.RoleRefuse):
            roles_agence.attribuer(self.collab, self.membre(self.collab), self.role())

    def test_a_system_role_is_never_assignable_as_an_agency_role(self):
        systeme = RoleDefini.objects.get(organisation__isnull=True, code=Role.GERANT)
        with self.assertRaises(roles_agence.RoleRefuse):
            roles_agence.attribuer(self.gerant, self.membre(self.collab), systeme)

    def test_deleting_a_role_sends_its_members_back_to_read_only(self):
        role = self.role()
        user = self.donner(self.collab, role)
        roles_agence.supprimer(self.gerant, role)
        user = User.objects.get(pk=user.pk)
        self.assertTrue(peut(user, DONNEES_LIRE))
        self.assertFalse(peut(user, DONNEES_ECRIRE))
        self.assertFalse(RoleDefini.objects.filter(pk=role.pk).exists())

    def test_choosing_a_system_role_again_clears_the_agency_role(self):
        from core import members

        self.donner(self.collab, self.role("Consultant", (DONNEES_LIRE,)))
        members.changer_role(self.membre(self.collab).pk, Role.COLLABORATEUR)
        user = User.objects.get(pk=self.collab.pk)
        self.assertIsNone(self.membre(user).role_agence)
        self.assertTrue(peut(user, DONNEES_ECRIRE))

    def test_unassigning_returns_to_read_only(self):
        self.donner(self.collab, self.role())
        roles_agence.attribuer(self.gerant, self.membre(self.collab), None)
        self.assertFalse(peut(User.objects.get(pk=self.collab.pk), DONNEES_ECRIRE))


class EnRequeteTests(Base):
    def ecrire(self):
        return self.client.post(reverse("add_classGD"), {"name": "Classeur"})

    def test_the_server_enforces_the_agency_role_on_real_writes(self):
        self.donner(self.collab, self.role("Consultant", (DONNEES_LIRE,)))
        self.client.force_login(self.collab)
        self.assertEqual(self.ecrire().status_code, 403)
        roles_agence.attribuer(self.gerant, self.membre(self.collab), self.role("Saisie", (DONNEES_LIRE, DONNEES_ECRIRE)))
        self.assertEqual(self.ecrire().status_code, 302)


class VuesTests(Base):
    def test_only_the_manager_sees_the_roles_page_and_it_lists_only_his_agency(self):
        roles_agence.creer(self.etranger, "Rôle secret B", (DONNEES_LIRE,))
        self.role("Comptable")
        self.client.force_login(self.gerant)
        page = self.client.get(reverse("equipe_roles"))
        self.assertContains(page, "Comptable")
        self.assertNotContains(page, "Rôle secret B")
        self.client.force_login(self.collab)
        self.assertEqual(self.client.get(reverse("equipe_roles")).status_code, 403)

    def test_create_assign_and_delete_through_the_pages(self):
        self.client.force_login(self.gerant)
        self.client.post(reverse("equipe_roles"), {"nom": "Saisie", "permissions": [DONNEES_LIRE, DONNEES_ECRIRE]})
        role = RoleDefini.objects.get(organisation=self.agence, nom="Saisie")
        membre = self.membre(self.collab)
        self.client.post(reverse("equipe_attribuer_role", args=[membre.pk]), {"role_agence": role.pk})
        self.assertTrue(peut(User.objects.get(pk=self.collab.pk), DONNEES_ECRIRE))
        self.client.post(reverse("equipe_supprimer_role", args=[role.pk]))
        self.assertFalse(RoleDefini.objects.filter(pk=role.pk).exists())

    def test_a_refusal_is_a_message_and_another_agency_is_a_404(self):
        self.client.force_login(self.gerant)
        reponse = self.client.post(reverse("equipe_roles"), {"nom": "Piège", "permissions": [EQUIPE_GERER, DONNEES_LIRE]})
        self.assertEqual(reponse.status_code, 302)
        self.assertFalse(RoleDefini.objects.filter(nom="Piège").exists())
        role_b = roles_agence.creer(self.etranger, "Chez B", (DONNEES_LIRE,))
        self.assertEqual(self.client.post(reverse("equipe_supprimer_role", args=[role_b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("equipe_attribuer_role", args=[self.membre(self.etranger).pk]), {}).status_code, 404)


class PanneDeBaseTests(Base):
    def test_a_database_outage_gives_a_503_on_the_role_pages(self):
        from unittest import mock

        from django.db import DatabaseError

        role = self.role()
        self.client.force_login(self.gerant)
        for cible, appel in (("core.views.roles_agence.creer", lambda: self.client.post(reverse("equipe_roles"), {"nom": "X", "permissions": [DONNEES_LIRE]})),
                             ("core.views.roles_agence.supprimer", lambda: self.client.post(reverse("equipe_supprimer_role", args=[role.pk]))),
                             ("core.views.roles_agence.attribuer", lambda: self.client.post(reverse("equipe_attribuer_role", args=[self.membre(self.collab).pk]), {}))):
            with self.subTest(cible=cible), mock.patch(cible, side_effect=DatabaseError("hors service")):
                reponse = appel()
                self.assertEqual(reponse.status_code, 503)
                self.assertNotIn("hors service", reponse.content.decode())
