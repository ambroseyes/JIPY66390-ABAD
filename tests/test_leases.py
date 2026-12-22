"""P6.2 : baux. Un bail relie un locataire principal (et, en option, des colocataires) à un loyer et à une période.

Hypothèses de départ (aucun entretien client n'a eu lieu) : le bien est décrit en texte libre (la table des biens est
commune à toutes les agences : elle ne peut pas être proposée sans fuite), le type de bail est une liste fixe, le
propriétaire est facultatif, la date de fin peut être vide (durée indéterminée).
"""
import datetime
import tempfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat, FICHE_PROPRIETAIRE_locat

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
MANY_LEASES = 8
TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="abad-leases-media-")


def tenant(owner, name, email=""):
    return FICHE_LOCATAIRE_locat.objects.create(user=owner, name=name, email=email)


def lease(owner, who, reference="BAIL-A", start=-100, end=265, rent="650.00", **extra):
    """Un bail de `owner` pour le locataire `who` ; `start` et `end` en jours à partir d'aujourd'hui (`end` None = indéterminé)."""
    return FICHE_CONTRAT_BAIL_locat.objects.create(
        user=owner, designation=reference, locataire=who, date_debut=TODAY + start * DAY,
        date_fin=None if end is None else TODAY + end * DAY, loyer_mensuel=Decimal(rent),
        adresse_du_bien="12 rue de l'Exemple", **extra)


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
        self.camille = tenant(self.alice, "Camille Martin", "camille@exemple.test")
        self.dina = tenant(self.alice, "Dina Roux")
        self.stranger = tenant(self.carol, "Étranger Autre-Agence")
        self.owner = FICHE_PROPRIETAIRE_locat.objects.create(user=self.alice, name="SCI Test", email="sci@exemple.test")
        self.foreign_owner = FICHE_PROPRIETAIRE_locat.objects.create(user=self.carol, name="Proprio Autre", email="p@exemple.test")

    def as_user(self, user):
        self.client.force_login(user)
        return self.client

    def form_data(self, **override):
        data = {"designation": "BAIL-NEW", "nature": "habitation", "locataire": self.camille.pk,
                "adresse_du_bien": "3 avenue du Test", "date_debut": TODAY.isoformat(), "date_fin": (TODAY + 365 * DAY).isoformat(),
                "loyer_mensuel": "700.00", "charges_mensuelles": "50.00", "depot_garantie": "700.00"}
        data.update(override)
        return data


class ModelTests(Base):
    def test_status_follows_the_dates_and_the_end_day_is_inclusive(self):
        cases = {"A venir": (5, 100), "En cours (premier jour)": (0, 100), "En cours (dernier jour)": (-100, 0),
                 "Terminé (lendemain)": (-100, -1), "Durée indéterminée": (-100, None)}
        expected = {"A venir": "À venir", "En cours (premier jour)": "En cours", "En cours (dernier jour)": "En cours",
                    "Terminé (lendemain)": "Terminé", "Durée indéterminée": "En cours"}
        for label, (start, end) in cases.items():
            with self.subTest(case=label):
                bail = lease(self.alice, self.camille, reference=f"B-{label}", start=start, end=end)
                self.assertEqual(bail.statut(TODAY), expected[label])

    def test_the_database_refuses_an_end_before_the_start(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            lease(self.alice, self.camille, start=10, end=5)

    def test_the_database_refuses_a_negative_rent(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            lease(self.alice, self.camille, rent="-1")

    def test_the_same_reference_twice_in_one_account_is_refused_by_the_database(self):
        lease(self.alice, self.camille)
        with self.assertRaises(IntegrityError), transaction.atomic():
            lease(self.alice, self.dina)

    def test_the_same_reference_in_two_accounts_is_allowed(self):
        lease(self.alice, self.camille)
        lease(self.carol, self.stranger)

    def test_a_tenant_with_a_lease_cannot_be_deleted_at_the_database_level(self):
        lease(self.alice, self.camille)
        with self.assertRaises(ProtectedError):
            self.camille.delete()

    def test_str_is_the_reference(self):
        self.assertEqual(str(lease(self.alice, self.camille, reference="BAIL-XYZ")), "BAIL-XYZ")


class ListTests(Base):
    def test_the_list_shows_reference_tenant_status_and_rent(self):
        lease(self.alice, self.camille, reference="BAIL-A", rent="650.00")
        page = self.as_user(self.alice).get(reverse("liste_baux"))
        self.assertEqual(page.status_code, 200)
        for text in ("BAIL-A", "Camille Martin", "En cours", "650"):
            self.assertContains(page, text)

    def test_each_status_is_shown_for_its_own_lease(self):
        lease(self.alice, self.camille, reference="B-COURS", start=-10, end=100)
        lease(self.alice, self.camille, reference="B-FINI", start=-300, end=-10)
        lease(self.alice, self.camille, reference="B-FUTUR", start=10, end=200)
        rows = self.as_user(self.alice).get(reverse("liste_baux")).content.decode().split("<tr>")[1:]
        expected = {"B-COURS": "En cours", "B-FINI": "Terminé", "B-FUTUR": "À venir"}
        for row in rows:
            for reference, status in expected.items():
                if reference in row:
                    with self.subTest(bail=reference):
                        self.assertIn(status, row)
                        for other in set(expected.values()) - {status}:
                            self.assertNotIn(other, row)

    def test_co_tenants_are_listed_with_the_main_tenant(self):
        bail = lease(self.alice, self.camille)
        bail.colocataires.add(self.dina)
        self.assertContains(self.as_user(self.alice).get(reverse("liste_baux")), "Dina Roux")

    def test_every_role_of_the_agency_can_read_and_another_agency_sees_nothing(self):
        lease(self.alice, self.camille, reference="BAIL-A")
        for user in (self.alice, self.bob, self.lea):
            with self.subTest(user=user.username):
                self.assertContains(self.as_user(user).get(reverse("liste_baux")), "BAIL-A")
        page = self.as_user(self.carol).get(reverse("liste_baux"))
        self.assertNotContains(page, "BAIL-A")
        self.assertContains(page, "Aucun bail")

    def test_a_signed_out_visitor_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(reverse("liste_baux")).status_code, 302)

    def test_text_is_escaped(self):
        lease(self.alice, self.camille, reference="<script>alert(1)</script>")
        self.assertNotContains(self.as_user(self.alice).get(reverse("liste_baux")), "<script>alert(1)</script>")

    def test_the_number_of_queries_does_not_grow_with_the_number_of_leases(self):
        lease(self.alice, self.camille, reference="B-0").colocataires.add(self.dina)
        self.client.force_login(self.alice)
        with CaptureQueriesContext(connection) as few:
            self.client.get(reverse("liste_baux"))
        for index in range(MANY_LEASES):
            lease(self.alice, self.camille, reference=f"B-{index + 1}").colocataires.add(self.dina)
        with CaptureQueriesContext(connection) as many:
            self.client.get(reverse("liste_baux"))
        self.assertEqual(len(many), len(few), "une requête par bail (N+1) est apparue")

    def test_actions_and_navigation(self):
        bail = lease(self.alice, self.camille)
        page = self.as_user(self.alice).get(reverse("liste_baux"))
        for name in ("modifier_bail", "supprimer_bail"):
            self.assertContains(page, reverse(name, args=[bail.pk]))
        self.assertContains(page, reverse("add_bail"))
        self.assertContains(self.client.get(reverse("index_annones")), reverse("liste_baux"))


class CreateTests(Base):
    def test_the_form_only_offers_the_agencys_tenants_and_owners(self):
        page = self.as_user(self.alice).get(reverse("add_bail"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Camille Martin")
        self.assertNotContains(page, "Étranger Autre-Agence")
        self.assertContains(page, "SCI Test")
        self.assertNotContains(page, "Proprio Autre")

    def test_a_valid_form_creates_a_lease_of_the_connected_account(self):
        data = self.form_data(colocataires=[self.dina.pk], proprietaire=self.owner.pk)
        response = self.as_user(self.bob).post(reverse("add_bail"), data)
        self.assertRedirects(response, reverse("liste_baux"), fetch_redirect_response=False)
        bail = FICHE_CONTRAT_BAIL_locat.objects.get()
        self.assertEqual((bail.user, bail.locataire, bail.proprietaire), (self.bob, self.camille, self.owner))
        self.assertEqual(list(bail.colocataires.all()), [self.dina])
        self.assertEqual(bail.loyer_mensuel, Decimal("700.00"))

    def test_the_end_date_and_the_amounts_other_than_rent_are_optional(self):
        data = self.form_data(date_fin="", charges_mensuelles="", depot_garantie="")
        self.as_user(self.alice).post(reverse("add_bail"), data)
        bail = FICHE_CONTRAT_BAIL_locat.objects.get()
        self.assertIsNone(bail.date_fin)
        self.assertEqual((bail.charges_mensuelles, bail.depot_garantie), (Decimal("0"), Decimal("0")))

    def test_the_owner_of_the_record_cannot_be_forged(self):
        self.as_user(self.alice).post(reverse("add_bail"), self.form_data(user=self.carol.pk))
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.get().user, self.alice)

    def test_a_tenant_of_another_agency_is_refused(self):
        page = self.as_user(self.alice).post(reverse("add_bail"), self.form_data(locataire=self.stranger.pk))
        self.assertEqual(page.status_code, 200)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_a_co_tenant_or_an_owner_of_another_agency_is_refused(self):
        for override in ({"colocataires": [self.stranger.pk]}, {"proprietaire": self.foreign_owner.pk}):
            with self.subTest(override=list(override)):
                page = self.as_user(self.alice).post(reverse("add_bail"), self.form_data(**override))
                self.assertEqual(page.status_code, 200)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_the_main_tenant_cannot_also_be_a_co_tenant(self):
        page = self.as_user(self.alice).post(reverse("add_bail"), self.form_data(colocataires=[self.camille.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "locataire principal")
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_an_end_before_the_start_is_refused_with_a_message(self):
        page = self.as_user(self.alice).post(reverse("add_bail"), self.form_data(date_fin=(TODAY - DAY).isoformat()))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "postérieure")
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_a_negative_or_absurd_rent_is_refused(self):
        for rent in ("-5", "abc", "99999999999"):
            with self.subTest(rent=rent):
                page = self.as_user(self.alice).post(reverse("add_bail"), self.form_data(loyer_mensuel=rent))
                self.assertEqual(page.status_code, 200)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_required_fields(self):
        for field in ("designation", "locataire", "date_debut", "loyer_mensuel", "nature"):
            with self.subTest(missing=field):
                page = self.as_user(self.alice).post(reverse("add_bail"), self.form_data(**{field: ""}))
                self.assertEqual(page.status_code, 200)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_an_unknown_nature_is_refused(self):
        self.assertEqual(self.as_user(self.alice).post(reverse("add_bail"), self.form_data(nature="inconnue")).status_code, 200)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_a_duplicate_reference_in_the_agency_is_refused_ignoring_case_even_from_a_colleague(self):
        lease(self.alice, self.camille, reference="BAIL-NEW")
        page = self.as_user(self.bob).post(reverse("add_bail"), self.form_data(designation="  bail-new "))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "déjà")
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.count(), 1)

    def test_the_same_reference_is_allowed_in_another_agency(self):
        lease(self.alice, self.camille, reference="BAIL-NEW")
        self.as_user(self.carol).post(reverse("add_bail"), self.form_data(locataire=self.stranger.pk))
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.count(), 2)

    def test_read_only_users_cannot_create(self):
        self.assertEqual(self.as_user(self.lea).post(reverse("add_bail"), self.form_data()).status_code, 403)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())


class EditTests(Base):
    def test_a_collaborator_edits_a_colleagues_lease_and_the_account_stays(self):
        bail = lease(self.alice, self.camille)
        data = self.form_data(designation="BAIL-A", loyer_mensuel="800.00", colocataires=[self.dina.pk])
        response = self.as_user(self.bob).post(reverse("modifier_bail", args=[bail.pk]), data)
        self.assertRedirects(response, reverse("liste_baux"), fetch_redirect_response=False)
        bail.refresh_from_db()
        self.assertEqual((bail.loyer_mensuel, bail.user), (Decimal("800.00"), self.alice))
        self.assertEqual(list(bail.colocataires.all()), [self.dina])

    def test_removing_the_co_tenants_empties_the_list(self):
        bail = lease(self.alice, self.camille)
        bail.colocataires.add(self.dina)
        self.as_user(self.alice).post(reverse("modifier_bail", args=[bail.pk]), self.form_data(designation="BAIL-A"))
        self.assertEqual(bail.colocataires.count(), 0)

    def test_the_form_is_prefilled_and_keeping_the_same_reference_is_not_a_duplicate(self):
        bail = lease(self.alice, self.camille, reference="BAIL-A")
        self.assertContains(self.as_user(self.alice).get(reverse("modifier_bail", args=[bail.pk])), "BAIL-A")
        self.assertEqual(self.client.post(reverse("modifier_bail", args=[bail.pk]),
                                          self.form_data(designation="BAIL-A")).status_code, 302)

    def test_taking_another_leases_reference_is_refused(self):
        lease(self.alice, self.dina, reference="BAIL-B")
        bail = lease(self.alice, self.camille, reference="BAIL-A")
        page = self.as_user(self.alice).post(reverse("modifier_bail", args=[bail.pk]), self.form_data(designation="BAIL-B"))
        self.assertEqual(page.status_code, 200)

    def test_another_agencys_lease_is_a_404_to_read_and_to_write(self):
        bail = lease(self.alice, self.camille)
        url = reverse("modifier_bail", args=[bail.pk])
        self.assertEqual(self.as_user(self.carol).get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.form_data(locataire=self.stranger.pk)).status_code, 404)
        bail.refresh_from_db()
        self.assertEqual(bail.locataire, self.camille)

    def test_read_only_users_cannot_edit(self):
        bail = lease(self.alice, self.camille)
        self.assertEqual(self.as_user(self.lea).post(reverse("modifier_bail", args=[bail.pk]), self.form_data()).status_code, 403)


class DeleteTests(Base):
    def test_the_manager_confirms_then_deletes_and_the_deletion_is_audited(self):
        bail = lease(self.alice, self.camille)
        url = reverse("supprimer_bail", args=[bail.pk])
        self.assertContains(self.as_user(self.alice).get(url), "BAIL-A")
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.exists(), "un GET ne supprime rien")
        self.assertRedirects(self.client.post(url), reverse("liste_baux"), fetch_redirect_response=False)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())
        self.assertEqual(AuditEvent.objects.get(action=Action.SUPPRESSION).objet_id, str(bail.pk))

    def test_the_tenants_survive_the_deletion_of_their_lease(self):
        bail = lease(self.alice, self.camille)
        bail.colocataires.add(self.dina)
        self.as_user(self.alice).post(reverse("supprimer_bail", args=[bail.pk]))
        self.assertEqual(FICHE_LOCATAIRE_locat.objects.filter(user=self.alice).count(), 2)

    def test_a_collaborator_a_reader_and_another_agency_cannot_delete(self):
        bail = lease(self.alice, self.camille)
        url = reverse("supprimer_bail", args=[bail.pk])
        for user, status in ((self.bob, 403), (self.lea, 403), (self.carol, 404)):
            with self.subTest(user=user.username):
                self.assertEqual(self.as_user(user).post(url).status_code, status)
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.exists())

    @override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
    def test_a_lease_with_documents_cannot_be_deleted(self):
        """Les documents pointent vers le bail sans suppression en cascade : supprimer le bail casserait leur lien."""
        bail = lease(self.alice, self.camille)
        classeur = FICHE_CLASSEUR.objects.create(user=self.alice, name="Classeur")
        FICHE_DOCUMENT.objects.create(user=self.alice, name="Contrat signé", classeur=classeur, bail=bail,
                                      fichier=ContentFile(b"x", name="contrat.txt"))
        response = self.as_user(self.alice).post(reverse("supprimer_bail", args=[bail.pk]), follow=True)
        self.assertContains(response, "document")
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail.pk).exists())

    def test_a_lease_with_an_inspection_report_is_refused_with_an_explicit_reason(self):
        """D-R-09 : une relation protégée récente (état des lieux) donne un refus explicite, pas le message sur les relances et règlements."""
        from md_etat_lieu.models import EtatDesLieux
        bail = lease(self.alice, self.camille)
        EtatDesLieux.objects.create(user=self.alice, organisation=bail.organisation, bail=bail, type="entree", date_constat=datetime.date(2026, 1, 5))
        response = self.as_user(self.alice).post(reverse("supprimer_bail", args=[bail.pk]), follow=True)
        contenu = response.content.decode()
        self.assertIn("1 états des lieux", contenu)
        self.assertIn("ne peut pas être supprimé", contenu)
        self.assertNotIn("relances, règlements ou documents", contenu)
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail.pk).exists())

    def test_the_confirmation_page_lists_the_protected_relations(self):
        from md_etat_lieu.models import EtatDesLieux
        bail = lease(self.alice, self.camille)
        EtatDesLieux.objects.create(user=self.alice, organisation=bail.organisation, bail=bail, type="entree", date_constat=datetime.date(2026, 1, 5))
        self.assertContains(self.as_user(self.alice).get(reverse("supprimer_bail", args=[bail.pk])), "États des lieux")

    def test_the_route_name_carries_the_deletion_marker(self):
        from django.urls import resolve
        self.assertIn("supprim", resolve(reverse("supprimer_bail", args=[1])).url_name)


class TenantDeletionGuardTests(Base):
    """Le garde de P6.1 annoncé : un locataire lié à un bail (principal ou colocataire) ne se supprime pas."""

    def test_a_main_tenant_with_a_lease_cannot_be_deleted_and_the_user_is_told_why(self):
        lease(self.alice, self.camille, reference="BAIL-A")
        response = self.as_user(self.alice).post(reverse("supprimer_locataire", args=[self.camille.pk]), follow=True)
        self.assertContains(response, "BAIL-A")
        self.assertTrue(FICHE_LOCATAIRE_locat.objects.filter(pk=self.camille.pk).exists())

    def test_a_co_tenant_cannot_be_deleted_either(self):
        lease(self.alice, self.camille).colocataires.add(self.dina)
        self.as_user(self.alice).post(reverse("supprimer_locataire", args=[self.dina.pk]), follow=True)
        self.assertTrue(FICHE_LOCATAIRE_locat.objects.filter(pk=self.dina.pk).exists())
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.get().colocataires.count(), 1)

    def test_an_ended_lease_still_protects_its_tenant(self):
        lease(self.alice, self.camille, start=-400, end=-10)
        self.as_user(self.alice).post(reverse("supprimer_locataire", args=[self.camille.pk]))
        self.assertTrue(FICHE_LOCATAIRE_locat.objects.filter(pk=self.camille.pk).exists())

    def test_the_confirmation_page_warns_before_the_user_tries(self):
        lease(self.alice, self.camille, reference="BAIL-A")
        self.assertContains(self.as_user(self.alice).get(reverse("supprimer_locataire", args=[self.camille.pk])), "BAIL-A")

    def test_a_tenant_without_lease_is_still_deletable(self):
        self.as_user(self.alice).post(reverse("supprimer_locataire", args=[self.dina.pk]))
        self.assertFalse(FICHE_LOCATAIRE_locat.objects.filter(pk=self.dina.pk).exists())

    def test_the_tenant_list_shows_how_many_leases_each_has(self):
        lease(self.alice, self.camille, reference="BAIL-A")
        page = self.as_user(self.alice).get(reverse("liste_locataires"))
        self.assertContains(page, "1 bail")
