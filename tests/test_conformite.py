"""P5.1 (MOD-00 minimal) : échéances de conformité saisies à la main, par agence, avec rôles et audit.

Hypothèses de départ, déclarées : aucun entretien ni validation juridique. Cet incrément ne contient AUCUNE règle légale : la
personne saisit elle-même une échéance (intitulé, date, notes), la marque faite ou la rouvre. L'outil suit, il ne certifie rien :
il n'affirme jamais qu'une obligation est remplie, seulement qu'une échéance saisie est faite ou non (fail-closed).
"""
import datetime

from django.contrib.auth.models import User
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, skipUnlessDBFeature
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_conformite.models import EcheanceConformite

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
INTITULE = "Contrôle annuel de la chaudière"


def valid(**overrides):
    return {"intitule": INTITULE, "date_echeance": (TODAY + 30 * DAY).isoformat(), "notes": "", **overrides}


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")     # gérante, agence A
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")           # collaborateur, agence A
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")           # lecture seule, agence A
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")     # gérante, agence C
        agence = self.alice.membre.organisation
        Membre.objects.filter(user=self.bob).update(organisation=agence, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agence, role=Role.LECTURE_SEULE)

    def make(self, user=None, **overrides):
        values = {"user": user or self.alice, "intitule": INTITULE, "date_echeance": TODAY + 30 * DAY}
        return EcheanceConformite.objects.create(**{**values, **overrides})


class ModelTests(Base):
    def test_a_new_deadline_is_to_do_and_has_no_completion_date(self):
        echeance = self.make()
        self.assertEqual((echeance.statut, echeance.date_realisation), (EcheanceConformite.A_FAIRE, None))

    def test_the_displayed_status_never_says_compliant(self):
        passee, future = self.make(date_echeance=TODAY - DAY), self.make(date_echeance=TODAY + DAY)
        faite = self.make(statut=EcheanceConformite.FAIT, date_realisation=TODAY)
        self.assertEqual(passee.statut_affiche(TODAY), EcheanceConformite.EN_RETARD)
        self.assertEqual(future.statut_affiche(TODAY), EcheanceConformite.A_VENIR)
        self.assertEqual(faite.statut_affiche(TODAY), EcheanceConformite.FAITE)
        for echeance in (passee, future, faite):
            self.assertNotIn("conforme", echeance.statut_affiche(TODAY).lower())

    def test_a_deadline_due_today_is_not_late_yet(self):
        self.assertEqual(self.make(date_echeance=TODAY).statut_affiche(TODAY), EcheanceConformite.A_VENIR)

    def test_the_database_refuses_a_done_deadline_without_completion_date(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(statut=EcheanceConformite.FAIT, date_realisation=None)

    def test_the_database_refuses_a_deadline_to_do_that_has_a_completion_date(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(statut=EcheanceConformite.A_FAIRE, date_realisation=TODAY)

    def test_text_is_the_title(self):
        self.assertIn(INTITULE, str(self.make()))


class ListTests(Base):
    def test_the_list_shows_the_agency_deadlines_only(self):
        self.make(intitule="Échéance de l'agence A")
        self.make(user=self.carol, intitule="Échéance de l'agence C")
        self.client.force_login(self.bob)                                     # collègue de la même agence : voit l'échéance d'Alice
        page = self.client.get(reverse("liste_echeances_conformite")).content.decode()
        self.assertIn("Échéance de l&#x27;agence A", page)
        self.assertNotIn("agence C", page)

    def test_late_ones_come_first_then_upcoming_then_done(self):
        self.make(intitule="zz-future", date_echeance=TODAY + 5 * DAY)
        self.make(intitule="zz-faite", statut=EcheanceConformite.FAIT, date_realisation=TODAY, date_echeance=TODAY - 9 * DAY)
        self.make(intitule="zz-retard", date_echeance=TODAY - 3 * DAY)
        self.client.force_login(self.alice)
        page = self.client.get(reverse("liste_echeances_conformite")).content.decode()
        self.assertLess(page.index("zz-retard"), page.index("zz-future"))
        self.assertLess(page.index("zz-future"), page.index("zz-faite"))

    def test_an_empty_list_explains_what_the_tool_does_and_does_not_do(self):
        self.client.force_login(self.alice)
        page = self.client.get(reverse("liste_echeances_conformite")).content.decode()
        self.assertIn("saisies à la main", page)
        self.assertIn("ne vérifie aucune règle", page)

    def test_the_list_requires_login(self):
        response = self.client.get(reverse("liste_echeances_conformite"))
        self.assertEqual(response.status_code, 302)


class CreateAndEditTests(Base):
    def test_a_collaborator_creates_a_deadline_for_the_agency_and_it_is_audited(self):
        self.client.force_login(self.bob)
        response = self.client.post(reverse("add_echeance_conformite"), valid())
        self.assertEqual(response.status_code, 302)
        echeance = EcheanceConformite.objects.get()
        self.assertEqual(echeance.user, self.bob)
        evenement = AuditEvent.objects.get(action=Action.ECHEANCE_CONFORMITE)
        self.assertEqual((evenement.objet_id, evenement.details["operation"]), (str(echeance.pk), "creee"))
        self.assertNotIn(INTITULE, str(evenement.details))

    def test_the_title_is_required_and_bounded(self):
        self.client.force_login(self.alice)
        for intitule in ("", "   ", "x" * 201):
            with self.subTest(longueur=len(intitule)):
                response = self.client.post(reverse("add_echeance_conformite"), valid(intitule=intitule))
                self.assertEqual(response.status_code, 200)
        self.assertEqual(EcheanceConformite.objects.count(), 0)

    def test_the_longest_accepted_title_is_stored(self):
        self.client.force_login(self.alice)
        self.client.post(reverse("add_echeance_conformite"), valid(intitule="y" * 200))
        self.assertEqual(len(EcheanceConformite.objects.get().intitule), 200)

    def test_dates_that_are_absurd_are_refused(self):
        self.client.force_login(self.alice)
        for date in ("", "2026-13-40", "1900-01-01", "2999-01-01", "pas une date"):
            with self.subTest(date=date):
                self.assertEqual(self.client.post(reverse("add_echeance_conformite"), valid(date_echeance=date)).status_code, 200)
        self.assertEqual(EcheanceConformite.objects.count(), 0)

    def test_a_past_deadline_can_be_entered_to_record_what_is_already_late(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("add_echeance_conformite"), valid(date_echeance=(TODAY - 20 * DAY).isoformat()))
        self.assertEqual(response.status_code, 302)

    def test_notes_are_bounded(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.post(reverse("add_echeance_conformite"), valid(notes="n" * 2001)).status_code, 200)
        self.assertEqual(self.client.post(reverse("add_echeance_conformite"), valid(notes="n" * 2000)).status_code, 302)

    def test_a_posted_status_or_owner_is_ignored(self):
        self.client.force_login(self.alice)
        self.client.post(reverse("add_echeance_conformite"),
                         valid(statut="fait", date_realisation=TODAY.isoformat(), user=self.carol.pk))
        echeance = EcheanceConformite.objects.get()
        self.assertEqual((echeance.statut, echeance.date_realisation, echeance.user), ("a_faire", None, self.alice))

    def test_a_colleague_edits_a_deadline_and_the_change_is_audited(self):
        echeance = self.make()
        self.client.force_login(self.bob)
        response = self.client.post(reverse("modifier_echeance_conformite", args=[echeance.pk]),
                                    valid(intitule="Nouvel intitulé"))
        self.assertEqual(response.status_code, 302)
        echeance.refresh_from_db()
        self.assertEqual(echeance.intitule, "Nouvel intitulé")
        self.assertTrue(AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE, details__operation="modifiee").exists())

    def test_the_edit_form_does_not_change_the_status(self):
        echeance = self.make(statut=EcheanceConformite.FAIT, date_realisation=TODAY)
        self.client.force_login(self.alice)
        self.client.post(reverse("modifier_echeance_conformite", args=[echeance.pk]), valid(statut="a_faire"))
        echeance.refresh_from_db()
        self.assertEqual((echeance.statut, echeance.date_realisation), ("fait", TODAY))

    def test_another_agency_cannot_edit_or_see_it(self):
        echeance = self.make()
        self.client.force_login(self.carol)
        for route in ("modifier_echeance_conformite", "marquer_echeance_faite", "rouvrir_echeance_conformite",
                      "supprimer_echeance_conformite"):
            with self.subTest(route=route):
                self.assertEqual(self.client.post(reverse(route, args=[echeance.pk]), valid()).status_code, 404)
        echeance.refresh_from_db()
        self.assertEqual(echeance.intitule, INTITULE)


class DoneAndReopenTests(Base):
    def test_marking_done_records_the_date_and_is_audited(self):
        echeance = self.make()
        self.client.force_login(self.bob)
        response = self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]),
                                    {"date_realisation": (TODAY - DAY).isoformat()})
        self.assertEqual(response.status_code, 302)
        echeance.refresh_from_db()
        self.assertEqual((echeance.statut, echeance.date_realisation), ("fait", TODAY - DAY))
        self.assertTrue(AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE, details__operation="faite").exists())

    def test_the_completion_date_defaults_to_today(self):
        echeance = self.make()
        self.client.force_login(self.alice)
        self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]), {})
        echeance.refresh_from_db()
        self.assertEqual(echeance.date_realisation, TODAY)

    def test_a_completion_date_in_the_future_or_absurd_is_refused(self):
        echeance = self.make()
        self.client.force_login(self.alice)
        for date in ((TODAY + DAY).isoformat(), "1900-01-01", "n'importe quoi"):
            with self.subTest(date=date):
                self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]), {"date_realisation": date})
                echeance.refresh_from_db()
                self.assertEqual((echeance.statut, echeance.date_realisation), ("a_faire", None))

    def test_marking_done_a_done_deadline_changes_nothing_and_is_not_audited_twice(self):
        echeance = self.make(statut=EcheanceConformite.FAIT, date_realisation=TODAY - 3 * DAY)
        self.client.force_login(self.alice)
        self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]), {})
        echeance.refresh_from_db()
        self.assertEqual(echeance.date_realisation, TODAY - 3 * DAY)
        self.assertFalse(AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE).exists())

    def test_reopening_clears_the_completion_date(self):
        echeance = self.make(statut=EcheanceConformite.FAIT, date_realisation=TODAY)
        self.client.force_login(self.alice)
        self.client.post(reverse("rouvrir_echeance_conformite", args=[echeance.pk]))
        echeance.refresh_from_db()
        self.assertEqual((echeance.statut, echeance.date_realisation), ("a_faire", None))
        self.assertTrue(AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE, details__operation="rouverte").exists())

    def test_these_actions_never_work_with_a_get(self):
        echeance = self.make()
        self.client.force_login(self.alice)
        for route in ("marquer_echeance_faite", "rouvrir_echeance_conformite"):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(reverse(route, args=[echeance.pk])).status_code, 405)
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, "a_faire")


class MissingAndConcurrentTests(Base):
    def test_an_unknown_deadline_is_a_404_not_a_500_for_every_action(self):
        self.client.force_login(self.alice)
        for route in ("modifier_echeance_conformite", "marquer_echeance_faite", "rouvrir_echeance_conformite",
                      "supprimer_echeance_conformite"):
            with self.subTest(route=route):
                self.assertEqual(self.client.post(reverse(route, args=[987654]), valid()).status_code, 404)

    def test_an_invalid_completion_date_on_an_unknown_deadline_is_also_a_404(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("marquer_echeance_faite", args=[987654]), {"date_realisation": "pas une date"})
        self.assertEqual(response.status_code, 404)

    @skipUnlessDBFeature("has_select_for_update")
    def test_status_changes_lock_the_row_they_change(self):
        # SQLite ignore le verrou : ce test ne s'exécute que sur PostgreSQL, où il prouve que « FOR UPDATE » part vraiment.
        echeance = self.make()
        self.client.force_login(self.alice)
        with CaptureQueriesContext(connection) as requetes:
            self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]))
        self.assertTrue(any("FOR UPDATE" in q["sql"] for q in requetes.captured_queries))
        with CaptureQueriesContext(connection) as requetes:
            self.client.post(reverse("rouvrir_echeance_conformite", args=[echeance.pk]))
        self.assertTrue(any("FOR UPDATE" in q["sql"] for q in requetes.captured_queries))


class RolesTests(Base):
    def test_read_only_user_can_read_but_never_write(self):
        echeance = self.make()
        self.client.force_login(self.lea)
        self.assertEqual(self.client.get(reverse("liste_echeances_conformite")).status_code, 200)
        self.assertEqual(self.client.post(reverse("add_echeance_conformite"), valid()).status_code, 403)
        self.assertEqual(self.client.post(reverse("modifier_echeance_conformite", args=[echeance.pk]), valid()).status_code, 403)
        self.assertEqual(self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]), {}).status_code, 403)
        self.assertEqual(EcheanceConformite.objects.count(), 1)

    def test_only_the_manager_deletes_and_the_confirmation_writes_nothing(self):
        echeance = self.make()
        url = reverse("supprimer_echeance_conformite", args=[echeance.pk])
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(EcheanceConformite.objects.filter(pk=echeance.pk).exists())
        self.client.post(url)
        self.assertFalse(EcheanceConformite.objects.filter(pk=echeance.pk).exists())
        self.assertTrue(AuditEvent.objects.filter(action=Action.SUPPRESSION).exists())

    def test_the_main_menu_links_to_the_module(self):
        self.client.force_login(self.alice)
        self.assertContains(self.client.get(reverse("index_annones")), reverse("liste_echeances_conformite"))
