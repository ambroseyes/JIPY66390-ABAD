"""P5.3 : l'accueil signale les échéances de conformité en retard ou proches.

Hypothèses de départ, déclarées (aucun entretien) : seules les échéances « à faire » comptent ; « proche » veut dire dans les 30
jours, comme les loyers et les prêts ; une échéance due aujourd'hui n'est pas encore en retard. Fail-closed : l'accueil ne dit
jamais qu'une obligation est remplie ou conforme, seulement ce qui est en retard ou proche parmi les échéances SAISIES.
"""
import datetime
import re

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from annonces.home import ETAT_ATTENTION, ETAT_CALME, ETAT_NEUTRE, ETAT_VIDE, HORIZON_JOURS, construire_accueil
from core.models import Membre
from md_conformite.models import EcheanceConformite

TODAY = datetime.date(2026, 6, 15)
DAY = datetime.timedelta(days=1)
CONFORME = re.compile(r"\bconformes?\b", re.IGNORECASE)


class Base(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")           # même agence qu'Alice
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")     # autre agence
        Membre.objects.filter(user=self.bob).update(organisation=self.alice.membre.organisation)

    def make(self, jours, user=None, fait=False, intitule="Contrôle"):
        extra = {"statut": EcheanceConformite.FAIT, "date_realisation": TODAY} if fait else {}
        return EcheanceConformite.objects.create(user=user or self.alice, intitule=intitule,
                                                 date_echeance=TODAY + jours * DAY, **extra)

    def accueil(self, user=None):
        return construire_accueil(user or self.alice, today=TODAY)

    def lignes_conformite(self, lignes):
        return [ligne for ligne in lignes if "conformité" in ligne.texte]


class AlertTests(Base):
    def test_a_late_deadline_is_urgent_with_its_age_and_a_link_to_the_list(self):
        self.make(-3)
        (ligne,) = self.lignes_conformite(self.accueil().urgentes)
        self.assertEqual(ligne.texte, "1 échéance de conformité en retard")
        self.assertIn("3 jours", ligne.detail)
        self.assertEqual(ligne.url, reverse("liste_echeances_conformite"))

    def test_plural_and_oldest_age(self):
        self.make(-2)
        self.make(-10)
        (ligne,) = self.lignes_conformite(self.accueil().urgentes)
        self.assertEqual(ligne.texte, "2 échéances de conformité en retard")
        self.assertIn("10 jours", ligne.detail)

    def test_one_day_late_is_singular(self):
        self.make(-1)
        (ligne,) = self.lignes_conformite(self.accueil().urgentes)
        self.assertIn("1 jour.", ligne.detail)

    def test_a_deadline_due_today_is_to_prepare_not_late(self):
        self.make(0)
        accueil = self.accueil()
        self.assertEqual(self.lignes_conformite(accueil.urgentes), [])
        (ligne,) = self.lignes_conformite(accueil.a_preparer)
        self.assertEqual(ligne.texte, f"1 échéance de conformité à faire d'ici {HORIZON_JOURS} jours")
        self.assertIn("15/06/2026", ligne.detail)

    def test_the_horizon_is_included_and_the_day_after_is_not(self):
        self.make(HORIZON_JOURS)
        self.assertEqual(len(self.lignes_conformite(self.accueil().a_preparer)), 1)
        EcheanceConformite.objects.all().delete()
        self.make(HORIZON_JOURS + 1)
        self.assertEqual(self.lignes_conformite(self.accueil().a_preparer), [])

    def test_the_next_date_is_the_nearest_one(self):
        self.make(20)
        self.make(5)
        (ligne,) = self.lignes_conformite(self.accueil().a_preparer)
        self.assertIn("20/06/2026", ligne.detail)
        self.assertTrue(ligne.texte.startswith("2 échéances"))

    def test_done_deadlines_raise_no_alert_even_when_their_date_has_passed(self):
        self.make(-30, fait=True)
        self.make(5, fait=True)
        accueil = self.accueil()
        self.assertEqual(self.lignes_conformite(accueil.urgentes) + self.lignes_conformite(accueil.a_preparer), [])

    def test_a_colleague_of_the_same_agency_counts_and_another_agency_does_not(self):
        self.make(-4, user=self.bob)
        self.make(-4, user=self.carol)
        (ligne,) = self.lignes_conformite(self.accueil().urgentes)
        self.assertTrue(ligne.texte.startswith("1 échéance"))
        (ligne_c,) = self.lignes_conformite(self.accueil(self.carol).urgentes)
        self.assertTrue(ligne_c.texte.startswith("1 échéance"))

    def test_nothing_is_said_without_a_deadline(self):
        accueil = self.accueil()
        self.assertEqual(self.lignes_conformite(accueil.urgentes) + self.lignes_conformite(accueil.a_preparer), [])


class StateTests(Base):
    def test_an_agency_with_only_a_late_deadline_needs_attention_and_is_not_empty(self):
        self.make(-1)
        self.assertEqual(self.accueil().etat, ETAT_ATTENTION)

    def test_an_agency_with_only_far_open_deadlines_is_calm(self):
        self.make(HORIZON_JOURS + 60)
        accueil = self.accueil()
        self.assertEqual((accueil.etat, accueil.suivis), (ETAT_CALME, 1))

    def test_an_agency_with_only_done_deadlines_is_no_longer_empty(self):
        self.assertEqual(self.accueil().etat, ETAT_VIDE)
        self.make(-5, fait=True)
        self.assertEqual(self.accueil().etat, ETAT_NEUTRE)

    def test_the_tracked_count_only_counts_open_deadlines(self):
        self.make(100)
        self.make(-3, fait=True)
        self.assertEqual(self.accueil().suivis, 1)


class PageTests(Base):
    def test_the_home_page_shows_the_alert_with_a_link_and_never_claims_compliance(self):
        self.make(-2, intitule="<script>alert(1)</script>")
        self.client.force_login(self.alice)
        page = self.client.get(reverse("index_annones")).content.decode()
        self.assertIn("échéance de conformité en retard", page)
        self.assertIn(reverse("liste_echeances_conformite"), page)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIsNone(CONFORME.search(page), "l'accueil ne doit jamais dire « conforme »")

    def test_every_alert_text_avoids_the_word_compliant(self):
        self.make(-2)
        self.make(7)
        accueil = self.accueil()
        for ligne in (*accueil.urgentes, *accueil.a_preparer):
            self.assertIsNone(CONFORME.search(f"{ligne.texte} {ligne.detail} {ligne.action}"), ligne.texte)
