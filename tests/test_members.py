"""D9 (reste) : le gérant gère les membres : rôle, promotion, retrait d'accès. Jamais de perte de données.

Retirer l'accès = DÉSACTIVER le compte (réversible). On ne supprime ni le compte ni son appartenance : les fiches
qu'il a créées restent visibles de l'agence, et la piste d'audit garde son acteur.
"""
import secrets

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.authentication import EmailAuthBackend
from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from tests.factories import make, objects_in


def member(name, organisation, role=Role.COLLABORATEUR):
    user = User.objects.create_user(name, f"{name}@agence.fr")
    Membre.objects.filter(user=user).update(organisation=organisation, role=role)
    return user


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.chef = User.objects.create_user("chef", "chef@agence.fr")  # gérant par défaut, agence automatique
        self.org = self.chef.membre.organisation
        self.collab = member("collab", self.org)
        self.lecteur = member("lecteur", self.org, Role.LECTURE_SEULE)
        self.autre_chef = User.objects.create_user("autre-chef", "autre-chef@agence.fr")  # autre agence

    def role_url(self, user):
        return reverse("equipe_changer_role", args=[user.membre.pk])

    def deactivate_url(self, user):
        return reverse("equipe_desactiver_membre", args=[user.membre.pk])

    def reactivate_url(self, user):
        return reverse("equipe_reactiver_membre", args=[user.membre.pk])

    def set_role(self, actor, target, role):
        self.client.force_login(actor)
        return self.client.post(self.role_url(target), {"role": role})

    def role_of(self, user):
        return Membre.objects.get(user=user).role


class AuthenticationBackendTests(TestCase):
    """Sans ces garde-fous, désactiver un compte n'empêcherait ni la connexion ni la session en cours."""

    def setUp(self):
        self.password = secrets.token_urlsafe(16)
        self.user = User.objects.create_user("marie", "marie@agence.fr", self.password)
        self.backend = EmailAuthBackend()

    def test_an_active_user_authenticates_by_email(self):
        self.assertEqual(self.backend.authenticate(None, username="marie@agence.fr", password=self.password), self.user)

    def test_an_inactive_user_cannot_authenticate_by_email(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertIsNone(self.backend.authenticate(None, username="marie@agence.fr", password=self.password))

    def test_an_inactive_user_is_not_returned_for_an_existing_session(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertIsNone(self.backend.get_user(self.user.pk))

    def test_missing_credentials_are_refused_not_crashing(self):
        for username, password in ((None, None), ("marie@agence.fr", None), (None, self.password), ("", "")):
            with self.subTest(username=username, password=password):
                self.assertIsNone(self.backend.authenticate(None, username=username, password=password))

    def test_a_missing_or_unknown_user_id_returns_nothing(self):
        for user_id in (None, 0, 10 ** 9):
            with self.subTest(user_id=user_id):
                self.assertIsNone(self.backend.get_user(user_id))

    def test_duplicate_addresses_refuse_the_login_instead_of_crashing(self):
        """L'unicité de l'e-mail n'est pas garantie en base (SEC-12) : mieux vaut refuser que lever une erreur 500."""
        User.objects.create(username="marie-bis", email="marie@agence.fr")
        self.assertIsNone(self.backend.authenticate(None, username="marie@agence.fr", password=self.password))


class RoleChangeTests(Base):
    def test_the_manager_changes_a_role_and_it_is_audited_without_personal_data(self):
        response = self.set_role(self.chef, self.collab, Role.LECTURE_SEULE)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.role_of(self.collab), Role.LECTURE_SEULE)
        event = AuditEvent.objects.get(action=Action.ROLE_MODIFIE)
        self.assertEqual((event.acteur_id, event.organisation_id, event.objet_type, event.objet_id),
                         (self.chef.pk, self.org.pk, "membre", str(self.collab.membre.pk)))
        self.assertEqual(event.details, {"ancien_role": Role.COLLABORATEUR, "nouveau_role": Role.LECTURE_SEULE})
        self.assertNotIn("collab@agence.fr", str(list(AuditEvent.objects.values_list("details", "objet_id"))))

    def test_a_role_change_takes_effect_on_the_next_request(self):
        self.set_role(self.chef, self.lecteur, Role.COLLABORATEUR)
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.post(reverse("add_classe_comptable"), {"designation": "X"}).status_code, 302)

    def test_only_the_manager_can_change_roles(self):
        for actor in (self.collab, self.lecteur):
            with self.subTest(acteur=actor.username):
                self.assertEqual(self.set_role(actor, self.lecteur, Role.GERANT).status_code, 403)
        self.assertEqual(self.role_of(self.lecteur), Role.LECTURE_SEULE)

    def test_another_agency_manager_gets_a_404(self):
        self.assertEqual(self.set_role(self.autre_chef, self.collab, Role.GERANT).status_code, 404)
        self.assertEqual(self.role_of(self.collab), Role.COLLABORATEUR)

    def test_an_unknown_role_is_refused(self):
        for role in ("super-admin", "", "GERANT "):
            with self.subTest(role=role):
                self.assertEqual(self.set_role(self.chef, self.collab, role).status_code, 200)
        self.assertEqual(self.role_of(self.collab), Role.COLLABORATEUR)

    def test_a_request_without_any_role_is_refused(self):
        self.client.force_login(self.chef)
        response = self.client.post(self.role_url(self.collab), {})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.role_of(self.collab), Role.COLLABORATEUR)

    def test_a_user_without_an_agency_cannot_manage_anyone(self):
        orphan = User.objects.create_user("orphelin", "orphelin@agence.fr")
        Membre.objects.filter(user=orphan).delete()
        self.client.force_login(orphan)
        self.assertEqual(self.client.post(self.role_url(self.collab), {"role": Role.GERANT}).status_code, 403)
        self.assertEqual(self.role_of(self.collab), Role.COLLABORATEUR)

    def test_an_unknown_member_is_a_404(self):
        self.client.force_login(self.chef)
        self.assertEqual(self.client.post(reverse("equipe_changer_role", args=[10 ** 9]), {"role": Role.GERANT}).status_code, 404)
        self.assertEqual(self.client.post(reverse("equipe_desactiver_membre", args=[10 ** 9])).status_code, 404)

    def test_role_change_is_post_only(self):
        self.client.force_login(self.chef)
        self.assertEqual(self.client.get(self.role_url(self.collab)).status_code, 405)

    def test_promoting_a_member_to_manager_lets_them_manage_the_team(self):
        self.set_role(self.chef, self.collab, Role.GERANT)
        self.client.force_login(self.collab)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 200)
        self.assertEqual(self.set_role(self.collab, self.lecteur, Role.COLLABORATEUR).status_code, 302)

    def test_the_last_manager_cannot_be_demoted(self):
        response = self.set_role(self.chef, self.chef, Role.COLLABORATEUR)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dernier gérant")
        self.assertEqual(self.role_of(self.chef), Role.GERANT)

    def test_a_manager_can_step_down_when_another_active_manager_remains(self):
        self.set_role(self.chef, self.collab, Role.GERANT)
        self.assertEqual(self.set_role(self.chef, self.chef, Role.COLLABORATEUR).status_code, 302)
        self.assertEqual(self.role_of(self.chef), Role.COLLABORATEUR)

    def test_a_deactivated_manager_does_not_count_as_a_remaining_manager(self):
        self.set_role(self.chef, self.collab, Role.GERANT)
        User.objects.filter(pk=self.collab.pk).update(is_active=False)
        response = self.set_role(self.chef, self.chef, Role.COLLABORATEUR)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.role_of(self.chef), Role.GERANT)

    def test_an_unchanged_role_is_not_audited(self):
        self.set_role(self.chef, self.collab, Role.COLLABORATEUR)
        self.assertFalse(AuditEvent.objects.filter(action=Action.ROLE_MODIFIE).exists())


class AccessRevocationTests(Base):
    def test_deactivating_a_member_keeps_the_account_the_membership_and_the_data(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.collab)
        self.client.force_login(self.chef)
        self.assertEqual(self.client.post(self.deactivate_url(self.collab)).status_code, 302)
        self.collab.refresh_from_db()
        self.assertFalse(self.collab.is_active)
        self.assertEqual(Membre.objects.get(user=self.collab).organisation, self.org)
        page = self.client.get(reverse("list_classe_comptable"))
        self.assertTrue(any(type(o) is FICHE_CLASSE_COMPTABLE and o.pk == classe.pk for o in objects_in(page.context)),
                        "les fiches créées par le membre doivent rester visibles de l'agence")

    def test_a_deactivated_member_loses_the_session_and_cannot_log_in_again(self):
        password = secrets.token_urlsafe(16)
        self.collab.set_password(password)
        self.collab.save()
        self.client.force_login(self.collab)
        self.assertEqual(self.client.get(reverse("index_annones")).status_code, 200)
        User.objects.filter(pk=self.collab.pk).update(is_active=False)
        self.assertEqual(self.client.get(reverse("index_annones")).status_code, 302, "la session doit tomber")
        fresh = self.client_class()
        response = fresh.post(reverse("accounts_login"), {"email": "collab@agence.fr", "password": password})
        self.assertEqual(response.status_code, 200)  # réaffiche la page : connexion refusée
        self.assertNotIn("_auth_user_id", fresh.session)

    def test_the_deactivation_is_audited(self):
        self.client.force_login(self.chef)
        self.client.post(self.deactivate_url(self.collab))
        event = AuditEvent.objects.get(action=Action.MEMBRE_DESACTIVE)
        self.assertEqual((event.acteur_id, event.objet_id), (self.chef.pk, str(self.collab.membre.pk)))

    def test_a_member_can_be_reactivated(self):
        self.client.force_login(self.chef)
        self.client.post(self.deactivate_url(self.collab))
        self.assertEqual(self.client.post(self.reactivate_url(self.collab)).status_code, 302)
        self.collab.refresh_from_db()
        self.assertTrue(self.collab.is_active)
        self.assertTrue(AuditEvent.objects.filter(action=Action.MEMBRE_REACTIVE).exists())

    def test_the_manager_cannot_deactivate_themself(self):
        self.client.force_login(self.chef)
        response = self.client.post(self.deactivate_url(self.chef))
        self.assertEqual(response.status_code, 200)
        self.chef.refresh_from_db()
        self.assertTrue(self.chef.is_active)

    def test_a_manager_cannot_deactivate_themself_even_when_another_manager_exists(self):
        """Isole la règle d'auto-désactivation : la règle du dernier gérant ne peut pas refuser ici."""
        self.set_role(self.chef, self.collab, Role.GERANT)
        self.client.force_login(self.chef)
        response = self.client.post(self.deactivate_url(self.chef))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "propre accès")
        self.assertNotContains(response, "dernier gérant")
        self.chef.refresh_from_db()
        self.assertTrue(self.chef.is_active)
        self.assertFalse(AuditEvent.objects.filter(action=Action.MEMBRE_DESACTIVE).exists())

    def test_the_last_active_manager_cannot_be_deactivated(self):
        self.set_role(self.chef, self.collab, Role.GERANT)
        self.client.force_login(self.chef)
        self.client.post(self.deactivate_url(self.collab))   # reste un seul gérant actif : chef
        self.client.force_login(self.collab)                  # désactivé : session morte
        self.assertEqual(self.client.post(self.deactivate_url(self.chef)).status_code, 302)  # redirigé vers la connexion
        self.chef.refresh_from_db()
        self.assertTrue(self.chef.is_active)

    def test_only_the_manager_of_the_same_agency_can_revoke(self):
        self.client.force_login(self.collab)
        self.assertEqual(self.client.post(self.deactivate_url(self.lecteur)).status_code, 403)
        self.client.force_login(self.autre_chef)
        self.assertEqual(self.client.post(self.deactivate_url(self.lecteur)).status_code, 404)
        self.lecteur.refresh_from_db()
        self.assertTrue(self.lecteur.is_active)

    def test_revocation_is_post_only(self):
        self.client.force_login(self.chef)
        self.assertEqual(self.client.get(self.deactivate_url(self.collab)).status_code, 405)
        self.assertEqual(self.client.get(self.reactivate_url(self.collab)).status_code, 405)


class TeamPageTests(Base):
    def test_the_page_lists_roles_and_status_of_the_own_agency_only(self):
        User.objects.filter(pk=self.lecteur.pk).update(is_active=False)
        self.client.force_login(self.chef)
        page = self.client.get(reverse("equipe_membres"))
        self.assertContains(page, "collab@agence.fr")
        self.assertContains(page, "lecteur@agence.fr")
        self.assertContains(page, "désactivé")
        self.assertNotContains(page, "autre-chef@agence.fr")
        self.assertContains(page, self.role_url(self.collab))
        self.assertContains(page, self.deactivate_url(self.collab))
        self.assertContains(page, self.reactivate_url(self.lecteur))


class MemberDisappearsMeanwhileTests(Base):
    """Le membre peut disparaître (compte supprimé dans l'administration) entre la vérification de la vue et le service."""

    def test_a_vanished_member_is_a_404_not_a_500(self):
        from unittest import mock
        self.client.force_login(self.chef)
        cases = {
            "changer_role": (self.role_url(self.collab), {"role": Role.LECTURE_SEULE}),
            "desactiver": (self.deactivate_url(self.collab), {}),
            "reactiver": (self.reactivate_url(self.collab), {}),
        }
        for service, (url, data) in cases.items():
            with self.subTest(service=service), \
                    mock.patch(f"core.views.members.{service}", side_effect=Membre.DoesNotExist):
                self.assertEqual(self.client.post(url, data).status_code, 404)
