"""SEC-13 : un membre ne peut ni se donner is_staff / is_superuser, ni modifier ses permissions ; aucun formulaire ne l'expose."""
import inspect
import secrets

from django import forms
from django.contrib import admin
from django.contrib.auth.models import Group, Permission, User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.test import RequestFactory, TestCase

from audit import context
from audit.models import Action, AuditEvent
from core.models import Membre, Role
from securite.administration import (
    MODELES_PERSONNEL_AUTORISES,
    AdministrationSecuriseeMixin,
)
from tests.factories import make

PRIVILEGES = {"is_staff", "is_superuser", "user_permissions", "groups"}


def _requete_de(user):
    requete = RequestFactory().post("/n-importe-quoi/")
    requete.user = user
    return requete


class _DansUneRequete:
    """Simule une écriture déclenchée par une requête web de `user` (contexte lu par les signaux)."""

    def __init__(self, user):
        self.requete = _requete_de(user)

    def __enter__(self):
        self.jeton = context.set_request(self.requete)

    def __exit__(self, *exc):
        context.reset_request(self.jeton)


class EleveSoiMemeTests(TestCase):
    def setUp(self):
        self.gerant = User.objects.create_user("gerant", "gerant@agence.fr", secrets.token_urlsafe(16))
        Membre.objects.filter(user=self.gerant).update(role=Role.GERANT)

    def test_a_member_cannot_give_themselves_staff_or_superuser(self):
        for champ in ("is_staff", "is_superuser"):
            with self.subTest(champ=champ), _DansUneRequete(self.gerant), self.assertRaises(PermissionDenied):
                setattr(self.gerant, champ, True)
                self.gerant.save()
            self.gerant.refresh_from_db()
            self.assertFalse(getattr(self.gerant, champ))
        self.assertEqual(AuditEvent.objects.filter(action=Action.ELEVATION_REFUSEE).count(), 2)

    def test_a_member_cannot_create_a_privileged_account(self):
        with _DansUneRequete(self.gerant), self.assertRaises(PermissionDenied):
            User.objects.create_user("intrus", "intrus@agence.fr", secrets.token_urlsafe(16), is_staff=True)
        self.assertFalse(User.objects.filter(username="intrus").exists())

    def test_a_member_cannot_change_their_own_permissions_or_groups(self):
        permission = Permission.objects.first()
        groupe = Group.objects.create(name="puissant")
        with _DansUneRequete(self.gerant):
            for ajout in (lambda: self.gerant.user_permissions.add(permission), lambda: self.gerant.groups.add(groupe),
                          lambda: groupe.permissions.add(permission)):
                with self.assertRaises(PermissionDenied), transaction.atomic():      # le point de sauvegarde isole l'échec du test
                    ajout()
        self.assertFalse(self.gerant.user_permissions.exists() or self.gerant.groups.exists())

    def test_an_anonymous_request_cannot_create_a_privileged_account(self):
        from django.contrib.auth.models import AnonymousUser
        with _DansUneRequete(AnonymousUser()), self.assertRaises(PermissionDenied):
            User.objects.create_user("anon", "anon@agence.fr", secrets.token_urlsafe(16), is_superuser=True)

    def test_a_superuser_request_can_grant_and_it_is_audited(self):
        racine = User.objects.create_user("racine", "racine@agence.fr", secrets.token_urlsafe(16), is_staff=True, is_superuser=True)
        with _DansUneRequete(racine):
            self.gerant.is_staff = True
            self.gerant.save()
        self.gerant.refresh_from_db()
        self.assertTrue(self.gerant.is_staff)
        evenement = AuditEvent.objects.filter(action=Action.COMPTE_PRIVILEGIE, objet_id=str(self.gerant.pk)).first()
        self.assertEqual(evenement.acteur_id, racine.pk)
        self.assertEqual(evenement.details["avant"], {"is_staff": False, "is_superuser": False})

    def test_the_operator_command_path_without_request_is_not_blocked(self):
        User.objects.create_superuser("operateur", "operateur@agence.fr", secrets.token_urlsafe(16))
        self.assertTrue(AuditEvent.objects.filter(action=Action.COMPTE_PRIVILEGIE).exists())

    def test_a_login_does_not_pay_a_query_for_the_privilege_check(self):
        with self.assertNumQueries(1):          # l'UPDATE de last_login seul
            self.gerant.save(update_fields=["last_login"])


class AucunFormulaireNExposeDePrivilegeTests(TestCase):
    def test_no_model_form_of_the_project_exposes_a_privilege_field(self):
        import importlib
        import pkgutil

        import accounts
        import comptes
        import core
        import identites
        import profils
        for paquet in (accounts, comptes, core, identites, profils):
            for module in pkgutil.walk_packages(paquet.__path__, paquet.__name__ + "."):
                try:
                    importlib.import_module(module.name)
                except Exception:  # noqa: BLE001, S112 - un module non importable seul ne dit rien des formulaires
                    continue
        fautifs = []
        for classe in _toutes_les_sous_classes(forms.ModelForm):
            if classe.__module__.startswith(("django.", "securite.")) or "tests" in classe.__module__:
                continue
            champs = set(getattr(classe._meta, "fields", None) or []) if getattr(classe._meta, "fields", None) != forms.ALL_FIELDS else {"__all__"}
            if classe._meta.model is User and (champs & PRIVILEGES or "__all__" in champs):
                fautifs.append(classe.__qualname__)
        self.assertEqual(fautifs, [])


def _toutes_les_sous_classes(base):
    for sous in base.__subclasses__():
        yield sous
        yield from _toutes_les_sous_classes(sous)


class CouvertureAdministrationTests(TestCase):
    def test_every_registered_model_admin_is_secured(self):
        non_securises = [m._meta.label for m, a in admin.site._registry.items() if not isinstance(a, AdministrationSecuriseeMixin)]
        self.assertEqual(non_securises, [])

    def test_only_platform_reference_models_are_open_to_non_superuser_staff(self):
        self.assertEqual(MODELES_PERSONNEL_AUTORISES, {"core.documentjuridique", "md_conformite.regleconformite"})
        personnel = User.objects.create_user("perso", "perso@agence.fr", secrets.token_urlsafe(16), is_staff=True)
        personnel.user_permissions.set(Permission.objects.all())
        personnel = User.objects.get(pk=personnel.pk)
        requete = RequestFactory().get("/")
        requete.user = personnel
        ouverts = {m._meta.label_lower for m, a in admin.site._registry.items() if a.has_view_permission(requete)}
        self.assertEqual(ouverts, MODELES_PERSONNEL_AUTORISES)

    def test_relations_and_autocomplete_do_not_leak_other_agencies(self):
        """L'autocomplétion de l'administration passe par has_view_permission du modèle visé : refusée au personnel simple."""
        proprietaire = User.objects.create_user("autre", "autre@agence.fr", secrets.token_urlsafe(16))
        from md_cptable.models import FICHE_CLASSE_COMPTABLE
        make(FICHE_CLASSE_COMPTABLE, proprietaire)
        personnel = User.objects.create_user("perso2", "perso2@agence.fr", secrets.token_urlsafe(16), is_staff=True)
        personnel.user_permissions.set(Permission.objects.all())
        requete = RequestFactory().get("/")
        requete.user = User.objects.get(pk=personnel.pk)
        modele_admin = admin.site._registry[FICHE_CLASSE_COMPTABLE]
        self.assertEqual(modele_admin.get_queryset(requete).count(), 0)
        self.assertEqual(inspect.signature(modele_admin.get_queryset).parameters.keys(), {"request"})
