"""P6.1 : locataires. Liste, création, modification et suppression, limitées à l'agence, avec les rôles et la piste d'audit.

Hypothèses de départ (à valider avec de vrais utilisateurs, aucun entretien n'a eu lieu) : un locataire a un nom,
une adresse e-mail et un téléphone facultatifs, et une adresse postale facultative.
"""
from unittest import mock

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import resolve, reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_locative.forms import LocataireForm
from md_locative.models import FICHE_LOCATAIRE_locat
from tests.factories import make


def tenant(owner, name="Camille Martin", email="camille@exemple.test", **extra):
    return FICHE_LOCATAIRE_locat.objects.create(user=owner, name=name, email=email, **extra)


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")        # gérante (agence A)
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")              # collaborateur (agence A)
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")              # lecture seule (agence A)
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")        # gérante (agence C)
        agency = self.alice.membre.organisation
        Membre.objects.filter(user=self.bob).update(organisation=agency, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agency, role=Role.LECTURE_SEULE)

    def as_user(self, user):
        self.client.force_login(user)
        return self.client


class ModelTests(Base):
    def test_the_same_email_twice_in_one_account_is_refused_by_the_database(self):
        tenant(self.alice)
        with self.assertRaises(IntegrityError), transaction.atomic():
            tenant(self.alice, name="Autre")

    def test_the_same_email_in_two_accounts_is_allowed(self):
        tenant(self.alice)
        tenant(self.carol)

    def test_many_tenants_without_email_are_allowed_in_one_account(self):
        tenant(self.alice, name="A", email="")
        tenant(self.alice, name="B", email="")

    def test_phone_and_postal_address_are_optional(self):
        locataire = make(FICHE_LOCATAIRE_locat, self.alice)
        self.assertEqual(locataire.user, self.alice)
        self.assertEqual(str(locataire), locataire.name)


class ListTests(Base):
    def test_the_list_shows_name_email_and_phone(self):
        tenant(self.alice, telephone="06 12 34 56 78")
        page = self.as_user(self.alice).get(reverse("liste_locataires"))
        self.assertEqual(page.status_code, 200)
        for text in ("Camille Martin", "camille@exemple.test", "06 12 34 56 78"):
            self.assertContains(page, text)

    def test_every_role_of_the_agency_can_read_it(self):
        tenant(self.alice)
        for user in (self.alice, self.bob, self.lea):
            with self.subTest(user=user.username):
                self.assertContains(self.as_user(user).get(reverse("liste_locataires")), "Camille Martin")

    def test_another_agency_sees_nothing(self):
        tenant(self.alice)
        page = self.as_user(self.carol).get(reverse("liste_locataires"))
        self.assertNotContains(page, "Camille Martin")
        self.assertContains(page, "Aucun locataire")

    def test_tenants_are_sorted_by_name(self):
        tenant(self.alice, name="Zoé", email="z@exemple.test")
        tenant(self.alice, name="Adam", email="a@exemple.test")
        body = self.as_user(self.alice).get(reverse("liste_locataires")).content.decode()
        self.assertLess(body.index("Adam"), body.index("Zoé"))

    def test_a_signed_out_visitor_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(reverse("liste_locataires")).status_code, 302)

    def test_names_are_escaped(self):
        tenant(self.alice, name="<script>alert(1)</script>")
        self.assertNotContains(self.as_user(self.alice).get(reverse("liste_locataires")), "<script>alert(1)</script>")

    def test_actions_depend_on_the_role(self):
        locataire = tenant(self.alice)
        page = self.as_user(self.alice).get(reverse("liste_locataires"))
        self.assertContains(page, reverse("modifier_locataire", args=[locataire.pk]))
        self.assertContains(page, reverse("supprimer_locataire", args=[locataire.pk]))
        self.assertContains(page, reverse("add_locataire"))

    def test_the_navigation_leads_to_the_tenants(self):
        # Le menu est organisé par activité : « Location » regroupe mandats, baux, locataires et propriétaires (deux clics depuis l'accueil).
        self.assertContains(self.as_user(self.alice).get(reverse("index_annones")), '<span class="lien-menu__texte">Location</span></a>')
        self.assertContains(self.as_user(self.alice).get(reverse("liste_baux")), reverse("liste_locataires"))


class CreateTests(Base):
    DATA = {"name": "  Camille Martin ", "email": " Camille@Exemple.test ", "telephone": "0612345678", "adress": "1 rue X"}

    def test_the_form_is_shown(self):
        self.assertEqual(self.as_user(self.alice).get(reverse("add_locataire")).status_code, 200)

    def test_a_valid_form_creates_a_tenant_of_the_connected_account_and_returns_to_the_list(self):
        response = self.as_user(self.bob).post(reverse("add_locataire"), self.DATA)
        self.assertRedirects(response, reverse("liste_locataires"), fetch_redirect_response=False)
        created = FICHE_LOCATAIRE_locat.objects.get()
        self.assertEqual(created.user, self.bob)
        self.assertEqual((created.name, created.email), ("Camille Martin", "Camille@Exemple.test"))

    def test_the_owner_of_the_record_cannot_be_forged_through_the_form(self):
        self.as_user(self.alice).post(reverse("add_locataire"), {**self.DATA, "user": self.carol.pk})
        self.assertEqual(FICHE_LOCATAIRE_locat.objects.get().user, self.alice)

    def test_the_name_is_required(self):
        page = self.as_user(self.alice).post(reverse("add_locataire"), {**self.DATA, "name": "   "})
        self.assertEqual(page.status_code, 200)
        self.assertFalse(FICHE_LOCATAIRE_locat.objects.exists())

    def test_an_invalid_email_is_refused_with_a_message(self):
        page = self.as_user(self.alice).post(reverse("add_locataire"), {**self.DATA, "email": "pas-un-email"})
        self.assertEqual(page.status_code, 200)
        self.assertFalse(FICHE_LOCATAIRE_locat.objects.exists())
        self.assertContains(page, "valide")  # le message de Django, dans la langue du site

    def test_the_email_may_be_left_blank(self):
        self.as_user(self.alice).post(reverse("add_locataire"), {**self.DATA, "email": ""})
        self.assertEqual(FICHE_LOCATAIRE_locat.objects.get().email, "")

    def test_a_duplicate_email_in_the_agency_is_refused_ignoring_case_even_from_a_colleague(self):
        tenant(self.alice, email="camille@exemple.test")
        page = self.as_user(self.bob).post(reverse("add_locataire"), self.DATA)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "déjà")
        self.assertEqual(FICHE_LOCATAIRE_locat.objects.count(), 1)

    def test_the_same_email_is_allowed_in_another_agency(self):
        tenant(self.alice, email="camille@exemple.test")
        self.as_user(self.carol).post(reverse("add_locataire"), self.DATA)
        self.assertEqual(FICHE_LOCATAIRE_locat.objects.count(), 2)

    def test_a_race_between_two_submissions_ends_on_a_form_error_not_a_500(self):
        """Deux envois simultanés passent tous deux le contrôle du formulaire ; la base refuse le second."""
        tenant(self.alice, email="camille@exemple.test")
        with mock.patch.object(LocataireForm, "clean_email", lambda form: form.cleaned_data["email"].strip()):
            # Même casse que la fiche existante : la contrainte de la base distingue les majuscules (le formulaire, non).
            page = self.as_user(self.alice).post(reverse("add_locataire"), {**self.DATA, "email": "camille@exemple.test"})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "déjà")
        self.assertEqual(FICHE_LOCATAIRE_locat.objects.count(), 1)

    def test_read_only_users_cannot_create(self):
        response = self.as_user(self.lea).post(reverse("add_locataire"), self.DATA)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(FICHE_LOCATAIRE_locat.objects.exists())

    def test_an_overlong_name_is_refused_rather_than_failing_in_the_database(self):
        page = self.as_user(self.alice).post(reverse("add_locataire"), {**self.DATA, "name": "x" * 201})
        self.assertEqual(page.status_code, 200)


class EditTests(Base):
    def test_a_collaborator_can_edit_a_colleagues_tenant_and_the_owner_stays(self):
        locataire = tenant(self.alice)
        response = self.as_user(self.bob).post(reverse("modifier_locataire", args=[locataire.pk]),
                                               {"name": "Camille Durand", "email": "camille@exemple.test", "telephone": "", "adress": ""})
        self.assertRedirects(response, reverse("liste_locataires"), fetch_redirect_response=False)
        locataire.refresh_from_db()
        self.assertEqual((locataire.name, locataire.user), ("Camille Durand", self.alice))

    def test_the_form_is_prefilled(self):
        locataire = tenant(self.alice, telephone="0612345678")
        page = self.as_user(self.alice).get(reverse("modifier_locataire", args=[locataire.pk]))
        self.assertContains(page, "Camille Martin")
        self.assertContains(page, "0612345678")

    def test_keeping_the_same_email_is_not_a_duplicate(self):
        locataire = tenant(self.alice)
        response = self.as_user(self.alice).post(reverse("modifier_locataire", args=[locataire.pk]),
                                                 {"name": "Nouveau nom", "email": "camille@exemple.test"})
        self.assertEqual(response.status_code, 302)

    def test_taking_another_tenants_email_is_refused(self):
        tenant(self.alice, name="Autre", email="autre@exemple.test")
        locataire = tenant(self.alice)
        page = self.as_user(self.alice).post(reverse("modifier_locataire", args=[locataire.pk]),
                                             {"name": "Camille", "email": "autre@exemple.test"})
        self.assertEqual(page.status_code, 200)
        locataire.refresh_from_db()
        self.assertEqual(locataire.email, "camille@exemple.test")

    def test_another_agencys_tenant_is_a_404_to_read_and_to_write(self):
        locataire = tenant(self.alice)
        url = reverse("modifier_locataire", args=[locataire.pk])
        self.assertEqual(self.as_user(self.carol).get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"name": "Piraté", "email": "x@exemple.test"}).status_code, 404)
        locataire.refresh_from_db()
        self.assertEqual(locataire.name, "Camille Martin")

    def test_read_only_users_cannot_edit(self):
        locataire = tenant(self.alice)
        self.assertEqual(self.as_user(self.lea).post(reverse("modifier_locataire", args=[locataire.pk]),
                                                     {"name": "X", "email": "x@exemple.test"}).status_code, 403)

    def test_an_unknown_tenant_is_a_404(self):
        self.assertEqual(self.as_user(self.alice).get(reverse("modifier_locataire", args=[10 ** 9])).status_code, 404)


class DeleteTests(Base):
    def test_the_manager_sees_a_confirmation_and_a_get_deletes_nothing(self):
        locataire = tenant(self.alice)
        page = self.as_user(self.alice).get(reverse("supprimer_locataire", args=[locataire.pk]))
        self.assertContains(page, "Camille Martin")
        self.assertTrue(FICHE_LOCATAIRE_locat.objects.filter(pk=locataire.pk).exists())

    def test_the_manager_deletes_with_a_post_and_the_deletion_is_audited(self):
        locataire = tenant(self.alice)
        response = self.as_user(self.alice).post(reverse("supprimer_locataire", args=[locataire.pk]))
        self.assertRedirects(response, reverse("liste_locataires"), fetch_redirect_response=False)
        self.assertFalse(FICHE_LOCATAIRE_locat.objects.exists())
        event = AuditEvent.objects.get(action=Action.SUPPRESSION)
        self.assertEqual(event.objet_type, "md_locative.fiche_locataire_locat")
        self.assertEqual(event.objet_id, str(locataire.pk))

    def test_a_collaborator_and_a_reader_cannot_delete(self):
        locataire = tenant(self.alice)
        for user in (self.bob, self.lea):
            with self.subTest(user=user.username):
                self.assertEqual(self.as_user(user).post(reverse("supprimer_locataire", args=[locataire.pk])).status_code, 403)
        self.assertTrue(FICHE_LOCATAIRE_locat.objects.exists())

    def test_another_agencys_manager_cannot_delete_it(self):
        locataire = tenant(self.alice)
        self.assertEqual(self.as_user(self.carol).post(reverse("supprimer_locataire", args=[locataire.pk])).status_code, 404)
        self.assertTrue(FICHE_LOCATAIRE_locat.objects.exists())

    def test_the_route_name_carries_the_deletion_marker_that_reserves_it_to_the_manager(self):
        """Le contrôle des rôles se fonde sur le NOM de la route, pas sur son adresse."""
        self.assertIn("supprim", resolve(reverse("supprimer_locataire", args=[1])).url_name)
