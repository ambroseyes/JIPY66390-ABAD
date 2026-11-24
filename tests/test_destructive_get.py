"""Aucune suppression ne doit être déclenchée par une requête GET.

Régression de SEC-03 (docs/audit/03_SECURITY_AUDIT.md) : onze vues supprimaient dès le GET. Un lien ou
une image placés sur un site tiers suffisaient donc à faire supprimer des données à un utilisateur
connecté, ce qui contourne la protection CSRF. Invariant n° 14 : confirmation puis POST.
"""
import ast
import importlib
import importlib.util
import inspect
import textwrap

from django.apps import apps as django_apps
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_extranet.models import FICHE_EXTRANET
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make

# (nom de la route, argument de l'URL, modèle supprimé)
DELETE_ROUTES = [
    ("supprimer_classe_comptable", "classe_id", FICHE_CLASSE_COMPTABLE),
    ("supprimer_cpt_comptable", "cpt_id", FICHE_COMPTE_COMPTABLE),
    ("supprimer_typCpt_comptable", "typCpt_id", FICHE_TYPE_COMPTABILITE),
    ("supprimer_journalCpt_comptable", "journal_id", FICHE_JOURNAL_COMPTABLE),
    ("supprimer_ODCpt_comptable", "od_id", OPERATION_DIVERSE),
    ("supprimer_APIs", "api_id", FICHE_PAIEMENT_CARTE_BANCAIRE),
    ("supprimer_extranet", "extra_id", FICHE_EXTRANET),
    ("supprimer_pret_immo", "pret_id", FICHE_PRET_IMMOBILIER),
    ("supprimer_echeance_immo", "echean_id", FICHE_ECHEANCE),
    ("supprimer_dossier_travaux", "id", FICHE_DOSSIER_TRAVAUX),
    ("supprimer_demande_devis", "id", FICHE_DOSSIER_TRAVAUX),
]


def _own_view_modules():
    """Modules `views` des applications du projet (hors Django et bibliothèques)."""
    for config in django_apps.get_app_configs():
        if config.name.startswith("django."):
            continue
        name = f"{config.name}.views"
        if importlib.util.find_spec(name):
            yield importlib.import_module(name)


class NoDeletionOnGetTests(TestCase):
    def test_no_get_handler_deletes_anything(self):
        """Garde structurel : une méthode `get` d'une vue ne doit jamais appeler `.delete()`."""
        offenders = []
        for module in _own_view_modules():
            for _, cls in inspect.getmembers(module, inspect.isclass):
                handler = cls.__dict__.get("get")
                if cls.__module__ != module.__name__ or handler is None:
                    continue
                tree = ast.parse(textwrap.dedent(inspect.getsource(handler)))
                if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "delete"
                       for n in ast.walk(tree)):
                    offenders.append(f"{module.__name__}.{cls.__name__}")
        self.assertEqual(offenders, [], "des vues suppriment encore sur GET")


class ConfirmedDeletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr", "Alice-2026-pass!")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr", "Bob-2026-pass!")

    def _url(self, name, kwarg, obj):
        return reverse(name, kwargs={kwarg: obj.pk})

    def test_get_shows_a_confirmation_and_deletes_nothing(self):
        for name, kwarg, model in DELETE_ROUTES:
            with self.subTest(route=name):
                obj = make(model, self.alice)
                self.client.force_login(self.alice)
                response = self.client.get(self._url(name, kwarg, obj))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(model.objects.filter(pk=obj.pk).exists(), "le GET a supprimé l'objet")
                self.assertContains(response, 'method="post"')
                self.assertContains(response, "csrfmiddlewaretoken")

    def test_another_account_gets_a_404_and_nothing_is_deleted(self):
        for name, kwarg, model in DELETE_ROUTES:
            with self.subTest(route=name):
                obj = make(model, self.alice)
                self.client.force_login(self.bob)
                url = self._url(name, kwarg, obj)
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url).status_code, 404)
                self.assertTrue(model.objects.filter(pk=obj.pk).exists(), "un autre compte a supprimé l'objet")

    def test_post_by_the_owner_deletes_and_redirects(self):
        for name, kwarg, model in DELETE_ROUTES:
            with self.subTest(route=name):
                obj = make(model, self.alice)
                self.client.force_login(self.alice)
                response = self.client.post(self._url(name, kwarg, obj))
                self.assertEqual(response.status_code, 302)
                self.assertFalse(model.objects.filter(pk=obj.pk).exists(), "le POST n'a pas supprimé l'objet")

    def test_anonymous_users_are_sent_to_login_and_nothing_is_deleted(self):
        for name, kwarg, model in DELETE_ROUTES:
            with self.subTest(route=name):
                obj = make(model, self.alice)
                url = self._url(name, kwarg, obj)
                self.assertEqual(self.client.get(url).status_code, 302)
                self.assertEqual(self.client.post(url).status_code, 302)
                self.assertTrue(model.objects.filter(pk=obj.pk).exists())
