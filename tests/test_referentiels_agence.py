"""B : les BIENS et les TYPES DE BAIL appartiennent à une agence (colonne `organisation`) et ont leurs écrans (liste, création, modification, suppression).

Une agence ne voit, ne choisit et ne modifie que les siens ; un identifiant d'une autre agence est introuvable (404) ou refusé dans un formulaire. La reprise
rattache un bien déjà cité par les fiches d'UNE seule agence ; un bien cité par plusieurs agences ou par aucune reste sans agence (donc invisible : pas de choix par défaut).
"""
from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from core.rattachement import rattacher_les_referentiels
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import FICHE_BIEN_LOCATIVE_locat, TYPE_BAIL
from md_reg.models import FICHE_AUTRE_INFOS
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make


class Base(TestCase):
    def setUp(self):
        User = get_user_model()
        self.a = Organisation.objects.create(nom="Alpha")
        self.b = Organisation.objects.create(nom="Bravo")
        self.alice = User.objects.create_user("alice", "alice@x.fr", "Mot-de-passe-solide-42")
        self.alain = User.objects.create_user("alain", "alain@x.fr", "Mot-de-passe-solide-42")
        self.bob = User.objects.create_user("bob", "bob@x.fr", "Mot-de-passe-solide-42")
        Membre.objects.filter(user=self.alice).update(organisation=self.a, role=Role.GERANT)
        Membre.objects.filter(user=self.alain).update(organisation=self.a, role=Role.LECTURE_SEULE)
        Membre.objects.filter(user=self.bob).update(organisation=self.b, role=Role.GERANT)
        self.alice, self.alain, self.bob = (User.objects.get(pk=u.pk) for u in (self.alice, self.alain, self.bob))
        self.villa = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Villa Alpha", organisation=self.a)
        self.tour = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Tour Bravo", organisation=self.b)
        self.meuble = TYPE_BAIL.objects.create(designation="Meublé Alpha", organisation=self.a)
        self.nu = TYPE_BAIL.objects.create(designation="Nu Bravo", organisation=self.b)


class EcransBiensTests(Base):
    def test_the_list_shows_only_the_goods_of_my_agency(self):
        self.client.force_login(self.alice)
        page = self.client.get(reverse("liste_biens"))
        self.assertContains(page, "Villa Alpha")
        self.assertNotContains(page, "Tour Bravo")

    def test_a_new_good_belongs_to_the_agency_of_its_author(self):
        self.client.force_login(self.alice)
        reponse = self.client.post(reverse("add_bien"), {"designation": "Studio neuf"})
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(FICHE_BIEN_LOCATIVE_locat.objects.get(designation="Studio neuf").organisation, self.a)

    def test_a_good_of_another_agency_is_not_found_to_edit_or_delete(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse("modifier_bien", args=[self.tour.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("modifier_bien", args=[self.tour.pk]), {"designation": "Piraté"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("supprimer_bien", args=[self.tour.pk])).status_code, 404)
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.designation, "Tour Bravo")

    def test_a_read_only_member_reads_but_cannot_write(self):
        self.client.force_login(self.alain)
        self.assertEqual(self.client.get(reverse("liste_biens")).status_code, 200)
        self.assertEqual(self.client.post(reverse("add_bien"), {"designation": "Interdit"}).status_code, 403)
        self.assertFalse(FICHE_BIEN_LOCATIVE_locat.objects.filter(designation="Interdit").exists())

    def test_the_same_name_is_refused_in_an_agency_but_allowed_in_another(self):
        self.client.force_login(self.alice)
        page = self.client.post(reverse("add_bien"), {"designation": "villa alpha"})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(FICHE_BIEN_LOCATIVE_locat.objects.filter(organisation=self.a).count(), 1)
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(reverse("add_bien"), {"designation": "Villa Alpha"}).status_code, 302)

    def test_editing_changes_the_name_and_keeps_the_agency(self):
        self.client.force_login(self.alice)
        self.client.post(reverse("modifier_bien", args=[self.villa.pk]), {"designation": "Villa Alpha rénovée"})
        self.villa.refresh_from_db()
        self.assertEqual((self.villa.designation, self.villa.organisation), ("Villa Alpha rénovée", self.a))

    def test_a_good_cited_by_a_record_cannot_be_deleted_and_an_unused_one_can(self):
        make(FICHE_DOSSIER_TRAVAUX, self.alice, bien=self.villa)
        self.client.force_login(self.alice)
        self.client.post(reverse("supprimer_bien", args=[self.villa.pk]))
        self.assertTrue(FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=self.villa.pk).exists())
        libre = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Libre", organisation=self.a)
        self.client.post(reverse("supprimer_bien", args=[libre.pk]))
        self.assertFalse(FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=libre.pk).exists())

    def test_only_the_manager_deletes(self):
        libre = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Libre", organisation=self.a)
        self.client.force_login(self.alain)
        self.assertEqual(self.client.post(reverse("supprimer_bien", args=[libre.pk])).status_code, 403)
        self.assertTrue(FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=libre.pk).exists())


class EcransTypesDeBailTests(Base):
    def test_the_same_rules_apply_to_lease_types(self):
        self.client.force_login(self.alice)
        page = self.client.get(reverse("liste_types_bail"))
        self.assertContains(page, "Meublé Alpha")
        self.assertNotContains(page, "Nu Bravo")
        self.assertEqual(self.client.post(reverse("add_type_bail"), {"designation": "Commercial"}).status_code, 302)
        self.assertEqual(TYPE_BAIL.objects.get(designation="Commercial").organisation, self.a)
        self.assertEqual(self.client.get(reverse("modifier_type_bail", args=[self.nu.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("supprimer_type_bail", args=[self.nu.pk])).status_code, 404)

    def test_a_lease_type_used_by_a_mandate_cannot_be_deleted(self):
        make(FICHE_AUTRE_INFOS, self.alice, type_bail=self.meuble)
        self.client.force_login(self.alice)
        self.client.post(reverse("supprimer_type_bail", args=[self.meuble.pk]))
        self.assertTrue(TYPE_BAIL.objects.filter(pk=self.meuble.pk).exists())


class ListesDeChoixTests(Base):
    def test_the_choice_lists_offer_only_the_goods_and_lease_types_of_my_agency(self):
        self.client.force_login(self.alice)
        form_bien = self.client.get("/XXL-IMMO/md_travaux/dossiers-travaux/ajouter")
        self.assertContains(form_bien, "Villa Alpha")
        self.assertNotContains(form_bien, "Tour Bravo")
        form_bail = self.client.get("/XXL-IMMO/md_reg/projet-mandat/ajouter")
        self.assertContains(form_bail, "Meublé Alpha")
        self.assertNotContains(form_bail, "Nu Bravo")

    def test_an_identifier_of_another_agency_is_refused_by_the_form(self):
        from md_travaux.forms import DossierTravauxForm

        form = DossierTravauxForm({"bien": self.tour.pk}, user=self.alice)
        form.is_valid()
        self.assertIn("bien", form.errors)


class ReprisesTests(Base):
    def test_a_good_cited_by_one_agency_only_is_attached_to_it(self):
        sans = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Cité par Alpha")
        make(FICHE_DOCUMENT, self.alice, bien=sans)
        rattacher_les_referentiels(apps)
        sans.refresh_from_db()
        self.assertEqual(sans.organisation, self.a)

    def test_a_good_cited_by_two_agencies_is_split_one_copy_each_and_by_none_it_stays_without_agency(self):
        partage = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Partagé")
        doc_a = make(FICHE_DOCUMENT, self.alice, bien=partage)
        doc_b = make(FICHE_DOCUMENT, self.bob, bien=partage)
        orphelin = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Orphelin")
        rattacher_les_referentiels(apps)
        doc_a.refresh_from_db()
        doc_b.refresh_from_db()
        orphelin.refresh_from_db()
        self.assertEqual((doc_a.bien.designation, doc_a.bien.organisation), ("Partagé", self.a))        # chaque agence garde SA copie, ses fiches la suivent
        self.assertEqual((doc_b.bien.designation, doc_b.bien.organisation), ("Partagé", self.b))
        self.assertNotEqual(doc_a.bien_id, doc_b.bien_id)
        self.assertFalse(FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=partage.pk).exists())             # l'original, devenu inutile, disparaît
        self.assertIsNone(orphelin.organisation)                                                          # cité par personne : rien à décider
        self.assertEqual(rattacher_les_referentiels(apps), 0)                                             # rejouable

    def test_a_good_without_agency_is_visible_to_nobody_and_the_backfill_replays_cleanly(self):
        FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Sans agence")
        self.client.force_login(self.alice)
        self.assertNotContains(self.client.get(reverse("liste_biens")), "Sans agence")
        rattacher_les_referentiels(apps)
        self.assertEqual(rattacher_les_referentiels(apps), 0)

    def test_a_lease_type_cited_by_one_agency_is_attached_to_it(self):
        libre = TYPE_BAIL.objects.create(designation="Cité")
        make(FICHE_AUTRE_INFOS, self.alice, type_bail=libre)
        rattacher_les_referentiels(apps)
        libre.refresh_from_db()
        self.assertEqual(libre.organisation, self.a)


class PanneDeBaseTests(Base):
    def test_a_database_outage_on_every_screen_including_the_deletion_is_a_readable_503(self):
        from unittest import mock

        from django.db import DatabaseError

        self.client.force_login(self.alice)
        cas = [("get", "liste_biens", []), ("post", "add_bien", []), ("get", "modifier_bien", [self.villa.pk]), ("post", "modifier_bien", [self.villa.pk]),
               ("get", "supprimer_bien", [self.villa.pk]), ("post", "supprimer_bien", [self.villa.pk]),
               ("get", "liste_types_bail", []), ("get", "supprimer_type_bail", [self.meuble.pk]), ("post", "supprimer_type_bail", [self.meuble.pk])]
        for methode, nom, arguments in cas:
            with self.subTest(route=nom, methode=methode), \
                    mock.patch("md_locative.views_referentiels.organisation_de", side_effect=DatabaseError("detail-de-base")), \
                    mock.patch("md_locative.forms.organisation_de", side_effect=DatabaseError("detail-de-base")):
                reponse = getattr(self.client, methode)(reverse(nom, args=arguments), {"designation": "nouveau"})
                self.assertEqual((reponse.status_code, reponse["Retry-After"]), (503, "30"))
                self.assertNotIn("detail-de-base", reponse.content.decode())
        self.assertTrue(FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=self.villa.pk).exists())


class CasLimitesTests(Base):
    def test_an_account_without_agency_creates_nothing(self):
        Membre.objects.filter(user=self.alice).delete()
        self.client.force_login(get_user_model().objects.get(pk=self.alice.pk))
        self.client.post(reverse("add_bien"), {"designation": "Orphelin"})
        self.assertFalse(FICHE_BIEN_LOCATIVE_locat.objects.filter(designation="Orphelin").exists())

    def test_a_good_cited_by_a_loan_or_a_condition_report_is_never_deleted_with_its_cascade(self):
        from md_finance.models import FICHE_PRET_IMMOBILIER

        pret = make(FICHE_PRET_IMMOBILIER, self.alice, bien=self.villa)
        self.client.force_login(self.alice)
        reponse = self.client.post(reverse("supprimer_bien", args=[self.villa.pk]), follow=True)
        self.assertContains(reponse, "Suppression impossible")
        self.assertTrue(FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=self.villa.pk).exists())
        self.assertTrue(type(pret).objects.filter(pk=pret.pk).exists())

    def test_the_confirmation_page_lists_what_blocks_and_hides_other_agencies(self):
        make(FICHE_DOSSIER_TRAVAUX, self.alice, bien=self.villa)
        self.client.force_login(self.alice)
        self.assertContains(self.client.get(reverse("supprimer_bien", args=[self.villa.pk])), "Cité par")
        self.assertEqual(self.client.get(reverse("supprimer_bien", args=[self.tour.pk])).status_code, 404)

    def test_an_anonymous_visitor_is_sent_to_sign_in_on_every_screen(self):
        for nom, arguments in (("liste_biens", []), ("add_bien", []), ("supprimer_bien", [self.villa.pk]), ("liste_types_bail", [])):
            with self.subTest(route=nom):
                self.assertEqual(self.client.get(reverse(nom, args=arguments)).status_code, 302)

    def test_renaming_to_the_name_of_another_good_of_the_agency_is_refused(self):
        FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Autre", organisation=self.a)
        self.client.force_login(self.alice)
        page = self.client.post(reverse("modifier_bien", args=[self.villa.pk]), {"designation": "AUTRE"})
        self.assertContains(page, "porte déjà cette désignation")
        self.villa.refresh_from_db()
        self.assertEqual(self.villa.designation, "Villa Alpha")

    def test_the_list_is_paginated_and_stays_in_the_agency(self):
        for n in range(60):
            FICHE_BIEN_LOCATIVE_locat.objects.create(designation=f"Lot {n:03d}", organisation=self.a)
        self.client.force_login(self.alice)
        page_1 = self.client.get(reverse("liste_biens"))
        self.assertContains(page_1, "Lot 000")
        self.assertNotContains(page_1, "Lot 059")
        self.assertContains(self.client.get(reverse("liste_biens") + "?page=2"), "Lot 059")
        self.assertNotContains(page_1, "Tour Bravo")


class ReprisesViaLaFicheParenteTests(Base):
    def test_a_lease_type_cited_through_the_parent_mandate_of_two_agencies_is_split(self):
        partage = TYPE_BAIL.objects.create(designation="Partagé")
        infos_a = make(FICHE_AUTRE_INFOS, self.alice, type_bail=partage)
        infos_b = make(FICHE_AUTRE_INFOS, self.bob, type_bail=partage)
        rattacher_les_referentiels(apps)
        infos_a.refresh_from_db()
        infos_b.refresh_from_db()
        self.assertEqual((infos_a.type_bail.organisation, infos_b.type_bail.organisation), (self.a, self.b))

    def test_the_first_replay_attaches_and_the_second_does_nothing(self):
        libre = TYPE_BAIL.objects.create(designation="Cité")
        make(FICHE_AUTRE_INFOS, self.alice, type_bail=libre)
        self.assertEqual(rattacher_les_referentiels(apps), 1)
        self.assertEqual(rattacher_les_referentiels(apps), 0)


class CasDeLaReprise(Base):
    def test_two_goods_whose_names_differ_only_by_case_do_not_break_the_backfill(self):
        """Avant B, rien n'empêchait « Villa » et « villa » dans une même agence : la contrainte d'unicité ne doit pas faire échouer la migration."""
        un = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Maison")
        deux = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="MAISON")
        make(FICHE_DOCUMENT, self.alice, bien=un)
        make(FICHE_DOCUMENT, self.alice, bien=deux)
        self.assertEqual(rattacher_les_referentiels(apps), 2)          # le premier est rattaché, le second fusionné avec lui, sans erreur d'unicité
        documents = FICHE_DOCUMENT.objects.filter(bien__designation__iexact="maison")
        self.assertEqual({d.bien_id for d in documents}, {FICHE_BIEN_LOCATIVE_locat.objects.get(designation="Maison").pk})
        self.assertEqual(FICHE_BIEN_LOCATIVE_locat.objects.filter(designation__iexact="maison").count(), 1)

    def test_a_name_already_taken_in_the_agency_merges_into_the_existing_element(self):
        existant = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Maison", organisation=self.a)
        autre = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="maison")
        document = make(FICHE_DOCUMENT, self.alice, bien=autre)
        self.assertEqual(rattacher_les_referentiels(apps), 1)
        document.refresh_from_db()
        self.assertEqual(document.bien_id, existant.pk)
        self.assertFalse(FICHE_BIEN_LOCATIVE_locat.objects.filter(pk=autre.pk).exists())

    def test_the_migration_declares_the_migrations_of_the_citing_applications(self):
        from importlib import import_module
        dependances = set(import_module("core.migrations.0013_reprise_des_referentiels").Migration.dependencies)
        self.assertIn(("core", "0011_reprise_agence_des_fiches"), dependances)


class ValeurDejaEnregistreeTests(Base):
    def test_a_record_citing_an_orphan_good_keeps_it_in_the_choice_list(self):
        from md_travaux.forms import DossierTravauxForm
        orphelin = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Orphelin cité")
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.alice, bien=orphelin)
        form = DossierTravauxForm(instance=dossier, user=self.alice)
        self.assertIn(orphelin, form.fields["bien"].queryset)
        self.assertNotIn(self.tour, form.fields["bien"].queryset)
