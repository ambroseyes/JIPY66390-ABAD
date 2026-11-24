"""Écrans des prêts : liste des prêts de l'agence, puis liste des échéances de chaque prêt.

Avant, la page « Prêts » n'était qu'une calculette : aucune page ne listait les prêts ni leurs échéances, et un prêt
ne s'ouvrait que par son adresse.
"""
import datetime

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from core.models import Membre, Role
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from tests.factories import make

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
MANY_LOANS = 12


def loan(owner, code, *, paid=0, late=0, upcoming=0, designation=None):
    """Un prêt de `owner` avec un échéancier : `paid` réglées, `late` impayées échues, `upcoming` à venir."""
    pret = make(FICHE_PRET_IMMOBILIER, owner)
    FICHE_PRET_IMMOBILIER.objects.filter(pk=pret.pk).update(code=code, designation=designation or f"Prêt {code}")
    number = 0
    for kind, count in (("paid", paid), ("late", late), ("upcoming", upcoming)):
        for index in range(count):
            number += 1
            offset = {"paid": -(100 + index), "late": -(5 + index), "upcoming": 10 + index}[kind]
            echeance = make(FICHE_ECHEANCE, owner)
            FICHE_ECHEANCE.objects.filter(pk=echeance.pk).update(
                pret_immo=pret, numero_echeance=number, date_echeance=TODAY + offset * DAY, is_regle=kind == "paid")
    pret.refresh_from_db()
    return pret


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")      # collègue d'Alice
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")  # autre agence
        Membre.objects.filter(user=self.bob).update(organisation=self.alice.membre.organisation, role=Role.LECTURE_SEULE)

    def get(self, user, name, *args):
        self.client.force_login(user)
        return self.client.get(reverse(name, args=args))


class LoanListTests(Base):
    def test_the_list_shows_the_agencys_loans_with_progress_and_lateness(self):
        loan(self.alice, "PRET-A", paid=5, late=1, upcoming=2)
        page = self.get(self.alice, "list_prets")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "PRET-A")
        self.assertContains(page, "5 / 8")
        self.assertContains(page, "1 en retard")

    def test_a_loan_without_lateness_says_nothing_about_it(self):
        loan(self.alice, "PRET-OK", paid=2, upcoming=3)
        self.assertNotContains(self.get(self.alice, "list_prets"), "en retard")

    def test_the_next_due_date_is_shown(self):
        pret = loan(self.alice, "PRET-B", paid=1, upcoming=2)
        upcoming = FICHE_ECHEANCE.objects.filter(pret_immo=pret, is_regle=False).order_by("date_echeance").first()
        self.assertContains(self.get(self.alice, "list_prets"), upcoming.date_echeance.strftime("%d/%m/%Y"))

    def test_a_colleague_of_any_role_sees_the_agencys_loans(self):
        loan(self.alice, "PRET-A", paid=1)
        self.assertContains(self.get(self.bob, "list_prets"), "PRET-A")

    def test_another_agency_sees_nothing_of_them(self):
        loan(self.alice, "PRET-A", paid=1)
        page = self.get(self.carol, "list_prets")
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "PRET-A")
        self.assertContains(page, "Aucun prêt")

    def test_each_loan_links_to_its_schedule_its_edit_page_and_its_deletion(self):
        pret = loan(self.alice, "PRET-A", paid=1)
        page = self.get(self.alice, "list_prets")
        for name in ("list_echeances", "update_pret_immo", "supprimer_pret_immo"):
            self.assertContains(page, reverse(name, args=[pret.pk]))
        self.assertContains(page, reverse("ajouter_pret_md_finance"))
        self.assertContains(page, reverse("index_md_finance"), msg_prefix="la calculette reste accessible")

    def test_a_signed_out_visitor_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(reverse("list_prets")).status_code, 302)

    def test_the_designation_is_escaped(self):
        loan(self.alice, "PRET-X", paid=1, designation="<script>alert(1)</script>")
        page = self.get(self.alice, "list_prets")
        self.assertNotContains(page, "<script>alert(1)</script>")

    def test_the_number_of_queries_does_not_grow_with_the_number_of_loans(self):
        loan(self.alice, "PRET-0", paid=2, late=1, upcoming=1)
        self.client.force_login(self.alice)
        with CaptureQueriesContext(connection) as few:
            self.client.get(reverse("list_prets"))
        for index in range(MANY_LOANS - 1):
            loan(self.alice, f"PRET-{index + 1}", paid=2, late=1, upcoming=1)
        with CaptureQueriesContext(connection) as many:
            self.client.get(reverse("list_prets"))
        self.assertEqual(len(many), len(few), "une requête par prêt (N+1) est apparue")

    def test_the_navigation_and_the_dashboard_lead_to_the_list(self):
        loan(self.alice, "PRET-A", paid=1, late=1)
        home = self.get(self.alice, "index_annones")
        self.assertContains(home, reverse("list_prets"))


class ScheduleTests(Base):
    def test_all_installments_are_listed_in_order_with_their_status(self):
        pret = loan(self.alice, "PRET-A", paid=2, late=1, upcoming=1)
        page = self.get(self.alice, "list_echeances", pret.pk)
        self.assertEqual(page.status_code, 200)
        # Un segment par échéance : le statut doit être celui de CETTE échéance (un simple décompte serait symétrique,
        # et une règle de retard inversée échangerait « en retard » et « à venir » sans changer les totaux).
        segments = page.content.decode().split("Échéance n°")[1:]
        self.assertEqual([seg[0] for seg in segments], ["1", "2", "3", "4"], "les échéances doivent être dans l'ordre")
        expected = {"1": "Réglée", "2": "Réglée", "3": "En retard", "4": "À venir"}
        for segment in segments:
            number = segment[0]
            with self.subTest(echeance=number):
                for status in ("Réglée", "En retard", "À venir"):
                    self.assertEqual(status in segment.split("</tr>")[0], status == expected[number],
                                     f"statut incorrect pour l'échéance {number}")

    def test_each_installment_links_to_its_edit_and_deletion(self):
        pret = loan(self.alice, "PRET-A", paid=1)
        echeance = FICHE_ECHEANCE.objects.get(pret_immo=pret)
        page = self.get(self.alice, "list_echeances", pret.pk)
        self.assertContains(page, reverse("update_echeance_immo", args=[pret.pk, echeance.pk]))
        self.assertContains(page, reverse("supprimer_echeance_immo", args=[echeance.pk]))
        self.assertContains(page, reverse("ajouter_echeance", args=[pret.pk]))

    def test_a_colleague_sees_the_schedule_and_another_agency_gets_a_404(self):
        pret = loan(self.alice, "PRET-A", paid=1)
        self.assertEqual(self.get(self.bob, "list_echeances", pret.pk).status_code, 200)
        self.assertEqual(self.get(self.carol, "list_echeances", pret.pk).status_code, 404)

    def test_an_unknown_loan_is_a_404(self):
        self.assertEqual(self.get(self.alice, "list_echeances", 10 ** 9).status_code, 404)

    def test_a_loan_without_installments_invites_to_add_the_first_one(self):
        pret = loan(self.alice, "PRET-VIDE")
        page = self.get(self.alice, "list_echeances", pret.pk)
        self.assertContains(page, "Aucune échéance")
        self.assertContains(page, reverse("ajouter_echeance", args=[pret.pk]))

    def test_the_schedule_does_not_list_another_loans_installments(self):
        first, second = loan(self.alice, "PRET-1", paid=2), loan(self.alice, "PRET-2", paid=1)
        page = self.get(self.alice, "list_echeances", second.pk)
        self.assertContains(page, "Réglée", count=1)
        self.assertNotContains(page, reverse("ajouter_echeance", args=[first.pk]))


class FlowTests(Base):
    def setUp(self):
        super().setUp()
        Membre.objects.filter(user=self.bob).update(role=Role.GERANT)  # ici, le collègue peut supprimer

    def test_after_deleting_a_loan_the_user_lands_on_the_list(self):
        pret = loan(self.alice, "PRET-A", paid=1)
        self.client.force_login(self.alice)
        response = self.client.post(reverse("supprimer_pret_immo", args=[pret.pk]))
        self.assertRedirects(response, reverse("list_prets"), fetch_redirect_response=False)

    def test_after_deleting_an_installment_the_user_lands_on_that_loans_schedule(self):
        pret = loan(self.alice, "PRET-A", paid=2)
        echeance = FICHE_ECHEANCE.objects.filter(pret_immo=pret).first()
        self.client.force_login(self.alice)
        response = self.client.post(reverse("supprimer_echeance_immo", args=[echeance.pk]))
        self.assertRedirects(response, reverse("list_echeances", args=[pret.pk]), fetch_redirect_response=False)

    def test_the_cancel_link_of_the_deletion_pages_goes_back_to_the_loan_screens(self):
        pret = loan(self.alice, "PRET-A", paid=1)
        echeance = FICHE_ECHEANCE.objects.get(pret_immo=pret)
        self.assertContains(self.get(self.alice, "supprimer_pret_immo", pret.pk), reverse("list_prets"))
        self.assertContains(self.get(self.alice, "supprimer_echeance_immo", echeance.pk), reverse("list_prets"))

    def test_after_creating_a_loan_the_user_sees_it_in_the_list(self):
        from md_cptable.models import FICHE_COMPTE_COMPTABLE
        from md_locative.models import FICHE_PROPRIETAIRE_locat
        owner = make(FICHE_PROPRIETAIRE_locat, self.alice)
        accounts = [make(FICHE_COMPTE_COMPTABLE, self.alice).pk for _ in range(4)]
        self.client.force_login(self.alice)
        response = self.client.post(reverse("ajouter_pret_md_finance"), {
            "proprio": owner.pk, "code": "PRET-NEW", "designation": "Nouveau prêt", "montant": "1000",
            "date_pret": "2026-01-01", "taux_interet": "2", "duree_pret": "12",
            "cpt_comptable_capital": accounts[0], "cpt_comptable_interet": accounts[1],
            "cpt_comptable_frais": accounts[2], "cpt_comptable_assur_empr": accounts[3]})
        self.assertRedirects(response, reverse("list_prets"), fetch_redirect_response=False)
