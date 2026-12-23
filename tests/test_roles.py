"""R2.3 : les rôles de l'agence (décision D2) sont appliqués par un contrôle central.

- lecture seule : aucune écriture (POST, PUT, PATCH, DELETE) sur les modules métier ;
- collaborateur et gérant : écriture permise (aujourd'hui rien ne distingue les deux : aucune
  action d'administration de l'agence n'existe encore) ;
- sans appartenance à une agence : lecture seule (refus par défaut pour les écritures).
Connexion, déconnexion et « mon compte » restent accessibles à tous.
"""
import secrets

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from tests.factories import make


def user_with_role(name, role):
    user = User.objects.create_user(name, f"{name}@agence.fr")
    Membre.objects.filter(user=user).update(role=role)
    return user


class RoleEnforcementTests(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False

    def _write_attempts(self, classe):
        return {
            "créer": lambda: self.client.post(reverse("add_classe_comptable"), {"designation": "Nouvelle"}),
            "modifier": lambda: self.client.post(reverse("update_classe_comptable", args=[classe.pk]), {"designation": "Modifiée"}),
            "supprimer": lambda: self.client.post(reverse("supprimer_classe_comptable", args=[classe.pk])),
        }

    def test_read_only_cannot_write_and_nothing_changes(self):
        reader = user_with_role("lecteur", Role.LECTURE_SEULE)
        classe = make(FICHE_CLASSE_COMPTABLE, reader)
        self.client.force_login(reader)
        for label, attempt in self._write_attempts(classe).items():
            with self.subTest(action=label):
                self.assertEqual(attempt().status_code, 403)
        classe.refresh_from_db()
        self.assertNotEqual(classe.designation, "Modifiée")
        self.assertFalse(FICHE_CLASSE_COMPTABLE.objects.filter(designation="Nouvelle").exists())

    def test_read_only_cannot_use_other_write_verbs(self):
        reader = user_with_role("lecteur", Role.LECTURE_SEULE)
        classe = make(FICHE_CLASSE_COMPTABLE, reader)
        self.client.force_login(reader)
        url = reverse("update_classe_comptable", args=[classe.pk])
        for verb in ("put", "patch", "delete"):
            with self.subTest(verbe=verb):
                self.assertEqual(getattr(self.client, verb)(url).status_code, 403)

    def test_read_only_can_still_read(self):
        reader = user_with_role("lecteur", Role.LECTURE_SEULE)
        classe = make(FICHE_CLASSE_COMPTABLE, reader)
        self.client.force_login(reader)
        # La page de confirmation de suppression n'en fait pas partie : réservée au gérant (D9).
        for url in (reverse("list_classe_comptable"), reverse("update_classe_comptable", args=[classe.pk]),
                    reverse("index_annones")):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_collaborator_creates_and_edits_manager_also_deletes(self):
        for role in (Role.COLLABORATEUR, Role.GERANT):
            with self.subTest(role=role):
                user = user_with_role(f"u-{role}", role)
                classe = make(FICHE_CLASSE_COMPTABLE, user)
                self.client.force_login(user)
                attempts = self._write_attempts(classe)
                self.assertEqual(attempts["créer"]().status_code, 302)
                self.assertEqual(attempts["modifier"]().status_code, 302)
                # D9 : la suppression est réservée au gérant.
                expected = 302 if role == Role.GERANT else 403
                self.assertEqual(attempts["supprimer"]().status_code, expected)

    def test_a_user_without_membership_cannot_write(self):
        user = User.objects.create_user("orphelin", "orphelin@agence.fr")
        Membre.objects.filter(user=user).delete()
        self.client.force_login(user)
        self.assertEqual(self.client.post(reverse("add_classe_comptable"), {"designation": "X"}).status_code, 403)
        # SEC-04 : sans adhésion, pas de droit financier : la comptabilité est refusée en lecture aussi (refus par défaut ; elle répondait 200 avant).
        self.assertEqual(self.client.get(reverse("list_classe_comptable")).status_code, 403)
        self.assertEqual(self.client.get(reverse("liste_baux")).status_code, 200)

    def test_a_role_change_applies_to_the_next_request(self):
        user = user_with_role("evolue", Role.LECTURE_SEULE)
        self.client.force_login(user)
        self.assertEqual(self.client.post(reverse("add_classe_comptable"), {"designation": "A"}).status_code, 403)
        Membre.objects.filter(user=user).update(role=Role.COLLABORATEUR)
        self.assertEqual(self.client.post(reverse("add_classe_comptable"), {"designation": "A"}).status_code, 302)

    def test_login_logout_and_my_account_stay_available_to_read_only_users(self):
        password = secrets.token_urlsafe(16)
        reader = User.objects.create_user("lecteur2@agence.fr", "lecteur2@agence.fr", password)
        Membre.objects.filter(user=reader).update(role=Role.LECTURE_SEULE)
        response = self.client.post(reverse("accounts_login"), {"email": "lecteur2@agence.fr", "password": password})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse("accounts_mon_compte")).status_code, 200)
        self.assertIn(self.client.post(reverse("accounts_logout")).status_code, (200, 302))

    def test_anonymous_requests_are_left_to_the_login_redirect(self):
        self.assertEqual(self.client.post(reverse("add_classe_comptable"), {"designation": "X"}).status_code, 302)


class RouteCoverageTests(TestCase):
    """Garde structurel : toute route est soit sous le contrôle des rôles, soit explicitement exemptée.

    Une nouvelle application dont le module ne commence pas par md_ ou annonces échapperait au contrôle
    sans que personne ne le décide ; ce test oblige à la classer."""

    # `abonnements.views` : la seule route est la notification de paiement (D-SAAS-1). Elle ne lit aucune donnée métier et n'a pas d'utilisateur connecté :
    # c'est le fournisseur qui l'appelle, authentifié par sa SIGNATURE (voir tests/test_paiements.py). Le module exact est exempté, pas toute l'application :
    # une autre vue ajoutée plus tard dans `abonnements` resterait signalée par ce test.
    # `profils.views` : chaque utilisateur ne lit/écrit que SON PROPRE profil ; aucune donnée d'agence.
    # `comptes.views` : chaque vue se connecte (login_required) et autorise elle-même dans l'AGENCE visée (`comptes.droits`, propriétaire, invitation du bon destinataire).
    # Le contrôle par rôle du middleware est volontairement absent : un membre en lecture seule doit pouvoir quitter une organisation ou rejoindre par invitation.
    EXEMPT_PREFIXES = ("accounts.", "django.", "abonnements.views", "profils.views", "comptes.views", "identites.views")

    def test_every_route_is_either_controlled_or_explicitly_exempt(self):
        from django.urls import URLPattern, URLResolver, get_resolver
        from core.middleware import BUSINESS_MODULE_PREFIXES

        def walk(patterns):
            for entry in patterns:
                if isinstance(entry, URLResolver):
                    yield from walk(entry.url_patterns)
                elif isinstance(entry, URLPattern):
                    yield entry

        unclassified = sorted({
            entry.callback.__module__ for entry in walk(get_resolver().url_patterns)
            if not entry.callback.__module__.startswith(BUSINESS_MODULE_PREFIXES + self.EXEMPT_PREFIXES)
        })
        self.assertEqual(unclassified, [], "modules de vues non classés : à placer sous contrôle ou à exempter ici")


class DeletionIsManagerOnlyTests(TestCase):
    """D9 : seul le gérant supprime ; le collaborateur crée et modifie."""

    def setUp(self):
        self.client.raise_request_exception = False

    def test_a_collaborator_cannot_even_open_the_confirmation_and_nothing_is_deleted(self):
        user = user_with_role("collab", Role.COLLABORATEUR)
        classe = make(FICHE_CLASSE_COMPTABLE, user)
        self.client.force_login(user)
        url = reverse("supprimer_classe_comptable", args=[classe.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe.pk).exists())

    def test_a_manager_can_delete(self):
        user = user_with_role("chef", Role.GERANT)
        classe = make(FICHE_CLASSE_COMPTABLE, user)
        self.client.force_login(user)
        self.assertEqual(self.client.post(reverse("supprimer_classe_comptable", args=[classe.pk])).status_code, 302)
        self.assertFalse(FICHE_CLASSE_COMPTABLE.objects.filter(pk=classe.pk).exists())

    def test_deletions_of_every_module_are_manager_only(self):
        from md_GED.models import FICHE_CLASSEUR
        from md_reg.models import FICHE_PROJET_MANDAT
        user = user_with_role("collab2", Role.COLLABORATEUR)
        targets = [reverse("supprimer_classGD", args=[make(FICHE_CLASSEUR, user).pk]),
                   reverse("proj_supprimer_mandat_reg", args=[make(FICHE_PROJET_MANDAT, user).pk])]
        self.client.force_login(user)
        for url in targets:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 403)

    def test_every_route_that_deletes_has_a_deletion_name(self):
        """Garde : la règle repose sur le nom de route (« supprim… ») ; une vue qui supprime sous un autre nom
        échapperait à la règle D9. Ce test oblige à nommer la route correctement."""
        import ast
        import inspect
        import textwrap
        from django.urls import URLPattern, URLResolver, get_resolver
        from accounts.utility.confirm_delete import ConfirmDeleteMixin
        from core.middleware import BUSINESS_MODULE_PREFIXES

        def walk(patterns):
            for entry in patterns:
                if isinstance(entry, URLResolver):
                    yield from walk(entry.url_patterns)
                elif isinstance(entry, URLPattern):
                    yield entry

        def deletes(callback):
            view_class = getattr(callback, "view_class", None)
            if view_class is not None and issubclass(view_class, ConfirmDeleteMixin):
                return True
            target = view_class or inspect.unwrap(callback)
            tree = ast.parse(textwrap.dedent(inspect.getsource(target)))
            return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "delete"
                       and not n.args for n in ast.walk(tree))

        offenders = sorted(
            f"{entry.name} ({entry.callback.__module__})" for entry in walk(get_resolver().url_patterns)
            if entry.callback.__module__.startswith(BUSINESS_MODULE_PREFIXES)
            and "supprim" not in (entry.name or "") and deletes(entry.callback))
        self.assertEqual(offenders, [], "routes qui suppriment sans « supprim » dans leur nom")
