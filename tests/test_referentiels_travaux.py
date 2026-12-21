"""D-IAM-8 (suite de B) : les TYPES DE TRAVAUX et les LIEUX (locations) appartiennent à une agence, avec leurs écrans ; mêmes règles que les biens.

Les MODULES (accounts.Module) ne sont pas ici : c'est le catalogue payant de la plateforme (nom, prix, activation), commun à toutes les agences par construction.
"""
from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Organisation, Role
from core.rattachement import rattacher_les_referentiels
from md_locative.models import FICHE_LOCATION_locat
from md_travaux.forms import DossierTravauxForm
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_TYPE_TRAVAUX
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
        self.plomberie = FICHE_TYPE_TRAVAUX.objects.create(designation="Plomberie Alpha", organisation=self.a)
        self.toiture = FICHE_TYPE_TRAVAUX.objects.create(designation="Toiture Bravo", organisation=self.b)
        self.cave = FICHE_LOCATION_locat.objects.create(name="Cave Alpha", organisation=self.a)
        self.garage = FICHE_LOCATION_locat.objects.create(name="Garage Bravo", organisation=self.b)


class EcransTests(Base):
    def test_both_lists_show_only_the_elements_of_my_agency(self):
        self.client.force_login(self.alice)
        liste = self.client.get(reverse("liste_types_travaux"))
        self.assertContains(liste, "Plomberie Alpha")
        self.assertNotContains(liste, "Toiture Bravo")
        liste = self.client.get(reverse("liste_lieux"))
        self.assertContains(liste, "Cave Alpha")
        self.assertNotContains(liste, "Garage Bravo")

    def test_a_new_element_belongs_to_the_agency_of_its_author(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.post(reverse("add_type_travaux"), {"designation": "Peinture"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("add_lieu"), {"name": "Jardin"}).status_code, 302)
        self.assertEqual(FICHE_TYPE_TRAVAUX.objects.get(designation="Peinture").organisation, self.a)
        self.assertEqual(FICHE_LOCATION_locat.objects.get(name="Jardin").organisation, self.a)

    def test_an_element_of_another_agency_is_not_found_to_edit_or_delete(self):
        self.client.force_login(self.alice)
        for nom, autre in (("type_travaux", self.toiture), ("lieu", self.garage)):
            for route in (f"modifier_{nom}", f"supprimer_{nom}"):
                with self.subTest(route=route):
                    self.assertEqual(self.client.get(reverse(route, args=[autre.pk])).status_code, 404)
                    self.assertEqual(self.client.post(reverse(route, args=[autre.pk]), {"designation": "x", "name": "x"}).status_code, 404)
        self.toiture.refresh_from_db()
        self.assertEqual(self.toiture.designation, "Toiture Bravo")

    def test_the_same_name_is_allowed_in_another_agency_but_not_twice_in_one(self):
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(reverse("add_type_travaux"), {"designation": "plomberie alpha"}).status_code, 302)      # l'unicité n'est plus globale
        self.client.force_login(self.alice)
        page = self.client.post(reverse("add_type_travaux"), {"designation": "PLOMBERIE ALPHA"})
        self.assertContains(page, "porte déjà cette désignation")
        page = self.client.post(reverse("add_lieu"), {"name": "cave alpha"})
        self.assertContains(page, "porte déjà ce nom")

    def test_a_read_only_member_reads_but_cannot_write_or_delete(self):
        self.client.force_login(self.alain)
        self.assertEqual(self.client.get(reverse("liste_types_travaux")).status_code, 200)
        self.assertEqual(self.client.post(reverse("add_type_travaux"), {"designation": "Interdit"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("supprimer_lieu", args=[self.cave.pk])).status_code, 403)
        self.assertTrue(FICHE_LOCATION_locat.objects.filter(pk=self.cave.pk).exists())

    def test_an_element_cited_by_a_works_file_cannot_be_deleted_and_the_message_says_why(self):
        make(FICHE_DOSSIER_TRAVAUX, self.alice, type_travaux=self.plomberie, location=self.cave)
        self.client.force_login(self.alice)
        for route, element in (("supprimer_type_travaux", self.plomberie), ("supprimer_lieu", self.cave)):
            with self.subTest(route=route):
                self.assertContains(self.client.get(reverse(route, args=[element.pk])), "Cité par")
                reponse = self.client.post(reverse(route, args=[element.pk]), follow=True)
                self.assertContains(reponse, "Suppression impossible")
                self.assertTrue(type(element).objects.filter(pk=element.pk).exists())

    def test_an_unused_element_can_be_deleted_by_the_manager(self):
        libre = FICHE_TYPE_TRAVAUX.objects.create(designation="Libre", organisation=self.a)
        self.client.force_login(self.alice)
        self.client.post(reverse("supprimer_type_travaux", args=[libre.pk]))
        self.assertFalse(FICHE_TYPE_TRAVAUX.objects.filter(pk=libre.pk).exists())

    def test_the_goods_screens_of_b_still_work_after_the_refactoring(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse("liste_biens")).status_code, 200)
        self.assertEqual(self.client.get(reverse("liste_types_bail")).status_code, 200)


class ListesDeChoixTests(Base):
    def test_the_works_form_offers_only_my_agency_types_and_places(self):
        form = DossierTravauxForm(user=self.alice)
        self.assertIn(self.plomberie, form.fields["type_travaux"].queryset)
        self.assertNotIn(self.toiture, form.fields["type_travaux"].queryset)
        self.assertIn(self.cave, form.fields["location"].queryset)
        self.assertNotIn(self.garage, form.fields["location"].queryset)

    def test_an_identifier_of_another_agency_is_refused_by_the_form(self):
        donnees = {"reference_travaux": "T1", "designation": "x", "date_deb": "2026-01-01", "date_fin": "2026-02-01", "statut": "prevision"}
        form = DossierTravauxForm({**donnees, "type_travaux": self.toiture.pk, "location": self.garage.pk}, user=self.alice)
        self.assertFalse(form.is_valid())
        self.assertIn("type_travaux", form.errors)
        self.assertIn("location", form.errors)

    def test_a_record_keeps_its_orphan_values_in_the_lists(self):
        orphelin = FICHE_TYPE_TRAVAUX.objects.create(designation="Orphelin")
        lieu = FICHE_LOCATION_locat.objects.create(name="Lieu orphelin")
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.alice, type_travaux=orphelin, location=lieu)
        form = DossierTravauxForm(instance=dossier, user=self.alice)
        self.assertIn(orphelin, form.fields["type_travaux"].queryset)
        self.assertIn(lieu, form.fields["location"].queryset)


class ReprisesTests(Base):
    def test_an_element_cited_by_one_agency_only_is_attached_to_it(self):
        type_ = FICHE_TYPE_TRAVAUX.objects.create(designation="Cité par Alpha")
        lieu = FICHE_LOCATION_locat.objects.create(name="Lieu cité par Alpha")
        make(FICHE_DOSSIER_TRAVAUX, self.alice, type_travaux=type_, location=lieu)
        self.assertEqual(rattacher_les_referentiels(apps), 2)
        type_.refresh_from_db()
        lieu.refresh_from_db()
        self.assertEqual((type_.organisation, lieu.organisation), (self.a, self.a))
        self.assertEqual(rattacher_les_referentiels(apps), 0)

    def test_an_element_cited_by_two_agencies_is_split_one_copy_each(self):
        type_ = FICHE_TYPE_TRAVAUX.objects.create(designation="Partagé")
        dossier_a = make(FICHE_DOSSIER_TRAVAUX, self.alice, type_travaux=type_)
        dossier_b = make(FICHE_DOSSIER_TRAVAUX, self.bob, type_travaux=type_)
        rattacher_les_referentiels(apps)
        dossier_a.refresh_from_db()
        dossier_b.refresh_from_db()
        self.assertEqual((dossier_a.type_travaux.organisation, dossier_b.type_travaux.organisation), (self.a, self.b))
        self.assertEqual({dossier_a.type_travaux.designation, dossier_b.type_travaux.designation}, {"Partagé"})

    def test_a_name_differing_only_by_case_merges_into_the_existing_place(self):
        existant = FICHE_LOCATION_locat.objects.create(name="Parking", organisation=self.a)
        autre = FICHE_LOCATION_locat.objects.create(name="PARKING")
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.alice, location=autre, type_travaux=self.plomberie)
        rattacher_les_referentiels(apps)
        dossier.refresh_from_db()
        self.assertEqual(dossier.location_id, existant.pk)


class CoursesEtPannesTests(Base):
    def test_a_race_on_a_duplicate_is_a_form_error_for_both_label_fields(self):
        """Deux envois simultanés : la contrainte de la base refuse le second. Le message se pose sur le BON champ (`name` pour un lieu, `designation` pour un type)."""
        from unittest import mock

        from django.db import IntegrityError

        self.client.force_login(self.alice)
        for route, donnees, message in (("add_lieu", {"name": "Nouveau lieu"}, "porte déjà ce nom"),
                                        ("add_type_travaux", {"designation": "Nouveau type"}, "porte déjà cette désignation"),
                                        ("modifier_lieu", {"name": "Cave renommée"}, "porte déjà ce nom")):
            with self.subTest(route=route), mock.patch("django.db.models.base.Model.save", side_effect=IntegrityError("doublon")):
                args = [self.cave.pk] if route == "modifier_lieu" else []
                reponse = self.client.post(reverse(route, args=args), donnees)
                self.assertContains(reponse, message)

    def test_a_database_outage_on_every_new_screen_is_a_readable_503(self):
        from unittest import mock

        from django.db import DatabaseError

        self.client.force_login(self.alice)
        cas = [("get", "liste_lieux", []), ("post", "add_lieu", []), ("post", "modifier_lieu", [self.cave.pk]), ("get", "supprimer_lieu", [self.cave.pk]),
               ("post", "supprimer_lieu", [self.cave.pk]), ("get", "liste_types_travaux", []), ("post", "add_type_travaux", []),
               ("post", "modifier_type_travaux", [self.plomberie.pk]), ("get", "supprimer_type_travaux", [self.plomberie.pk]),
               ("post", "supprimer_type_travaux", [self.plomberie.pk])]
        for methode, nom, arguments in cas:
            with self.subTest(route=nom, methode=methode), \
                    mock.patch("md_locative.views_referentiels.organisation_de", side_effect=DatabaseError("detail-de-base")), \
                    mock.patch("md_locative.forms.organisation_de", side_effect=DatabaseError("detail-de-base")):
                reponse = getattr(self.client, methode)(reverse(nom, args=arguments), {"designation": "x", "name": "x"})
                self.assertEqual((reponse.status_code, reponse["Retry-After"]), (503, "30"))
                self.assertNotIn("detail-de-base", reponse.content.decode())


class CasLimitesTests(Base):
    def test_an_unused_place_is_deleted_and_its_confirmation_page_names_it(self):
        libre = FICHE_LOCATION_locat.objects.create(name="Lieu libre", organisation=self.a)
        self.client.force_login(self.alice)
        page = self.client.get(reverse("supprimer_lieu", args=[libre.pk]))
        self.assertContains(page, "ce lieu")
        self.assertEqual(self.client.post(reverse("supprimer_lieu", args=[libre.pk])).status_code, 302)
        self.assertFalse(FICHE_LOCATION_locat.objects.filter(pk=libre.pk).exists())

    def test_renaming_to_an_existing_name_of_the_agency_is_refused_for_both(self):
        FICHE_LOCATION_locat.objects.create(name="Autre lieu", organisation=self.a)
        FICHE_TYPE_TRAVAUX.objects.create(designation="Autre type", organisation=self.a)
        self.client.force_login(self.alice)
        self.assertContains(self.client.post(reverse("modifier_lieu", args=[self.cave.pk]), {"name": "AUTRE LIEU"}), "porte déjà ce nom")
        self.assertContains(self.client.post(reverse("modifier_type_travaux", args=[self.plomberie.pk]), {"designation": "autre type"}), "porte déjà cette désignation")
        self.cave.refresh_from_db()
        self.plomberie.refresh_from_db()
        self.assertEqual((self.cave.name, self.plomberie.designation), ("Cave Alpha", "Plomberie Alpha"))

    def test_an_account_without_agency_creates_neither_a_place_nor_a_work_type(self):
        Membre.objects.filter(user=self.alice).delete()
        self.client.force_login(get_user_model().objects.get(pk=self.alice.pk))
        self.client.post(reverse("add_lieu"), {"name": "Orphelin"})
        self.client.post(reverse("add_type_travaux"), {"designation": "Orphelin"})
        self.assertFalse(FICHE_LOCATION_locat.objects.filter(name="Orphelin").exists())
        self.assertFalse(FICHE_TYPE_TRAVAUX.objects.filter(designation="Orphelin").exists())

    def test_the_same_place_name_is_allowed_in_another_agency(self):
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(reverse("add_lieu"), {"name": "cave alpha"}).status_code, 302)

    def test_an_anonymous_visitor_is_sent_to_sign_in(self):
        for nom, arguments in (("liste_lieux", []), ("add_lieu", []), ("supprimer_lieu", [self.cave.pk]), ("liste_types_travaux", []),
                               ("modifier_type_travaux", [self.plomberie.pk])):
            with self.subTest(route=nom):
                self.assertEqual(self.client.get(reverse(nom, args=arguments)).status_code, 302)

    def test_both_lists_are_paginated_inside_the_agency(self):
        for n in range(60):
            FICHE_LOCATION_locat.objects.create(name=f"Lieu {n:03d}", organisation=self.a)
            FICHE_TYPE_TRAVAUX.objects.create(designation=f"Type {n:03d}", organisation=self.a)
        self.client.force_login(self.alice)
        for route, premier, dernier in (("liste_lieux", "Lieu 000", "Lieu 059"), ("liste_types_travaux", "Type 000", "Type 059")):
            with self.subTest(route=route):
                page_1 = self.client.get(reverse(route))
                self.assertContains(page_1, premier)
                self.assertNotContains(page_1, dernier)
                self.assertContains(self.client.get(reverse(route) + "?page=2"), dernier)

    def test_a_new_works_form_does_not_offer_an_orphan_without_agency(self):
        orphelin = FICHE_TYPE_TRAVAUX.objects.create(designation="Orphelin invisible")
        self.assertNotIn(orphelin, DossierTravauxForm(user=self.alice).fields["type_travaux"].queryset)

    def test_the_label_filter_only_reads_the_two_label_columns(self):
        from md_locative.templatetags.referentiels import libelle_du_referentiel
        self.assertEqual(libelle_du_referentiel(self.cave, "name"), "Cave Alpha")
        self.assertEqual(libelle_du_referentiel(self.plomberie, "designation"), "Plomberie Alpha")
        self.assertEqual(libelle_du_referentiel(self.cave, "organisation"), "")        # jamais un attribut arbitraire


class CitationsSansColonneAgenceTests(Base):
    """Une intervention n'a pas d'agence propre : son agence est celle de son dossier de travaux (ou de son sinistre, ou de son ordre de service)."""

    def test_a_good_cited_only_by_an_intervention_follows_the_agency_of_its_works_file(self):
        from md_locative.models import FICHE_BIEN_LOCATIVE_locat
        from md_travaux.models import FICHE_INTERVENTION

        bien = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Cité par une intervention")
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.alice)
        make(FICHE_INTERVENTION, self.alice, lieu_interv_bien=bien, dossier_travaux=dossier)
        rattacher_les_referentiels(apps)
        bien.refresh_from_db()
        self.assertEqual(bien.organisation, self.a)

    def test_a_good_cited_by_the_interventions_of_two_agencies_is_split(self):
        from md_locative.models import FICHE_BIEN_LOCATIVE_locat
        from md_travaux.models import FICHE_INTERVENTION

        bien = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Partagé par interventions")
        inter_a = make(FICHE_INTERVENTION, self.alice, lieu_interv_bien=bien, dossier_travaux=make(FICHE_DOSSIER_TRAVAUX, self.alice))
        inter_b = make(FICHE_INTERVENTION, self.bob, lieu_interv_bien=bien, dossier_travaux=make(FICHE_DOSSIER_TRAVAUX, self.bob))
        rattacher_les_referentiels(apps)
        inter_a.refresh_from_db()
        inter_b.refresh_from_db()
        self.assertEqual((inter_a.lieu_interv_bien.organisation, inter_b.lieu_interv_bien.organisation), (self.a, self.b))

    def test_a_good_cited_by_an_agency_and_by_a_record_without_any_agency_link_goes_to_the_agency_and_keeps_that_record(self):
        from md_locative.models import FICHE_BIEN_LOCATIVE_locat
        from md_travaux.models import FICHE_EQUIPEMENT_GESTION_LOCATIVE

        bien = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Cité aussi par un équipement")
        make(FICHE_DOSSIER_TRAVAUX, self.alice, bien=bien)
        equipement = make(FICHE_EQUIPEMENT_GESTION_LOCATIVE, self.alice, location=bien)
        rattacher_les_referentiels(apps)
        bien.refresh_from_db()
        equipement.refresh_from_db()
        self.assertEqual((bien.organisation, equipement.location_id), (self.a, bien.pk))      # rien n'est supprimé : une citation sans agence connue garde l'élément

    def test_a_good_cited_only_by_a_record_without_any_agency_link_stays_untouched(self):
        from md_locative.models import FICHE_BIEN_LOCATIVE_locat
        from md_travaux.models import FICHE_EQUIPEMENT_GESTION_LOCATIVE

        bien = FICHE_BIEN_LOCATIVE_locat.objects.create(designation="Cité par un équipement seul")
        make(FICHE_EQUIPEMENT_GESTION_LOCATIVE, self.alice, location=bien)
        self.assertEqual(rattacher_les_referentiels(apps), 0)
        bien.refresh_from_db()
        self.assertIsNone(bien.organisation)

    def test_splitting_only_repoints_the_rows_of_each_agency(self):
        type_ = FICHE_TYPE_TRAVAUX.objects.create(designation="À éclater")
        a1, a2 = make(FICHE_DOSSIER_TRAVAUX, self.alice, type_travaux=type_), make(FICHE_DOSSIER_TRAVAUX, self.alice, type_travaux=type_)
        b1 = make(FICHE_DOSSIER_TRAVAUX, self.bob, type_travaux=type_)
        avant = FICHE_DOSSIER_TRAVAUX.objects.count()
        rattacher_les_referentiels(apps)
        for dossier in (a1, a2, b1):
            dossier.refresh_from_db()
        self.assertEqual(a1.type_travaux_id, a2.type_travaux_id)                  # deux fiches d'une même agence partagent la même copie
        self.assertNotEqual(a1.type_travaux_id, b1.type_travaux_id)
        self.assertEqual(FICHE_DOSSIER_TRAVAUX.objects.count(), avant)           # aucune fiche perdue
