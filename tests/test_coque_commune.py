"""UX : une seule coque pour toute l'application. Quel que soit le module, l'utilisateur retrouve la même navigation principale, le lien « Aller au contenu » et un repère `main`.

Avant ce changement, 44 gabarits héritaient de cinq bases historiques (Bootstrap) qui n'affichaient pas le menu : changer de module faisait perdre la navigation.
"""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from tests.support_coque import lien_courant

ACCUEILS = ("index_annones", "index_md_comptable", "index_TRAVAUX", "index_md_finance", "index_EXTRANET")


class CoqueCommuneTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("coque", "coque@x.fr", "x")
        Membre.objects.filter(user=self.user).update(role=Role.GERANT)
        self.client.force_login(self.user)

    def test_every_module_home_has_the_same_main_navigation_skip_link_and_main_landmark(self):
        for nom in ACCUEILS:
            with self.subTest(nom):
                reponse = self.client.get(reverse(nom), follow=True)
                self.assertEqual(reponse.status_code, 200)
                self.assertContains(reponse, 'aria-label="Navigation principale"')
                self.assertContains(reponse, 'href="#contenu"')
                self.assertContains(reponse, '<main id="contenu"')

    def test_the_main_landmark_is_unique(self):
        for nom in ACCUEILS:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom), follow=True).content.decode().count("<main"), 1)


class RepereDeLaPageCouranteTests(TestCase):
    """L'utilisateur sait où il se trouve : la rubrique du module est repérée (`aria-current`) dans la navigation, y compris dans les modules historiques."""
    RUBRIQUES = (("index_md_comptable", "Finance"), ("index_md_finance", "Finance"), ("index_TRAVAUX", "Travaux"), ("index_EXTRANET", "Location"))

    def setUp(self):
        self.user = User.objects.create_user("repere", "repere@x.fr", "x")
        Membre.objects.filter(user=self.user).update(role=Role.GERANT)
        self.client.force_login(self.user)

    def test_each_module_marks_its_section_as_the_current_page(self):
        for nom, libelle in self.RUBRIQUES:
            with self.subTest(nom):
                corps = self.client.get(reverse(nom), follow=True).content.decode()
                self.assertIsNotNone(lien_courant(corps, libelle))


class NavigationLocaleDeLaComptabiliteTests(TestCase):
    def test_the_accounting_link_row_is_a_labelled_navigation(self):
        user = User.objects.create_user("compta", "compta@x.fr", "x")
        Membre.objects.filter(user=user).update(role=Role.GERANT)
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse("index_md_comptable")), '<nav class="nav-locale" aria-label="Comptabilité : écrans"')
