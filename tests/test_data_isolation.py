"""Un compte ne doit jamais voir les données d'un autre compte."""
import datetime
import decimal
import itertools

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.db import models
from django.db.models.query import QuerySet
import importlib
import shutil
import tempfile

from django.apps import apps as django_apps
from django.test import TestCase, override_settings

from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_cptable.views import ListClasseComptable
from md_extranet.models import FICHE_EXTRANET
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX

_unique = itertools.count(1)
TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-tests-media-")
BASE = "/XXL-IMMO"
# (URL de la liste, modèle listé)
LISTS = [
    (f"{BASE}/md_cptable/classes-comptable/", FICHE_CLASSE_COMPTABLE),
    (f"{BASE}/md_cptable/comptes-comptable/", FICHE_COMPTE_COMPTABLE),
    (f"{BASE}/md_cptable/type-comptabilite/", FICHE_TYPE_COMPTABILITE),
    (f"{BASE}/md_cptable/journal-comptable/", FICHE_JOURNAL_COMPTABLE),
    (f"{BASE}/md_cptable/od-comptable/", OPERATION_DIVERSE),
    (f"{BASE}/md_cptable/api-bancaire/", FICHE_PAIEMENT_CARTE_BANCAIRE),
    (f"{BASE}/md_extranet/extranets/", FICHE_EXTRANET),
    (f"{BASE}/md_GED/classesGD/", FICHE_CLASSEUR),
    (f"{BASE}/md_GED/docsGD/", FICHE_DOCUMENT),
    (f"{BASE}/md_travaux/dossiers-travaux/", FICHE_DOSSIER_TRAVAUX),
]


def make(model, owner, _depth=0):
    """Crée une instance minimale valide ; les parents obligatoires appartiennent aussi à `owner`."""
    values = {}
    for field in model._meta.concrete_fields:
        if field.primary_key:
            continue
        if field.is_relation and field.related_model is User:
            values[field.name] = owner
            continue
        required = not (field.null or field.blank or field.has_default())
        if not required:
            continue
        kind = field.get_internal_type()
        if field.is_relation:
            values[field.name] = make(field.related_model, owner, _depth + 1)
        elif field.choices:
            values[field.name] = field.choices[0][0]
        elif kind in ("CharField", "TextField", "SlugField", "EmailField"):
            n = next(_unique)
            values[field.name] = f"u{n}@x.fr" if kind == "EmailField" else f"marqueur{n}"
        elif kind in ("FileField", "ImageField"):
            values[field.name] = ContentFile(b"x", name="x.txt")
        elif kind == "DateField":
            values[field.name] = datetime.date.today()
        elif kind == "DateTimeField":
            values[field.name] = datetime.datetime.now(datetime.timezone.utc)
        elif kind == "DecimalField":
            values[field.name] = decimal.Decimal("1")
        elif kind == "BooleanField":
            values[field.name] = False
        else:
            values[field.name] = next(_unique)
    return model.objects.create(**values)


def objects_in(context):
    """Toutes les instances de modèles présentes dans le contexte d'une réponse."""
    found = []

    def walk(value):
        if isinstance(value, models.Model):
            found.append(value)
        elif isinstance(value, QuerySet) or isinstance(value, (list, tuple, set)):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    for scope in context:
        for value in scope.flatten().values() if hasattr(scope, "flatten") else []:
            walk(value)
    return found


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class DataIsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr", "Alice-2026-pass!")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr", "Bob-2026-pass!")

    def test_each_list_shows_only_own_objects(self):
        for url, model in LISTS:
            with self.subTest(liste=url):
                mine = make(model, self.alice)
                self.client.force_login(self.alice)
                own = self.client.get(url)
                self.assertEqual(own.status_code, 200)
                self.assertIn((model, mine.pk), [(type(o), o.pk) for o in objects_in(own.context)],
                              "la liste doit afficher les objets de leur propriétaire (test valide)")

                self.client.force_login(self.bob)
                other = self.client.get(url)
                self.assertEqual(other.status_code, 200)
                leaked = [(type(o).__name__, o.pk) for o in objects_in(other.context)
                          if type(o) is model and o.pk == mine.pk]
                self.assertEqual(leaked, [], f"Bob voit des données d'Alice sur {url}")

    def test_view_instances_do_not_share_context(self):
        first, second = ListClasseComptable(), ListClasseComptable()
        first.context["x"] = 1
        self.assertNotIn("x", second.context)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class DocumentOwnershipTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr", "Alice-2026-pass!")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr", "Bob-2026-pass!")

    def test_document_outside_any_classeur_belongs_to_its_creator(self):
        doc = make(FICHE_DOCUMENT, self.alice)
        FICHE_DOCUMENT.objects.filter(pk=doc.pk).update(classeur=None)
        self.client.force_login(self.alice)
        listed = objects_in(self.client.get(f"{BASE}/md_GED/docsGD/").context)
        self.assertIn(doc.pk, [o.pk for o in listed if isinstance(o, FICHE_DOCUMENT)])

    def test_other_account_cannot_open_the_edit_page_of_a_document(self):
        doc = make(FICHE_DOCUMENT, self.alice)
        self.client.force_login(self.bob)
        response = self.client.get(f"{BASE}/md_GED/docsGD/{doc.pk}/modifier", follow=False)
        self.assertNotEqual(response.status_code, 200)

    def test_migration_gives_existing_documents_the_owner_of_their_classeur(self):
        doc = make(FICHE_DOCUMENT, self.alice)
        FICHE_DOCUMENT.objects.filter(pk=doc.pk).update(classeur=make(FICHE_CLASSEUR, self.alice), user=None)
        migration = importlib.import_module("md_GED.migrations.0002_document_user")
        migration.backfill_document_owner(django_apps, None)
        doc.refresh_from_db()
        self.assertEqual(doc.user, self.alice)

    def test_classeur_choices_in_the_form_are_limited_to_the_user(self):
        from md_GED.forms import DocumentGDForm
        mine = make(FICHE_CLASSEUR, self.alice)
        theirs = make(FICHE_CLASSEUR, self.bob)
        choices = set(DocumentGDForm(user=self.alice).fields["classeur"].queryset)
        self.assertIn(mine, choices)
        self.assertNotIn(theirs, choices)


def tearDownModule():
    shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)
