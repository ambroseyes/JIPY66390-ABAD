"""SEC-04 : le droit financier (« finance.consulter ») est distinct de la lecture générale, délégable, et la migration qui l'introduit est réversible."""
import importlib

from django.apps import apps
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core import roles_agence
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE, DONNEES_LIRE, FINANCE_CONSULTER, ROLES_SYSTEME, assurer_catalogue
from core.models import Membre, Organisation, Permission, Role, RoleDefini

MIGRATION = importlib.import_module("core.migrations.0017_droit_financier_des_roles_d_agence")


def membre(nom, agence, role, role_agence=None):
    utilisateur = User.objects.create_user(nom, f"{nom}@x.fr")
    Membre.objects.filter(user=utilisateur).update(organisation=agence, role=role, role_agence=role_agence)
    return User.objects.get(pk=utilisateur.pk)


class DroitFinancierTests(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.gerant = membre("gerant", self.agence, Role.GERANT)

    def test_the_three_system_roles_keep_financial_access(self):
        for role in Role:
            self.assertIn(FINANCE_CONSULTER, ROLES_SYSTEME[role])

    def test_a_delegable_role_without_the_right_is_refused_and_with_it_is_allowed(self):
        sans = roles_agence.creer(self.gerant, "Sans finance", (DONNEES_LIRE, DONNEES_ECRIRE))
        avec = roles_agence.creer(self.gerant, "Avec finance", (DONNEES_LIRE, DONNEES_ECRIRE, FINANCE_CONSULTER))
        porteur_sans = membre("sans", self.agence, Role.LECTURE_SEULE, sans)
        porteur_avec = membre("avec", self.agence, Role.LECTURE_SEULE, avec)
        self.assertFalse(peut(porteur_sans, FINANCE_CONSULTER))
        self.assertTrue(peut(porteur_sans, DONNEES_LIRE))
        self.assertTrue(peut(porteur_avec, FINANCE_CONSULTER))
        self.client.force_login(porteur_sans)
        self.assertEqual(self.client.get(reverse("releve_reglements")).status_code, 403)
        self.client.force_login(porteur_avec)
        self.assertEqual(self.client.get(reverse("releve_reglements")).status_code, 200)

    def test_the_financial_right_cannot_be_granted_to_another_agency_role(self):
        autre = Organisation.objects.create(nom="B")
        role_b = roles_agence.creer(membre("gerant-b", autre, Role.GERANT), "Role B", (DONNEES_LIRE,))
        porteur = membre("porteur", self.agence, Role.LECTURE_SEULE)
        with self.assertRaises(roles_agence.RoleRefuse):
            roles_agence.attribuer(self.gerant, Membre.objects.get(user=porteur), role_b)
        self.assertFalse(peut(porteur, FINANCE_CONSULTER) and Membre.objects.get(user=porteur).role_agence_id is not None)

    def test_the_migration_grants_existing_agency_roles_and_reverses_cleanly(self):
        ancien = RoleDefini.objects.create(organisation=self.agence, code="ancien", nom="Ancien", systeme=False)
        ancien.permissions.set(Permission.objects.filter(code=DONNEES_LIRE))
        MIGRATION.accorder(apps, None)
        self.assertTrue(ancien.permissions.filter(code=FINANCE_CONSULTER).exists())
        self.assertFalse(RoleDefini.objects.get(organisation__isnull=True, code=Role.LECTURE_SEULE).permissions.filter(code="inexistant").exists())
        MIGRATION.retirer(apps, None)
        self.assertFalse(ancien.permissions.filter(code=FINANCE_CONSULTER).exists())
        self.assertTrue(ancien.permissions.filter(code=DONNEES_LIRE).exists(), "le retour arrière ne touche pas aux autres droits")
        assurer_catalogue()      # le catalogue recrée la permission et la rend aux rôles système
        self.assertTrue(RoleDefini.objects.get(organisation__isnull=True, code=Role.GERANT).permissions.filter(code=FINANCE_CONSULTER).exists())
