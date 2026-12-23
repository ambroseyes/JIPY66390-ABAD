"""SEC-13 : l'administration est deny-by-default, bornée, journalisée, à session courte ; aucune élévation de privilège."""
import secrets
import time
from unittest import mock

from django.contrib.auth.models import Group, Permission, User
from django.test import TestCase, override_settings
from django.urls import reverse

from audit.models import AuditEvent
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from tests.factories import make


def _staff(nom, mot_de_passe, *, superuser=False, permissions=()):
    user = User.objects.create_user(nom, f"{nom}@agence.fr", mot_de_passe, is_staff=True, is_superuser=superuser)
    for codename in permissions:
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user


class AdministrationBase(TestCase):
    def setUp(self):
        self.mot_de_passe = secrets.token_urlsafe(16)


class PerimetreTests(AdministrationBase):
    def test_a_non_superuser_staff_member_does_not_see_other_agencies_records(self):
        """Un membre du personnel muni de la permission « voir » ne lit pas les fiches d'une agence qui n'est pas la sienne."""
        proprietaire = User.objects.create_user("autre", "autre@agence.fr", self.mot_de_passe)
        make(FICHE_CLASSE_COMPTABLE, proprietaire)
        staff = _staff("staff", self.mot_de_passe, permissions=["view_fiche_classe_comptable"])
        self.client.force_login(staff)
        reponse = self.client.get(reverse("admin:md_cptable_fiche_classe_comptable_changelist"))
        visibles = reponse.context["cl"].result_count if reponse.status_code == 200 else 0
        self.assertEqual(visibles, 0, "des fiches d'une autre agence sont visibles dans l'administration")


class ElevationDePrivilegeTests(AdministrationBase):
    def test_a_staff_member_with_change_user_cannot_make_a_colleague_staff_or_member_of_a_group(self):
        """La permission « modifier un utilisateur » ne suffit pas à fabriquer un compte privilégié."""
        staff = _staff("gestionnaire", self.mot_de_passe, permissions=["change_user", "view_user"])
        cible = User.objects.create_user("cible", "cible@agence.fr", self.mot_de_passe)
        groupe = Group.objects.create(name="puissant")
        self.client.force_login(staff)
        donnees = {"username": cible.username, "password": cible.password, "is_active": "on", "is_staff": "on",
                   "groups": [groupe.pk], "last_login_0": "", "last_login_1": "", "date_joined_0": "2026-01-01",
                   "date_joined_1": "00:00:00"}
        self.client.post(reverse("admin:auth_user_change", args=[cible.pk]), donnees)
        cible.refresh_from_db()
        self.assertFalse(cible.is_staff, "un gestionnaire a donné is_staff à un compte")
        self.assertFalse(cible.groups.exists(), "un gestionnaire a ajouté un compte à un groupe")


class ActionsGroupeesTests(AdministrationBase):
    def test_a_staff_member_cannot_bulk_delete_other_agencies_records(self):
        proprietaire = User.objects.create_user("autre", "autre@agence.fr", self.mot_de_passe)
        fiche = make(FICHE_CLASSE_COMPTABLE, proprietaire)
        staff = _staff("staff", self.mot_de_passe, permissions=["view_fiche_classe_comptable", "delete_fiche_classe_comptable"])
        self.client.force_login(staff)
        self.client.post(reverse("admin:md_cptable_fiche_classe_comptable_changelist"),
                         {"action": "delete_selected", "_selected_action": [fiche.pk], "post": "yes"})
        self.assertTrue(FICHE_CLASSE_COMPTABLE.objects.filter(pk=fiche.pk).exists(), "suppression en masse d'une fiche d'une autre agence")


class SessionAdministrativeTests(AdministrationBase):
    def test_the_admin_session_expires_after_fifteen_minutes_of_inactivity(self):
        superuser = _staff("root", self.mot_de_passe, superuser=True)
        self.client.force_login(superuser)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)
        futur = time.time() + 16 * 60
        with mock.patch("time.time", return_value=futur):
            reponse = self.client.get(reverse("admin:index"))
        self.assertEqual(reponse.status_code, 302, "la session administrative a survécu à 16 minutes d'inactivité")


class JournalAdministrationTests(AdministrationBase):
    def test_an_admin_change_is_recorded_in_the_audit_trail(self):
        superuser = _staff("root", self.mot_de_passe, superuser=True)
        cible = User.objects.create_user("cible", "cible@agence.fr", self.mot_de_passe)
        self.client.force_login(superuser)
        avant = AuditEvent.objects.count()
        self.client.post(reverse("admin:auth_user_delete", args=[cible.pk]), {"post": "yes"})
        self.assertGreater(AuditEvent.objects.count(), avant, "aucune trace d'une action d'administration")


class MfaObligatoireTests(AdministrationBase):
    @override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True)
    def test_a_superuser_without_mfa_is_refused_the_admin_when_mfa_is_required(self):
        superuser = _staff("root", self.mot_de_passe, superuser=True)
        self.client.force_login(superuser)
        reponse = self.client.get(reverse("admin:index"))
        self.assertEqual(reponse.status_code, 302, "l'administration s'ouvre sans second facteur")
        self.assertNotIn(reverse("admin:login"), reponse["Location"])
