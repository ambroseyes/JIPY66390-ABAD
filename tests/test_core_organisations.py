"""R2.1 : agence (Organisation), membre et rôle (décision D2 : une agence par utilisateur, trois rôles).

Un compte = une organisation dont il est le gérant (reprise automatique des comptes existants).
"""
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.models import Membre, Organisation, Role
from core.services import organisation_de, reprise_des_comptes


class RolesTests(TestCase):
    def test_the_three_roles_of_decision_d2(self):
        self.assertEqual({r.value for r in Role}, {"gerant", "collaborateur", "lecture_seule"})


class AutomaticOrganisationTests(TestCase):
    def test_a_new_account_gets_its_own_organisation_as_manager(self):
        user = User.objects.create_user("alice", "alice@agence-a.fr")
        membre = Membre.objects.get(user=user)
        self.assertEqual(membre.role, Role.GERANT)
        self.assertEqual(organisation_de(user), membre.organisation)

    def test_two_accounts_get_two_distinct_organisations(self):
        a = User.objects.create_user("alice", "alice@agence-a.fr")
        b = User.objects.create_user("bob", "bob@agence-b.fr")
        self.assertNotEqual(organisation_de(a), organisation_de(b))

    def test_saving_an_existing_account_does_not_create_another_organisation(self):
        user = User.objects.create_user("alice", "alice@agence-a.fr")
        user.first_name = "Alice"
        user.save()
        self.assertEqual(Membre.objects.filter(user=user).count(), 1)
        self.assertEqual(Organisation.objects.count(), 1)


class OnePerUserTests(TestCase):
    def test_a_user_can_belong_to_two_organisations_but_only_once_to_each(self):
        """IAM-3 : l'ancienne règle « une agence par compte » est levée ; il reste une seule adhésion par couple (compte, agence)."""
        user = User.objects.create_user("alice", "alice@agence-a.fr")
        other = Organisation.objects.create(nom="Autre agence")
        Membre.objects.create(user=user, organisation=other, role=Role.COLLABORATEUR)
        self.assertEqual(Membre.objects.filter(user=user).count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membre.objects.create(user=user, organisation=other, role=Role.LECTURE_SEULE)

    def test_organisation_de_is_none_for_an_anonymous_user(self):
        from django.contrib.auth.models import AnonymousUser
        self.assertIsNone(organisation_de(AnonymousUser()))


class TakeOverOfExistingAccountsTests(TestCase):
    """La migration de reprise : chaque compte déjà présent reçoit son organisation (D3 : aucune donnée à conserver,
    mais la reprise doit rester correcte et rejouable)."""

    def test_accounts_without_organisation_get_one(self):
        users = [User.objects.create_user(n, f"{n}@agence.fr") for n in ("a", "b", "c")]
        Membre.objects.all().delete()
        Organisation.objects.all().delete()
        created = reprise_des_comptes()
        self.assertEqual(created, 3)
        for user in users:
            self.assertEqual(Membre.objects.get(user=user).role, Role.GERANT)

    def test_the_takeover_is_idempotent(self):
        User.objects.create_user("a", "a@agence.fr")
        self.assertEqual(reprise_des_comptes(), 0)  # déjà créé par le signal
        self.assertEqual(Membre.objects.count(), 1)

    def test_the_organisation_takes_a_readable_name(self):
        user = User.objects.create_user("alice", "alice@agence-a.fr")
        self.assertTrue(organisation_de(user).nom.strip())


class TakeOverMigrationTests(TestCase):
    """La fonction de la migration tourne sur les modèles *historiques* : ils n'ont pas les méthodes du code courant
    (get_username, get_full_name...). Un test sur le service ne suffit donc pas à valider la migration."""

    def test_the_migration_function_works_on_historical_models(self):
        import importlib
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor

        migration = importlib.import_module("core.migrations.0002_reprise_des_comptes")
        apps = MigrationExecutor(connection).loader.project_state([("core", "0001_initial")]).apps
        historical_user = apps.get_model("auth", "User")
        historical_membre = apps.get_model("core", "Membre")
        historical_user.objects.create(username="marie@agence.fr", first_name="Marie", last_name="D", password="!")  # noqa: S106 - marqueur Django de mot de passe inutilisable, pas un secret
        historical_user.objects.create(username="paul", password="!")  # noqa: S106 - marqueur Django de mot de passe inutilisable, pas un secret
        migration.reprise(apps, None)
        self.assertEqual(historical_membre.objects.filter(user__username__in=["marie@agence.fr", "paul"], role="gerant").count(), 2)
        migration.reprise(apps, None)  # rejouable
        self.assertEqual(historical_membre.objects.filter(user__username__in=["marie@agence.fr", "paul"]).count(), 2)


class NoAutomaticAgencyOptOutTests(TestCase):
    """Un compte peut être créé sans agence automatique (jeu de démo : l'agence est choisie, jamais créée puis jetée)."""

    def test_the_opt_out_attribute_prevents_the_automatic_agency(self):
        user = User(username="demo-sans-agence", email="demo-sans-agence@demo.example")
        user.sans_agence_automatique = True
        user.save()
        self.assertFalse(Membre.objects.filter(user=user).exists())
        self.assertEqual(Organisation.objects.count(), 0)

    def test_the_default_behaviour_is_unchanged(self):
        user = User.objects.create_user("normal", "normal@agence.fr")
        self.assertTrue(Membre.objects.filter(user=user, role=Role.GERANT).exists())

