"""R2.2 : le périmètre d'un utilisateur est son organisation (D2), pas son seul compte.

Un collaborateur rattaché à l'agence voit et gère les données de l'agence ; un utilisateur d'une autre
agence n'en voit rien (404). Appliqué ici à md_reg et md_GED.
"""
import tempfile

from django.contrib.auth.models import AnonymousUser, User
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Membre, Role
from core.scope import utilisateurs_du_perimetre
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import FICHE_PROPRIETAIRE_locat
from md_reg.models import FICHE_PROJET_MANDAT
from tests.factories import make, objects_in

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="abad-test-media-")


def join(user, owner):
    """Rattache `user` à l'organisation de `owner` (collaborateur)."""
    Membre.objects.filter(user=user).update(organisation=owner.membre.organisation, role=Role.COLLABORATEUR)


class ScopeHelperTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.bob = User.objects.create_user("bob", "bob@agence-b.fr")
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")
        join(self.bob, self.alice)

    def ids(self, user):
        return set(utilisateurs_du_perimetre(user).values_list("pk", flat=True))

    def test_the_scope_is_the_whole_organisation(self):
        self.assertEqual(self.ids(self.alice), {self.alice.pk, self.bob.pk})
        self.assertEqual(self.ids(self.bob), {self.alice.pk, self.bob.pk})

    def test_another_organisation_is_out_of_scope(self):
        self.assertEqual(self.ids(self.carol), {self.carol.pk})

    def test_a_user_without_membership_only_sees_themself(self):
        Membre.objects.filter(user=self.carol).delete()
        self.assertEqual(self.ids(self.carol), {self.carol.pk})

    def test_an_anonymous_user_has_an_empty_scope(self):
        self.assertEqual(self.ids(AnonymousUser()), set())


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class OrganisationScopeViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")      # collègue d'Alice
        cls.carol = User.objects.create_user("carol", "carol@agence-c.fr")  # autre agence
        join(cls.bob, cls.alice)
        cls.proprio = make(FICHE_PROPRIETAIRE_locat, cls.alice)
        cls.projet = make(FICHE_PROJET_MANDAT, cls.alice)
        cls.classeur = make(FICHE_CLASSEUR, cls.alice)
        cls.document = make(FICHE_DOCUMENT, cls.alice)

    def setUp(self):
        self.client.raise_request_exception = False

    def _listed(self, user, url_name, model, pk):
        self.client.force_login(user)
        response = self.client.get(reverse(url_name))
        self.assertEqual(response.status_code, 200)
        return any(type(o) is model and o.pk == pk for o in objects_in(response.context))

    def test_lists_show_the_whole_organisation_to_a_colleague_only(self):
        cases = [("liste_proprietaires", FICHE_PROPRIETAIRE_locat, self.proprio.pk),
                 ("liste_projet_mandat", FICHE_PROJET_MANDAT, self.projet.pk),
                 ("list_classGD", FICHE_CLASSEUR, self.classeur.pk),
                 ("list_docGD", FICHE_DOCUMENT, self.document.pk)]
        for name, model, pk in cases:
            with self.subTest(liste=name):
                self.assertTrue(self._listed(self.alice, name, model, pk), "témoin : le propriétaire voit sa fiche")
                self.assertTrue(self._listed(self.bob, name, model, pk), "le collègue doit voir la fiche de l'agence")
                self.assertFalse(self._listed(self.carol, name, model, pk), "une autre agence ne doit rien voir")

    def test_a_colleague_can_open_the_agencys_objects_and_an_outsider_gets_404(self):
        targets = [reverse("update_classGD", args=[self.classeur.pk]),
                   reverse("update_docGD", args=[self.document.pk]),
                   reverse("telecharger_docGD", args=[self.document.pk]),
                   reverse("modifier_proj_mandat_reg", args=[self.projet.pk])]
        for url in targets:
            with self.subTest(url=url):
                self.client.force_login(self.bob)
                self.assertEqual(self.client.get(url).status_code, 200, "le collègue doit accéder aux objets de l'agence")
                self.client.force_login(self.carol)
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_a_new_object_is_visible_to_the_whole_organisation(self):
        self.client.force_login(self.bob)
        response = self.client.post(reverse("add_classGD"), {"name": "Classeur du collègue"})
        self.assertEqual(response.status_code, 302)
        created = FICHE_CLASSEUR.objects.get(name="Classeur du collègue")
        self.assertEqual(created.user, self.bob)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse("update_classGD", args=[created.pk])).status_code, 200)

    def test_a_colleague_editing_a_record_does_not_become_its_author(self):
        self.client.force_login(self.bob)
        response = self.client.post(reverse("update_classGD", args=[self.classeur.pk]), {"name": "Renommé par le collègue"})
        self.assertEqual(response.status_code, 302)
        self.classeur.refresh_from_db()
        self.assertEqual(self.classeur.name, "Renommé par le collègue")
        self.assertEqual(self.classeur.user, self.alice)
