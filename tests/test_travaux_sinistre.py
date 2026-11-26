"""Module travaux : fautes de frappe des champs et dépendance circulaire sinistre <-> type d'incident.

Avant : le champ qui désigne le sinistre s'écrivait `sinsitre` (3 modèles) et la désignation `desigantion` (5 modèles) ; un
sinistre exigeait un type d'incident qui exigeait un sinistre, donc aucun des deux ne pouvait être créé seul ; supprimer un
sinistre supprimait son type d'incident, donc tous les autres sinistres de ce type ; et `str()` d'un type d'incident lisait un
champ inexistant.
Désormais : champs bien écrits (renommage sans perte), le type d'incident est un référentiel qui ne dépend plus d'un sinistre
(clé facultative, vidée si le sinistre disparaît), et un type d'incident utilisé ne peut pas être supprimé (RESTRICT).
"""
import datetime

from django.contrib.auth.models import User
from django.db import connection, transaction
from django.db.models import RestrictedError
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase, TransactionTestCase

from md_travaux.models import (FICHE_CARNET_BORD, FICHE_PHOTO, FICHE_PHOTO_SINISTRE, FICHE_SINISTRE, FICHE_TYPE_EQUIPEMENT,
                               FICHE_TYPE_INCIDENT)
from tests.factories import make

MODELS_WITH_SINISTRE_KEY = (FICHE_PHOTO_SINISTRE, FICHE_CARNET_BORD, FICHE_TYPE_INCIDENT)
MODELS_WITH_DESIGNATION = (FICHE_TYPE_EQUIPEMENT, FICHE_PHOTO_SINISTRE, FICHE_CARNET_BORD, FICHE_SINISTRE, FICHE_PHOTO)


def field_names(model):
    return {f.name for f in model._meta.get_fields()}


class FieldNameTests(SimpleTestCase):
    def test_the_sinister_key_is_spelled_correctly(self):
        for model in MODELS_WITH_SINISTRE_KEY:
            with self.subTest(modele=model.__name__):
                self.assertIn("sinistre", field_names(model))
                self.assertNotIn("sinsitre", field_names(model))

    def test_the_designation_is_spelled_correctly_everywhere(self):
        for model in MODELS_WITH_DESIGNATION:
            with self.subTest(modele=model.__name__):
                self.assertIn("designation", field_names(model))
                self.assertNotIn("desigantion", field_names(model))


class RenamedColumnsTests(TestCase):
    """Chaque modèle renommé s'enregistre et se relit : un renommage oublié dans la migration casserait la colonne."""

    def test_each_renamed_model_can_be_saved_and_read_back(self):
        alice = User.objects.create_user("alice", "alice@agence-a.fr")
        for model in (*MODELS_WITH_DESIGNATION, FICHE_TYPE_INCIDENT):
            with self.subTest(modele=model.__name__):
                objet = make(model, alice)
                self.assertTrue(model.objects.filter(pk=objet.pk).exists())
                self.assertTrue(str(model.objects.get(pk=objet.pk)))


class IncidentTypeAndSinisterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def test_an_incident_type_can_be_created_alone(self):
        incident = make(FICHE_TYPE_INCIDENT, self.alice)
        self.assertIsNone(incident.sinistre)

    def test_a_sinister_can_be_created_in_one_record(self):
        sinistre = make(FICHE_SINISTRE, self.alice)
        self.assertTrue(FICHE_TYPE_INCIDENT.objects.filter(pk=sinistre.type_incident_id).exists())

    def test_every_object_of_the_two_models_has_a_readable_text(self):
        incident = make(FICHE_TYPE_INCIDENT, self.alice, designation="Dégât des eaux")
        sinistre = make(FICHE_SINISTRE, self.alice, designation="Fuite cuisine", type_incident=incident)
        self.assertIn("Dégât des eaux", str(incident))
        self.assertIn("Fuite cuisine", str(sinistre))

    def test_an_incident_type_used_by_a_sinister_cannot_be_deleted(self):
        sinistre = make(FICHE_SINISTRE, self.alice)
        with self.assertRaises(RestrictedError), transaction.atomic():
            sinistre.type_incident.delete()
        self.assertTrue(FICHE_SINISTRE.objects.filter(pk=sinistre.pk).exists())

    def test_deleting_a_sinister_keeps_its_incident_type_and_the_other_sinisters_of_that_type(self):
        incident = make(FICHE_TYPE_INCIDENT, self.alice)
        first = make(FICHE_SINISTRE, self.alice, type_incident=incident)
        second = make(FICHE_SINISTRE, self.alice, type_incident=incident)
        FICHE_TYPE_INCIDENT.objects.filter(pk=incident.pk).update(sinistre=first)
        first.delete()
        self.assertTrue(FICHE_TYPE_INCIDENT.objects.filter(pk=incident.pk).exists())
        self.assertTrue(FICHE_SINISTRE.objects.filter(pk=second.pk).exists())
        incident.refresh_from_db()
        self.assertIsNone(incident.sinistre)

    def test_deleting_a_sinister_still_deletes_its_photos_and_log_entries(self):
        sinistre = make(FICHE_SINISTRE, self.alice)
        photo = make(FICHE_PHOTO_SINISTRE, self.alice, sinistre=sinistre)
        carnet = make(FICHE_CARNET_BORD, self.alice, sinistre=sinistre)
        sinistre.delete()
        self.assertFalse(FICHE_PHOTO_SINISTRE.objects.filter(pk=photo.pk).exists())
        self.assertFalse(FICHE_CARNET_BORD.objects.filter(pk=carnet.pk).exists())


class RenameMigrationTests(TransactionTestCase):
    """Les données existantes survivent au renommage."""

    before = [("md_travaux", "0004_restriction_des_suppressions")]
    PREFIX = "avant-travaux"

    def _fixture_teardown(self):
        pass  # le nettoyage habituel viderait le journal d'audit, protégé par PostgreSQL : on nettoie nos lignes (tearDown)

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        FICHE_SINISTRE.objects.filter(user__username__startswith=self.PREFIX).delete()
        FICHE_TYPE_INCIDENT.objects.filter(designation__startswith=self.PREFIX).delete()
        User.objects.filter(username__startswith=self.PREFIX).delete()

    def test_values_and_links_survive_the_renaming(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        loader = MigrationExecutor(connection).loader
        old = loader.project_state(list(loader.applied_migrations)).apps
        user = old.get_model("auth", "User").objects.create(username=f"{self.PREFIX}-x@agence.fr", password="!")  # noqa: S106 - marqueur Django, pas un secret
        sinistre_model = old.get_model("md_travaux", "FICHE_SINISTRE")
        incident_model = old.get_model("md_travaux", "FICHE_TYPE_INCIDENT")
        parents = {}
        for champ in ("proprietaire", "location", "bien"):
            parents[champ] = make_old_parent(old, sinistre_model, champ, user)
        with transaction.atomic():  # dépendance circulaire : la contrainte n'est vérifiée qu'à la fin du bloc
            sinistre = sinistre_model.objects.create(
                desigantion=f"{self.PREFIX} fuite", date=datetime.date(2026, 1, 1), statut="ouvert",
                nature_incident="technique", type_incident_id=0, user=user, **parents)
            incident = incident_model.objects.create(designation=f"{self.PREFIX} eau", upload="x.png", sinsitre=sinistre)
            sinistre_model.objects.filter(pk=sinistre.pk).update(type_incident=incident)

        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        nouveau = FICHE_SINISTRE.objects.get(pk=sinistre.pk)
        self.assertEqual(nouveau.designation, f"{self.PREFIX} fuite")
        self.assertEqual(FICHE_TYPE_INCIDENT.objects.get(pk=incident.pk).sinistre_id, sinistre.pk)


def make_old_parent(old, sinistre_model, champ, user):
    from tests.factories import make_old
    return make_old(old, sinistre_model._meta.get_field(champ).related_model, user)
