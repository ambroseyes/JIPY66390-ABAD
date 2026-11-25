"""B3 : documents (GED) et clés `DO_NOTHING`.

F1  un document sans classeur gardait « propriétaire : aucun » après la migration 0002 et devenait invisible ;
F2  le nom d'un document était unique pour toute la plateforme (collision entre agences, divulgation de l'existence d'un
    document d'une autre agence) ;
F3  vingt clés `DO_NOTHING` laissaient la base décider : une suppression laissait des références orphelines, refusées
    seulement à la validation de la transaction (erreur 500). Elles refusent désormais (RESTRICT) dès la suppression.
"""
import datetime
import logging
import shutil
import tempfile
from unittest import mock

from django.apps import apps as django_apps
from django.contrib.auth.models import User
from django.db import IntegrityError, connection, models, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import RestrictedError
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from core.models import Membre, Role
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_travaux.models import FICHE_SINISTRE, FICHE_TYPE_INCIDENT
from tests.factories import make, make_old
from tests.test_ged import GedBase

NAME = "Bail Dupont"

# (modèle enfant, champ) : les clés qui valaient DO_NOTHING avant B3, plus l'immeuble des documents (CASCADE : supprimer un
# immeuble supprimait en silence ses documents).
FORMER_DO_NOTHING = [
    ("md_GED.FICHE_DOCUMENT", "classeur"),
    ("md_GED.FICHE_DOCUMENT", "bien"),
    ("md_GED.FICHE_DOCUMENT", "copropriete"),
    ("md_GED.FICHE_DOCUMENT", "proprietaire"),
    ("md_GED.FICHE_DOCUMENT", "contact"),
    ("md_GED.FICHE_DOCUMENT", "bail"),
    ("md_GED.FICHE_DOCUMENT", "autre_user"),
    ("md_GED.FICHE_DOCUMENT", "immeuble"),
    ("md_travaux.FICHE_SINISTRE", "proprietaire"),
    ("md_travaux.FICHE_SINISTRE", "location"),
    ("md_travaux.FICHE_SINISTRE", "bien"),
    ("md_travaux.FICHE_DOSSIER_TRAVAUX", "type_travaux"),
    ("md_travaux.FICHE_DOSSIER_TRAVAUX", "proprietaire"),
    ("md_travaux.FICHE_DOSSIER_TRAVAUX", "location"),
    ("md_travaux.FICHE_DOSSIER_TRAVAUX", "bien"),
    ("md_travaux.FICHE_AUTRE_INFOS", "artisan"),
    ("md_travaux.FICHE_AUTRE_INFOS", "sinistre"),
    ("md_travaux.FICHE_PROPOSITION_TRAVAUX", "fournisseur"),
    ("md_travaux.FICHE_PROPOSITION_SINISTRE", "fournisseur"),
    ("md_travaux.FICHE_DEMANDE_AVIS_SINISTRE", "fournisseur"),
    ("md_travaux.FICHE_DEMANDE_AVIS_TRAVAUX", "fournisseur"),
]
PROJECT_APPS = ("accounts", "core", "audit")
PLACEHOLDER_KEY = 0  # clé provisoire : la contrainte de clé étrangère n'est vérifiée qu'à la fin de la transaction


def make_sinistre(owner):
    """Un sinistre exige un type d'incident qui exige un sinistre (dépendance circulaire du modèle) : on la casse en deux temps."""
    sinistre = make(FICHE_SINISTRE, owner, type_incident_id=PLACEHOLDER_KEY)
    incident = make(FICHE_TYPE_INCIDENT, owner, sinsitre=sinistre)  # sic : le champ s'écrit ainsi dans le modèle
    FICHE_SINISTRE.objects.filter(pk=sinistre.pk).update(type_incident=incident)
    sinistre.refresh_from_db()
    return sinistre


def make_with_sinistre_cycle_broken(model, owner):
    """`make`, avec le sinistre fabriqué à part partout où il est exigé."""
    if model is FICHE_SINISTRE:
        return make_sinistre(owner)
    required = [f.name for f in model._meta.concrete_fields
                if f.is_relation and f.related_model is FICHE_SINISTRE and not (f.null or f.blank)]
    return make(model, owner, **{name: make_sinistre(owner) for name in required})


class DocumentNameTests(GedBase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.colleague = User.objects.create_user("carole", "carole@agence-a.fr")
        Membre.objects.filter(user=self.colleague).update(organisation=self.alice.membre.organisation, role=Role.COLLABORATEUR)

    def test_two_agencies_can_use_the_same_document_name(self):
        self.as_user(self.alice)
        self.assertEqual(self.upload(name=NAME).status_code, 302)
        self.as_user(self.bob)
        self.assertEqual(self.upload(name=NAME).status_code, 302)
        self.assertEqual(FICHE_DOCUMENT.objects.filter(name=NAME).count(), 2)

    def test_a_name_used_by_another_agency_is_not_disclosed(self):
        self.as_user(self.alice)
        self.upload(name=NAME)
        self.as_user(self.bob)
        response = self.upload(name=NAME)
        self.assertEqual(response.status_code, 302, "aucun refus : rien n'indique que ce nom existe ailleurs")

    def test_a_colleague_cannot_reuse_a_name_of_the_same_agency(self):
        self.as_user(self.alice)
        self.upload(name=NAME)
        self.as_user(self.colleague)
        response = self.upload(name=NAME)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dans votre agence")
        self.assertEqual(FICHE_DOCUMENT.objects.filter(name=NAME).count(), 1)

    def test_renaming_to_an_existing_name_is_refused_but_keeping_the_own_name_is_fine(self):
        self.as_user(self.alice)
        self.upload(name="Premier")
        self.upload(name="Second")
        second = FICHE_DOCUMENT.objects.get(name="Second")
        url = reverse("update_docGD", args=[second.pk])
        self.assertEqual(self.client.post(url, {"name": "Premier"}).status_code, 200)
        second.refresh_from_db()
        self.assertEqual(second.name, "Second")
        self.assertEqual(self.client.post(url, {"name": "Second", "document_interne": "on"}).status_code, 302)

    def test_an_empty_or_blank_name_is_refused(self):
        self.as_user(self.alice)
        for nom in ("", "   "):
            with self.subTest(nom=repr(nom)):
                self.assertEqual(self.upload(name=nom).status_code, 200)
        self.assertFalse(FICHE_DOCUMENT.objects.exists())

    def test_the_name_length_limit_is_exact_and_a_longer_name_is_a_form_error(self):
        self.as_user(self.alice)
        self.assertEqual(self.upload(name="n" * 200).status_code, 302)
        self.assertEqual(self.upload(name="m" * 201).status_code, 200)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 1)

    def test_a_document_with_no_class_and_no_link_is_still_listed_for_its_owner(self):
        self.as_user(self.alice)
        self.upload(name=NAME)
        document = FICHE_DOCUMENT.objects.get(name=NAME)
        self.assertEqual((document.user_id, document.classeur_id, document.proprietaire_id), (self.alice.pk, None, None))
        self.assertContains(self.client.get(reverse("list_docGD")), NAME)

    def test_the_database_refuses_a_duplicate_name_for_the_same_account(self):
        FICHE_DOCUMENT.objects.create(user=self.alice, name=NAME, fichier="moduleGED/a.pdf")
        with self.assertRaises(IntegrityError), transaction.atomic():
            FICHE_DOCUMENT.objects.create(user=self.alice, name=NAME, fichier="moduleGED/b.pdf")

    def test_the_database_allows_the_same_name_for_two_accounts(self):
        FICHE_DOCUMENT.objects.create(user=self.alice, name=NAME, fichier="moduleGED/a.pdf")
        FICHE_DOCUMENT.objects.create(user=self.bob, name=NAME, fichier="moduleGED/b.pdf")
        self.assertEqual(FICHE_DOCUMENT.objects.filter(name=NAME).count(), 2)


MEDIA_ROOT_OF_TESTS = tempfile.mkdtemp(prefix="abad-test-b3-media-")


def tearDownModule():
    shutil.rmtree(MEDIA_ROOT_OF_TESTS, ignore_errors=True)


@override_settings(MEDIA_ROOT=MEDIA_ROOT_OF_TESTS)  # la fabrique crée de vrais fichiers : jamais dans le dossier du dépôt
class DeletionIsRefusedWhileReferencedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def test_no_foreign_key_of_the_project_leaves_the_decision_to_the_database(self):
        restants = [f"{m._meta.label}.{f.name}" for m in django_apps.get_models()
                    if m._meta.app_label.startswith("md_") or m._meta.app_label in PROJECT_APPS
                    for f in m._meta.concrete_fields
                    if f.is_relation and f.remote_field.on_delete is models.DO_NOTHING]
        self.assertEqual(restants, [])

    def test_deleting_a_referenced_object_is_refused_for_each_former_do_nothing_key(self):
        for label, name in FORMER_DO_NOTHING:
            with self.subTest(cle=f"{label}.{name}"):
                child_model = django_apps.get_model(label)
                field = child_model._meta.get_field(name)
                parent = make_with_sinistre_cycle_broken(field.related_model, self.alice)
                child = make_with_sinistre_cycle_broken(child_model, self.alice)
                child_model.objects.filter(pk=child.pk).update(**{name: parent})
                with self.assertRaises(RestrictedError), transaction.atomic():
                    parent.delete()
                self.assertTrue(type(parent).objects.filter(pk=parent.pk).exists())
                self.assertTrue(child_model.objects.filter(pk=child.pk).exists())

    def test_deleting_a_whole_account_still_works_with_linked_documents(self):
        classeur = make(FICHE_CLASSEUR, self.alice)
        proprietaire = make(FICHE_PROPRIETAIRE_locat, self.alice)
        document = make(FICHE_DOCUMENT, self.alice)
        FICHE_DOCUMENT.objects.filter(pk=document.pk).update(classeur=classeur, proprietaire=proprietaire)
        self.alice.delete()
        self.assertFalse(FICHE_DOCUMENT.objects.exists())
        self.assertFalse(FICHE_CLASSEUR.objects.exists())

    def test_the_class_deletion_page_explains_instead_of_failing_when_a_document_appears_after_the_check(self):
        classeur = make(FICHE_CLASSEUR, self.alice)
        document = make(FICHE_DOCUMENT, self.alice)
        FICHE_DOCUMENT.objects.filter(pk=document.pk).update(classeur=classeur)
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False
        no_document_seen = mock.MagicMock()
        no_document_seen.objects.filter.return_value.count.return_value = 0
        with mock.patch("md_GED.views.FICHE_DOCUMENT", no_document_seen), \
                self.assertLogs("md_GED.views", level="ERROR"):
            response = self.client.post(reverse("supprimer_classGD", args=[classeur.pk]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(FICHE_CLASSEUR.objects.filter(pk=classeur.pk).exists())
        self.assertTrue(FICHE_DOCUMENT.objects.filter(pk=document.pk).exists())

    def test_the_administration_site_refuses_the_deletion_cleanly(self):
        staff = User.objects.create_superuser("admin", "admin@agence-a.fr", None)  # connexion forcée : aucun mot de passe nécessaire
        classeur = make(FICHE_CLASSEUR, self.alice)
        document = make(FICHE_DOCUMENT, self.alice)
        FICHE_DOCUMENT.objects.filter(pk=document.pk).update(classeur=classeur)
        self.client.force_login(staff)
        self.client.raise_request_exception = False
        url = reverse("admin:md_GED_fiche_classeur_delete", args=[classeur.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertNotEqual(self.client.post(url, {"post": "yes"}).status_code, 500)
        self.assertTrue(FICHE_CLASSEUR.objects.filter(pk=classeur.pk).exists())
        self.assertTrue(FICHE_DOCUMENT.objects.filter(pk=document.pk).exists())


class OwnerRecoveryTests(TransactionTestCase):
    """Un document sans classeur reçoit son propriétaire du propriétaire ou du bail auquel il est lié, si tous concordent."""

    before = [("md_GED", "0003_stockage_prive")]
    PREFIX = "avant-ged"

    def _fixture_teardown(self):
        # Le nettoyage habituel d'un TransactionTestCase vide aussi le journal d'audit, que PostgreSQL protège : on
        # supprime donc ici seulement les lignes de ce test (tearDown).
        pass

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        # Les documents d'abord : un document SANS propriétaire n'est pas emporté par la suppression du compte, et RESTRICT
        # refuse alors de supprimer le propriétaire ou le bail auquel il est lié (le comportement voulu).
        FICHE_DOCUMENT.objects.filter(name__in=self.CASES).delete()
        User.objects.filter(username__startswith=self.PREFIX).delete()

    CASES = ("par le proprietaire", "par le bail", "les deux concordent", "conflit", "aucun lien")

    def test_owner_is_inferred_only_when_every_link_agrees_and_the_rest_is_reported(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        # État de TOUTES les migrations encore appliquées (md_locative est resté à jour dans la base : un état réduit à
        # md_GED 0003 ignorerait ses colonnes récentes et l'insertion échouerait).
        loader = MigrationExecutor(connection).loader
        old = loader.project_state(list(loader.applied_migrations)).apps
        user_model = old.get_model("auth", "User")
        x = user_model.objects.create(username=f"{self.PREFIX}-x@agence.fr", password="!")  # noqa: S106 - marqueur Django, pas un secret
        y = user_model.objects.create(username=f"{self.PREFIX}-y@agence.fr", password="!")  # noqa: S106 - marqueur Django, pas un secret
        proprio = old.get_model("md_locative", "FICHE_PROPRIETAIRE_locat")
        bail = old.get_model("md_locative", "FICHE_CONTRAT_BAIL_locat")
        document = old.get_model("md_GED", "FICHE_DOCUMENT")
        proprio_x = make_old(old, proprio, x, user=x, name="Px", email="px@exemple.test")
        bail_x = make_old(old, bail, x, user=x, designation="Bx")
        bail_y = make_old(old, bail, y, user=y, designation="By")
        cases = dict(zip(self.CASES, (
            {"proprietaire": proprio_x},
            {"bail": bail_x},
            {"proprietaire": proprio_x, "bail": bail_x},
            {"proprietaire": proprio_x, "bail": bail_y},
            {},
        ), strict=True))
        for nom, liens in cases.items():
            make_old(old, document, x, name=nom, user=None, **liens)

        executor = MigrationExecutor(connection)
        with self.assertLogs("md_GED.migrations", level=logging.WARNING) as journal:
            executor.migrate(executor.loader.graph.leaf_nodes())
        owners = {d.name: d.user_id for d in FICHE_DOCUMENT.objects.all()}
        x_id = User.objects.get(username=f"{self.PREFIX}-x@agence.fr").pk
        self.assertEqual(owners["par le proprietaire"], x_id)
        self.assertEqual(owners["par le bail"], x_id)
        self.assertEqual(owners["les deux concordent"], x_id)
        self.assertIsNone(owners["conflit"])
        self.assertIsNone(owners["aucun lien"])
        texte = "\n".join(journal.output)
        self.assertIn("2 document(s)", texte)
        for nom in cases:
            self.assertNotIn(nom, texte)                 # jamais un nom de document dans le journal
        self.assertNotIn(datetime.date.today().isoformat(), texte)
