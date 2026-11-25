"""B4 : une confirmation de suppression annonce tout ce que la suppression emporte en cascade.

Décision du responsable : les cascades sont voulues (dossier de travaux, prêt, fiche extranet, mandat ou projet), mais la
personne doit voir, avant de confirmer, ce qui disparaîtra avec l'élément. Le comptage vient du ramasseur de Django
(celui de l'administration), donc il suit les modèles sans liste écrite à la main.
"""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.utility.cascade import elements_supprimes_avec
from md_finance.models import FICHE_ECHEANCE
from md_locative.models import FICHE_INFOS_CONTACT_EXTRANET
from md_reg.models import FICHE_AUTRE_INFOS, FICHE_PROJET_MANDAT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_PHOTO
from tests.factories import make

ANNONCE = "Sera aussi supprimé"


class CascadeHelperTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def test_an_object_without_dependant_lists_nothing(self):
        self.assertEqual(elements_supprimes_avec(make(FICHE_DOSSIER_TRAVAUX, self.alice)), [])

    def test_dependants_are_counted_by_kind_and_the_object_itself_is_not_listed(self):
        photo = make(FICHE_PHOTO, self.alice)
        make(FICHE_PHOTO, self.alice, dossier_travaux=photo.dossier_travaux)
        listed = elements_supprimes_avec(photo.dossier_travaux)
        self.assertEqual(listed, [(FICHE_PHOTO._meta.verbose_name_plural, 2)])
        self.assertNotIn(FICHE_DOSSIER_TRAVAUX._meta.verbose_name_plural, [name for name, _ in listed])


class CascadeConfirmationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def setUp(self):
        self.client.force_login(self.alice)

    def _confirmation(self, route, **kwargs):
        response = self.client.get(reverse(route, kwargs=kwargs))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_the_works_file_confirmation_lists_its_photos(self):
        photo = make(FICHE_PHOTO, self.alice)
        page = self._confirmation("supprimer_dossier_travaux", id=photo.dossier_travaux.pk)
        self.assertIn(ANNONCE, page)
        self.assertIn(FICHE_PHOTO._meta.verbose_name, page)

    def test_the_quote_request_screen_deletes_the_same_works_file_so_it_lists_the_same_things(self):
        photo = make(FICHE_PHOTO, self.alice)
        page = self._confirmation("supprimer_demande_devis", id=photo.dossier_travaux.pk)
        self.assertIn(ANNONCE, page)
        self.assertIn(FICHE_PHOTO._meta.verbose_name, page)

    def test_the_works_file_confirmation_is_silent_when_nothing_follows(self):
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.alice)
        self.assertNotIn(ANNONCE, self._confirmation("supprimer_dossier_travaux", id=dossier.pk))

    def test_the_loan_confirmation_lists_its_installments(self):
        echeance = make(FICHE_ECHEANCE, self.alice)
        page = self._confirmation("supprimer_pret_immo", pret_id=echeance.pret_immo.pk)
        self.assertIn(ANNONCE, page)
        self.assertIn(FICHE_ECHEANCE._meta.verbose_name, page)

    def test_the_extranet_confirmation_lists_its_contact_links(self):
        lien = make(FICHE_INFOS_CONTACT_EXTRANET, self.alice)
        page = self._confirmation("supprimer_extranet", extra_id=lien.extranet.pk)
        self.assertIn(ANNONCE, page)
        self.assertIn(FICHE_INFOS_CONTACT_EXTRANET._meta.verbose_name, page)

    def test_the_mandate_and_project_confirmations_list_their_other_information(self):
        for route, est_mandat in (("supprimer_mandat_reg", True), ("proj_supprimer_mandat_reg", False)):
            with self.subTest(route=route):
                dossier = make(FICHE_AUTRE_INFOS, self.alice, projet_mandat=make(
                    FICHE_PROJET_MANDAT, self.alice, is_mandat=est_mandat))
                page = self._confirmation(route, pk=dossier.projet_mandat.pk)
                self.assertIn(ANNONCE, page)
                self.assertIn(FICHE_AUTRE_INFOS._meta.verbose_name, page)

    def test_the_get_still_writes_nothing(self):
        photo = make(FICHE_PHOTO, self.alice)
        self._confirmation("supprimer_dossier_travaux", id=photo.dossier_travaux.pk)
        self.assertTrue(FICHE_PHOTO.objects.filter(pk=photo.pk).exists())

    def test_the_post_still_deletes_what_was_announced(self):
        photo = make(FICHE_PHOTO, self.alice)
        self.client.post(reverse("supprimer_dossier_travaux", kwargs={"id": photo.dossier_travaux.pk}))
        self.assertFalse(FICHE_PHOTO.objects.filter(pk=photo.pk).exists())

    def test_nothing_belonging_to_another_agency_is_listed(self):
        bob = User.objects.create_user("bob", "bob@agence-b.fr")
        photo = make(FICHE_PHOTO, self.alice)
        make(FICHE_PHOTO, bob)
        liste = elements_supprimes_avec(photo.dossier_travaux)
        self.assertEqual(sum(count for _, count in liste), 1)
