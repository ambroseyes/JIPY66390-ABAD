"""P6.3 : loyers. Échéancier mensuel d'un bail, règlements (partiels autorisés), annulation par le gérant, audit.

Hypothèses de départ (aucun entretien client n'a eu lieu) : une échéance par mois au jour du début du bail (le dernier
jour du mois si celui-ci n'existe pas), montant = loyer + charges au moment de la génération, durée indéterminée =
12 mois à partir d'aujourd'hui, règlement partiel autorisé, trop-perçu refusé, indexation reportée.
"""
import datetime
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import resolve, reverse

from annonces.home import construire_accueil
from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_locative.forms import ReglementForm
from md_locative.loyers import MAX_ECHEANCES, generer_echeances
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
D = datetime.date
MANY_LEASES = 6
DEFAULT_START, DEFAULT_END = D(2026, 1, 15), D(2026, 6, 30)


def tenant(owner, name):
    return FICHE_LOCATAIRE_locat.objects.create(user=owner, name=name)


def lease(owner, who, reference="BAIL-A", start=DEFAULT_START, end=DEFAULT_END, rent="600.00", charges="50.00"):
    return FICHE_CONTRAT_BAIL_locat.objects.create(
        user=owner, designation=reference, locataire=who, date_debut=start, date_fin=end,
        loyer_mensuel=Decimal(rent), charges_mensuelles=Decimal(charges), adresse_du_bien="12 rue de l'Exemple")


def due_dates(bail):
    return list(bail.echeances_loyer.order_by("numero").values_list("date_echeance", flat=True))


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
        self.camille = tenant(self.alice, "Camille Martin")
        self.stranger = tenant(self.carol, "Étranger")

    def as_user(self, user):
        self.client.force_login(user)
        return self.client

    def rents(self, **kwargs):
        """Un bail de l'agence A avec son échéancier généré (6 mois fixes par défaut)."""
        bail = lease(self.alice, self.camille, **kwargs)
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        return bail


class GenerationTests(Base):
    def test_one_due_date_per_month_on_the_start_day_until_the_end_date(self):
        bail = lease(self.alice, self.camille)
        self.assertEqual(generer_echeances(bail, aujourd_hui=D(2026, 3, 1)), 6)
        self.assertEqual(due_dates(bail), [D(2026, m, 15) for m in range(1, 7)])
        self.assertEqual(list(bail.echeances_loyer.order_by("numero").values_list("numero", flat=True)), [1, 2, 3, 4, 5, 6])

    def test_the_amount_is_rent_plus_charges_and_nothing_is_paid_yet(self):
        bail = lease(self.alice, self.camille)
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        for echeance in bail.echeances_loyer.all():
            self.assertEqual((echeance.montant, echeance.montant_regle, echeance.date_dernier_reglement),
                             (Decimal("650.00"), Decimal("0"), None))
            self.assertEqual(echeance.user, self.alice)

    def test_the_end_day_is_included_and_the_day_before_is_not(self):
        included = lease(self.alice, self.camille, reference="B1", end=D(2026, 3, 15))
        excluded = lease(self.alice, self.camille, reference="B2", end=D(2026, 3, 14))
        generer_echeances(included, aujourd_hui=D(2026, 3, 1))
        generer_echeances(excluded, aujourd_hui=D(2026, 3, 1))
        self.assertEqual(due_dates(included)[-1], D(2026, 3, 15))
        self.assertEqual(due_dates(excluded)[-1], D(2026, 2, 15))

    def test_the_31st_falls_on_the_last_day_of_short_months_without_drifting(self):
        bail = lease(self.alice, self.camille, start=D(2027, 1, 31), end=D(2027, 5, 31))
        generer_echeances(bail, aujourd_hui=D(2027, 1, 1))
        self.assertEqual(due_dates(bail), [D(2027, 1, 31), D(2027, 2, 28), D(2027, 3, 31), D(2027, 4, 30), D(2027, 5, 31)])

    def test_a_leap_february_gets_the_29th(self):
        bail = lease(self.alice, self.camille, start=D(2028, 1, 31), end=D(2028, 3, 31))
        generer_echeances(bail, aujourd_hui=D(2028, 1, 1))
        self.assertEqual(due_dates(bail)[1], D(2028, 2, 29))

    def test_an_open_ended_lease_is_generated_twelve_months_ahead_of_today(self):
        bail = lease(self.alice, self.camille, start=D(2026, 1, 10), end=None)
        generer_echeances(bail, aujourd_hui=D(2026, 3, 20))
        self.assertEqual(due_dates(bail)[0], D(2026, 1, 10))
        self.assertEqual(due_dates(bail)[-1], D(2027, 3, 10))
        self.assertEqual(bail.echeances_loyer.count(), 15)

    def test_running_it_again_creates_nothing_and_changes_nothing(self):
        bail = lease(self.alice, self.camille)
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        EcheanceLoyer.objects.filter(bail=bail, numero=2).update(montant_regle=Decimal("100"))
        self.assertEqual(generer_echeances(bail, aujourd_hui=D(2026, 3, 1)), 0)
        self.assertEqual(EcheanceLoyer.objects.get(bail=bail, numero=2).montant_regle, Decimal("100"))

    def test_extending_the_lease_adds_only_the_missing_months_and_keeps_old_amounts(self):
        bail = lease(self.alice, self.camille)
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail.pk).update(date_fin=D(2026, 8, 31), loyer_mensuel=Decimal("700"))
        bail.refresh_from_db()
        self.assertEqual(generer_echeances(bail, aujourd_hui=D(2026, 3, 1)), 2)
        montants = list(bail.echeances_loyer.order_by("numero").values_list("montant", flat=True))
        self.assertEqual(montants, [Decimal("650.00")] * 6 + [Decimal("750.00")] * 2)

    def test_a_lease_without_a_start_date_has_no_schedule(self):
        bail = FICHE_CONTRAT_BAIL_locat.objects.create(user=self.alice, designation="B-VIDE", locataire=self.camille)
        self.assertEqual(generer_echeances(bail, aujourd_hui=D(2026, 3, 1)), 0)

    def test_the_schedule_is_capped(self):
        bail = lease(self.alice, self.camille, start=D(2000, 1, 1), end=D(2090, 1, 1))
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        self.assertEqual(bail.echeances_loyer.count(), MAX_ECHEANCES)


class ModelTests(Base):
    def setUp(self):
        super().setUp()
        self.bail = lease(self.alice, self.camille)

    def make(self, **override):
        values = {"user": self.alice, "bail": self.bail, "numero": 1, "date_echeance": TODAY, "montant": Decimal("650")}
        values.update(override)
        return EcheanceLoyer.objects.create(**values)

    def test_status_paid_partial_late_and_upcoming(self):
        paid = self.make(numero=1, date_echeance=TODAY - 40 * DAY, montant_regle=Decimal("650"))
        late = self.make(numero=2, date_echeance=TODAY - 5 * DAY)
        late_partial = self.make(numero=3, date_echeance=TODAY - 6 * DAY, montant_regle=Decimal("100"))
        partial_in_time = self.make(numero=4, date_echeance=TODAY + 4 * DAY, montant_regle=Decimal("100"))
        upcoming = self.make(numero=5, date_echeance=TODAY + 5 * DAY)
        due_today = self.make(numero=6, date_echeance=TODAY)
        expected = [(paid, "Réglé"), (late, "En retard"), (late_partial, "En retard"), (partial_in_time, "Partiel"),
                    (upcoming, "À venir"), (due_today, "À venir")]
        for echeance, status in expected:
            with self.subTest(numero=echeance.numero):
                self.assertEqual(echeance.statut(TODAY), status)

    def test_the_remaining_amount(self):
        self.assertEqual(self.make(montant_regle=Decimal("200")).reste_a_payer, Decimal("450"))

    def test_the_database_refuses_an_overpayment_a_negative_amount_and_a_duplicate_month(self):
        for override in ({"montant_regle": Decimal("700")}, {"montant_regle": Decimal("-1")}, {"montant": Decimal("-1")}):
            with self.subTest(override=override), self.assertRaises(IntegrityError), transaction.atomic():
                self.make(**override)
        self.make(numero=1)
        for override in ({"numero": 1, "date_echeance": TODAY + 40 * DAY}, {"numero": 2, "date_echeance": TODAY}):
            with self.subTest(duplicate=override), self.assertRaises(IntegrityError), transaction.atomic():
                self.make(**override)

    def test_a_lease_with_a_schedule_cannot_be_deleted_at_the_database_level(self):
        from django.db.models import ProtectedError
        self.bail.delete()  # sans échéancier : possible
        bail = self.rents(reference="B-AUTRE")
        with self.assertRaises(ProtectedError):
            bail.delete()


class SchedulePageTests(Base):
    def test_the_page_lists_every_due_date_with_status_and_totals(self):
        bail = lease(self.alice, self.camille, start=TODAY - 70 * DAY, end=TODAY + 100 * DAY)
        generer_echeances(bail, aujourd_hui=TODAY)
        first = bail.echeances_loyer.order_by("numero").first()
        EcheanceLoyer.objects.filter(pk=first.pk).update(montant_regle=first.montant, date_dernier_reglement=TODAY - 60 * DAY)
        page = self.as_user(self.alice).get(reverse("liste_loyers", args=[bail.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "BAIL-A")
        for status in ("Réglé", "En retard", "À venir"):
            self.assertContains(page, status)
        self.assertContains(page, "650")

    def test_each_row_shows_its_own_status(self):
        bail = lease(self.alice, self.camille, start=TODAY - 70 * DAY, end=TODAY + 100 * DAY)
        generer_echeances(bail, aujourd_hui=TODAY)
        paid = bail.echeances_loyer.order_by("numero").first()
        EcheanceLoyer.objects.filter(pk=paid.pk).update(montant_regle=paid.montant)
        rows = self.as_user(self.alice).get(reverse("liste_loyers", args=[bail.pk])).content.decode().split("<tr>")[1:]
        by_number = {}
        for row in rows:
            for echeance in bail.echeances_loyer.all():
                if f"Échéance n°{echeance.numero}<" in row:
                    by_number[echeance.numero] = row
        self.assertEqual(len(by_number), bail.echeances_loyer.count())
        for echeance in bail.echeances_loyer.all():
            expected = echeance.statut(TODAY)
            for other in {"Réglé", "En retard", "À venir", "Partiel"} - {expected}:
                self.assertNotIn(f">{other}<", by_number[echeance.numero], f"échéance {echeance.numero}")
            self.assertIn(f">{expected}<", by_number[echeance.numero])

    def test_totals_are_due_paid_and_remaining(self):
        bail = self.rents()
        EcheanceLoyer.objects.filter(bail=bail, numero=1).update(montant_regle=Decimal("650"))
        EcheanceLoyer.objects.filter(bail=bail, numero=2).update(montant_regle=Decimal("100"))
        body = self.as_user(self.alice).get(reverse("liste_loyers", args=[bail.pk])).content.decode()
        for amount in ("3900", "750", "3150"):  # dû 6 x 650, réglé 650 + 100, reste
            self.assertRegex(body, amount[0] + r"[\s  .,]?" + amount[1:], f"total {amount} absent")

    def test_every_role_of_the_agency_can_read_and_another_agency_gets_a_404(self):
        bail = self.rents()
        for user in (self.alice, self.bob, self.lea):
            with self.subTest(user=user.username):
                self.assertEqual(self.as_user(user).get(reverse("liste_loyers", args=[bail.pk])).status_code, 200)
        self.assertEqual(self.as_user(self.carol).get(reverse("liste_loyers", args=[bail.pk])).status_code, 404)
        self.assertEqual(self.as_user(self.alice).get(reverse("liste_loyers", args=[10 ** 9])).status_code, 404)

    def test_a_signed_out_visitor_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(reverse("liste_loyers", args=[1])).status_code, 302)

    def test_the_lease_list_links_to_the_schedule(self):
        bail = self.rents()
        self.assertContains(self.as_user(self.alice).get(reverse("liste_baux")), reverse("liste_loyers", args=[bail.pk]))

    def test_the_number_of_queries_does_not_grow_with_the_number_of_months(self):
        short = lease(self.alice, self.camille, reference="B-COURT", start=D(2026, 1, 1), end=D(2026, 2, 28))
        generer_echeances(short, aujourd_hui=D(2026, 1, 1))
        long_ = lease(self.alice, self.camille, reference="B-LONG", start=D(2026, 1, 1), end=D(2028, 12, 31))
        generer_echeances(long_, aujourd_hui=D(2026, 1, 1))
        self.client.force_login(self.alice)
        with CaptureQueriesContext(connection) as few:
            self.client.get(reverse("liste_loyers", args=[short.pk]))
        with CaptureQueriesContext(connection) as many:
            self.client.get(reverse("liste_loyers", args=[long_.pk]))
        self.assertEqual(len(many), len(few), "une requête par échéance (N+1) est apparue")


class LeaseCreationTests(Base):
    DATA = {"designation": "BAIL-NEW", "nature": "habitation", "adresse_du_bien": "3 avenue du Test",
            "loyer_mensuel": "700.00", "charges_mensuelles": "50.00", "depot_garantie": "700.00"}

    def data(self, **override):
        data = {**self.DATA, "locataire": self.camille.pk, "date_debut": TODAY.isoformat(),
                "date_fin": (TODAY + 150 * DAY).isoformat()}
        data.update(override)
        return data

    def test_creating_a_lease_generates_its_schedule_and_says_so(self):
        response = self.as_user(self.alice).post(reverse("add_bail"), self.data(), follow=True)
        bail = FICHE_CONTRAT_BAIL_locat.objects.get()
        self.assertGreaterEqual(bail.echeances_loyer.count(), 5)
        self.assertEqual(bail.echeances_loyer.first().montant, Decimal("750.00"))
        self.assertContains(response, "échéance")

    def test_editing_a_lease_does_not_regenerate_or_rewrite_the_schedule(self):
        bail = self.rents()
        before = list(bail.echeances_loyer.values_list("pk", "montant"))
        self.as_user(self.alice).post(reverse("modifier_bail", args=[bail.pk]),
                                      self.data(designation="BAIL-A", loyer_mensuel="900.00", date_debut="2026-01-15", date_fin="2026-12-31"))
        self.assertEqual(list(bail.echeances_loyer.values_list("pk", "montant")), before)

    def test_the_complete_action_adds_the_missing_months_after_an_extension(self):
        bail = self.rents()
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail.pk).update(date_fin=D(2026, 8, 31))
        response = self.as_user(self.alice).post(reverse("completer_echeancier", args=[bail.pk]))
        self.assertRedirects(response, reverse("liste_loyers", args=[bail.pk]), fetch_redirect_response=False)
        self.assertEqual(bail.echeances_loyer.count(), 8)

    def test_the_complete_action_is_post_only_scoped_and_writable_roles_only(self):
        bail = self.rents()
        url = reverse("completer_echeancier", args=[bail.pk])
        self.assertEqual(self.as_user(self.alice).get(url).status_code, 405)
        self.assertEqual(self.as_user(self.lea).post(url).status_code, 403)
        self.assertEqual(self.as_user(self.carol).post(url).status_code, 404)

    def test_dates_that_would_create_absurd_schedules_are_refused(self):
        too_old = (TODAY - 40 * 365 * DAY).isoformat()
        too_far = (TODAY + 20 * 365 * DAY).isoformat()
        too_long = (TODAY + 40 * 365 * DAY).isoformat()
        for override in ({"date_debut": too_old, "date_fin": ""}, {"date_debut": too_far, "date_fin": ""},
                         {"date_fin": too_long}):
            with self.subTest(override=override):
                self.assertEqual(self.as_user(self.alice).post(reverse("add_bail"), self.data(**override)).status_code, 200)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())
        self.assertFalse(EcheanceLoyer.objects.exists())


class PaymentTests(Base):
    def setUp(self):
        super().setUp()
        self.bail = self.rents()
        self.due = self.bail.echeances_loyer.order_by("numero").first()      # 650 € au 15 janvier 2026
        self.url = reverse("enregistrer_reglement", args=[self.due.pk])
        self.payment = {"montant": "200.00", "date_reglement": TODAY.isoformat()}

    def test_the_form_proposes_the_remaining_amount(self):
        page = self.as_user(self.bob).get(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "650")

    def test_a_partial_payment_is_recorded_and_the_status_follows(self):
        response = self.as_user(self.bob).post(self.url, self.payment)
        self.assertRedirects(response, reverse("liste_loyers", args=[self.bail.pk]), fetch_redirect_response=False)
        self.due.refresh_from_db()
        self.assertEqual((self.due.montant_regle, self.due.date_dernier_reglement), (Decimal("200.00"), TODAY))
        self.assertEqual(self.due.reste_a_payer, Decimal("450.00"))

    def test_payments_add_up_and_the_last_one_settles_the_month(self):
        self.as_user(self.alice).post(self.url, self.payment)
        self.client.post(self.url, {"montant": "450.00", "date_reglement": TODAY.isoformat()})
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("650.00"))
        self.assertEqual(self.due.statut(TODAY), "Réglé")

    def test_an_overpayment_is_refused_and_nothing_changes(self):
        self.as_user(self.alice).post(self.url, self.payment)
        page = self.client.post(self.url, {"montant": "450.01", "date_reglement": TODAY.isoformat()})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "reste")
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("200.00"))

    def test_a_concurrent_payment_cannot_push_the_total_above_the_amount_due(self):
        """Deux règlements simultanés passent chacun le contrôle du formulaire ; le second est refusé sous verrou."""
        self.as_user(self.alice).post(self.url, {"montant": "600.00"})
        with mock.patch.object(ReglementForm, "clean_montant", lambda form: form.cleaned_data["montant"]):
            page = self.client.post(self.url, {"montant": "600.00", "date_reglement": TODAY.isoformat()})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "reste")
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("600.00"))
        self.assertEqual(AuditEvent.objects.filter(action=Action.REGLEMENT_LOYER).count(), 1)

    def test_zero_negative_and_non_numeric_amounts_are_refused(self):
        for amount in ("0", "-5", "abc", ""):
            with self.subTest(amount=amount):
                self.assertEqual(self.as_user(self.alice).post(self.url, {**self.payment, "montant": amount}).status_code, 200)
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("0"))

    def test_a_payment_dated_in_the_future_is_refused(self):
        page = self.as_user(self.alice).post(self.url, {**self.payment, "date_reglement": (TODAY + DAY).isoformat()})
        self.assertEqual(page.status_code, 200)
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("0"))

    def test_the_payment_date_defaults_to_today_when_left_blank(self):
        self.as_user(self.alice).post(self.url, {"montant": "100"})
        self.due.refresh_from_db()
        self.assertEqual(self.due.date_dernier_reglement, TODAY)

    def test_the_latest_payment_date_is_kept(self):
        self.as_user(self.alice).post(self.url, {"montant": "100", "date_reglement": (TODAY - 3 * DAY).isoformat()})
        self.client.post(self.url, {"montant": "100", "date_reglement": (TODAY - 10 * DAY).isoformat()})
        self.due.refresh_from_db()
        self.assertEqual(self.due.date_dernier_reglement, TODAY - 3 * DAY)

    def test_read_only_users_cannot_pay_and_another_agency_gets_a_404(self):
        self.assertEqual(self.as_user(self.lea).post(self.url, self.payment).status_code, 403)
        self.assertEqual(self.as_user(self.carol).post(self.url, self.payment).status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("0"))

    def test_the_payment_is_audited_with_amount_and_operation_but_no_personal_data(self):
        self.as_user(self.bob).post(self.url, self.payment)
        event = AuditEvent.objects.get(action=Action.REGLEMENT_LOYER)
        self.assertEqual((event.objet_type, event.objet_id), ("md_locative.echeanceloyer", str(self.due.pk)))
        self.assertEqual(event.acteur_id, self.bob.pk)
        self.assertEqual(event.details["operation"], "enregistre")
        self.assertEqual(Decimal(event.details["montant"]), Decimal("200.00"))
        self.assertNotIn("Camille", str(event.details))

    def test_a_refused_payment_leaves_no_audit_event(self):
        self.as_user(self.alice).post(self.url, {**self.payment, "montant": "9999"})
        self.assertFalse(AuditEvent.objects.filter(action=Action.REGLEMENT_LOYER).exists())


class CancelPaymentTests(Base):
    def setUp(self):
        super().setUp()
        self.bail = self.rents()
        self.due = self.bail.echeances_loyer.order_by("numero").first()
        EcheanceLoyer.objects.filter(pk=self.due.pk).update(montant_regle=Decimal("300"), date_dernier_reglement=TODAY)
        self.url = reverse("supprimer_reglement", args=[self.due.pk])

    def test_the_manager_confirms_then_cancels_and_a_get_changes_nothing(self):
        self.assertContains(self.as_user(self.alice).get(self.url), "300")
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("300"))
        self.assertRedirects(self.client.post(self.url), reverse("liste_loyers", args=[self.bail.pk]), fetch_redirect_response=False)
        self.due.refresh_from_db()
        self.assertEqual((self.due.montant_regle, self.due.date_dernier_reglement), (Decimal("0"), None))

    def test_the_cancellation_is_audited_with_the_cancelled_amount(self):
        self.as_user(self.alice).post(self.url)
        event = AuditEvent.objects.get(action=Action.REGLEMENT_LOYER)
        self.assertEqual(event.details["operation"], "annule")
        self.assertEqual(Decimal(event.details["montant"]), Decimal("300"))

    def test_a_collaborator_a_reader_and_another_agency_cannot_cancel(self):
        for user, status in ((self.bob, 403), (self.lea, 403), (self.carol, 404)):
            with self.subTest(user=user.username):
                self.assertEqual(self.as_user(user).post(self.url).status_code, status)
        self.due.refresh_from_db()
        self.assertEqual(self.due.montant_regle, Decimal("300"))

    def test_nothing_to_cancel_on_an_unpaid_month(self):
        other = self.bail.echeances_loyer.order_by("numero")[1]
        response = self.as_user(self.alice).post(reverse("supprimer_reglement", args=[other.pk]), follow=True)
        self.assertContains(response, "Aucun règlement")
        self.assertFalse(AuditEvent.objects.filter(action=Action.REGLEMENT_LOYER).exists())

    def test_the_route_name_carries_the_deletion_marker(self):
        self.assertIn("supprim", resolve(self.url).url_name)


class LeaseDeletionTests(Base):
    def test_a_lease_whose_rents_were_never_paid_is_deleted_with_its_schedule(self):
        bail = self.rents()
        self.assertRedirects(self.as_user(self.alice).post(reverse("supprimer_bail", args=[bail.pk])),
                             reverse("liste_baux"), fetch_redirect_response=False)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())
        self.assertFalse(EcheanceLoyer.objects.exists())

    def test_a_lease_with_a_recorded_payment_cannot_be_deleted(self):
        bail = self.rents()
        EcheanceLoyer.objects.filter(bail=bail, numero=1).update(montant_regle=Decimal("100"))
        response = self.as_user(self.alice).post(reverse("supprimer_bail", args=[bail.pk]), follow=True)
        self.assertContains(response, "règlement")
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail.pk).exists())
        self.assertEqual(bail.echeances_loyer.count(), 6)

    def test_the_confirmation_page_warns_when_payments_exist(self):
        bail = self.rents()
        EcheanceLoyer.objects.filter(bail=bail, numero=1).update(montant_regle=Decimal("100"))
        self.assertContains(self.as_user(self.alice).get(reverse("supprimer_bail", args=[bail.pk])), "Règlements enregistrés")


class AuditActionTests(TestCase):
    def test_the_action_exists_and_has_a_readable_label(self):
        self.assertEqual(Action.REGLEMENT_LOYER.label, "Règlement de loyer")


class HomeAlertTests(Base):
    """L'accueil signale les loyers impayés (urgent) et ceux à encaisser sous 30 jours (à préparer)."""

    def schedule(self, owner, who, reference, due_offsets, **paid):
        bail = lease(owner, who, reference=reference, start=TODAY - 400 * DAY, end=TODAY + 400 * DAY)
        for numero, offset in enumerate(due_offsets, start=1):
            EcheanceLoyer.objects.create(user=owner, bail=bail, numero=numero, date_echeance=TODAY + offset * DAY,
                                         montant=Decimal("650"), montant_regle=paid.get(f"n{numero}", Decimal("0")))
        return bail

    def texts(self, user, key):
        return [ligne.texte for ligne in getattr(construire_accueil(user, TODAY), key)]

    def test_an_overdue_unpaid_rent_is_urgent_and_names_the_oldest_age(self):
        self.schedule(self.alice, self.camille, "B1", [-40, -5])
        lines = [ligne for ligne in construire_accueil(self.alice, TODAY).urgentes if "loyer" in ligne.texte]
        self.assertEqual([ligne.texte for ligne in lines], ["2 loyers impayés"])
        self.assertIn("40 jours", lines[0].detail)
        self.assertEqual(lines[0].url, reverse("liste_relances"), "l'alerte des loyers impayés mène aux relances")

    def test_a_partially_paid_overdue_rent_is_still_unpaid_but_a_fully_paid_one_is_not(self):
        self.schedule(self.alice, self.camille, "B1", [-40, -20, -5], n1=Decimal("650"), n2=Decimal("100"))
        self.assertEqual([t for t in self.texts(self.alice, "urgentes") if "loyer" in t], ["2 loyers impayés"])

    def test_a_single_one_uses_the_singular(self):
        self.schedule(self.alice, self.camille, "B1", [-5])
        self.assertIn("1 loyer impayé", self.texts(self.alice, "urgentes"))

    def test_rents_due_within_30_days_are_to_prepare_not_urgent(self):
        self.schedule(self.alice, self.camille, "B1", [3, 29])
        self.assertEqual([t for t in self.texts(self.alice, "a_preparer") if "loyer" in t], ["2 loyers à encaisser d'ici 30 jours"])
        self.assertFalse([t for t in self.texts(self.alice, "urgentes") if "loyer" in t])

    def test_a_rent_due_beyond_30_days_triggers_nothing_but_the_lease_is_followed(self):
        self.schedule(self.alice, self.camille, "B1", [31, 60])
        accueil = construire_accueil(self.alice, TODAY)
        self.assertFalse([t for t in self.texts(self.alice, "urgentes") + self.texts(self.alice, "a_preparer") if "loyer" in t])
        self.assertGreaterEqual(accueil.suivis, 1)

    def test_a_colleague_sees_the_agencys_alerts_and_another_agency_does_not(self):
        self.schedule(self.alice, self.camille, "B1", [-5])
        self.assertIn("1 loyer impayé", self.texts(self.bob, "urgentes"))
        self.assertFalse([t for t in self.texts(self.carol, "urgentes") if "loyer" in t])

    def test_the_home_page_shows_the_alert_with_a_link_to_the_leases(self):
        self.schedule(self.alice, self.camille, "B1", [-5])
        page = self.as_user(self.alice).get(reverse("index_annones"))
        self.assertContains(page, "1 loyer impayé")
        self.assertContains(page, reverse("liste_baux"))
