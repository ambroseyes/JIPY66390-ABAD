"""L'accueil ne montre que ce que l'application sait réellement, pour le compte connecté."""
import datetime
import re
import shutil
import tempfile

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from md_finance.models import FICHE_ECHEANCE
from md_reg.models import FICHE_PROJET_MANDAT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-tests-media-")
TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)


def _set(obj, **values):
    for key, value in values.items():
        setattr(obj, key, value)
    obj.save()
    return obj


def mandat(owner, ends_in):
    """Mandat du compte `owner` qui se termine dans `ends_in` jours (négatif = déjà expiré)."""
    return _set(make(FICHE_PROJET_MANDAT, owner), date_fin=TODAY + ends_in * DAY, is_mandat=True)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class HomePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.marie = User.objects.create_user("marie@agence.fr", "marie@agence.fr", "Marie-2026-pass!", first_name="Marie")
        cls.paul = User.objects.create_user("paul@autre.fr", "paul@autre.fr", "Paul-2026-pass!", first_name="Paul")

    def open_home(self, user=None):
        self.client.force_login(user or self.marie)
        response = self.client.get(reverse("index_annones"))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    # -- accès et vérité --------------------------------------------------
    def test_home_requires_login(self):
        response = self.client.get(reverse("index_annones"))
        self.assertEqual(response.status_code, 302)

    def test_home_shows_no_invented_content(self):
        html = self.open_home()
        for fake in ("Angela Taylor", "SAMSUNG", "Lorem", "Pellentesque", "sang fond", "Location F2 St François",
                     "Nos partenaires", "Leboncoin", "tous droits réservés - 2022"):
            self.assertNotIn(fake, html, f"contenu fictif affiché : {fake}")

    def test_navigation_has_no_fake_entries(self):
        html = self.open_home()
        for fake in ("Agenda", "Messagerie", "To do list", "Appel de loyer", "Annonces", "Acheter les modules"):
            self.assertNotIn(fake, html)

    def test_every_navigation_link_works(self):
        html = self.open_home()
        nav = re.search(r"<nav[^>]*>(.*?)</nav>", html, flags=re.S)
        self.assertIsNotNone(nav, "la page doit avoir une navigation <nav>")
        links = re.findall(r'href="([^"#][^"]*)"', nav.group(1))
        self.assertGreaterEqual(len(links), 8)
        for link in links:
            with self.subTest(lien=link):
                self.assertEqual(self.client.get(link).status_code, 200)

    # -- état vide -----------------------------------------------------------
    def test_empty_account_gets_a_welcome_with_three_actions_and_no_claims(self):
        html = self.open_home()
        self.assertIn("Commençons simplement", html)
        for name in ("add_mandat_reg", "add_dossier_travaux", "add_docGD"):
            self.assertIn(reverse(name), html)
        self.assertNotIn("Tout est en ordre", html)
        self.assertNotIn("Action requise", html)

    # -- sections -----------------------------------------------------------
    def test_expired_mandate_is_action_required(self):
        mandat(self.marie, ends_in=-5)
        html = self.open_home()
        self.assertIn("Action requise", html)
        self.assertIn("1 mandat expiré", html)
        self.assertIn(reverse("liste_mandat"), html)
        self.assertNotIn("Tout est en ordre", html)

    def test_mandate_ending_within_30_days_is_to_prepare_not_urgent(self):
        mandat(self.marie, ends_in=10)
        html = self.open_home()
        self.assertIn("À préparer", html)
        self.assertNotIn("Action requise", html)
        self.assertIn("1 mandat arrive à échéance", html)

    def test_mandate_ending_in_more_than_30_days_triggers_nothing_but_counts_as_followed(self):
        mandat(self.marie, ends_in=45)
        html = self.open_home()
        self.assertNotIn("Action requise", html)
        self.assertNotIn("À préparer", html)
        self.assertIn("Tout est en ordre", html)

    def test_unpaid_overdue_loan_instalment_is_action_required_but_paid_one_is_not(self):
        late = make(FICHE_ECHEANCE, self.marie)
        _set(late, date_echeance=TODAY - 12 * DAY, is_regle=False)
        paid = make(FICHE_ECHEANCE, self.marie)
        _set(paid, date_echeance=TODAY - 40 * DAY, is_regle=True)
        html = self.open_home()
        self.assertIn("1 échéance de prêt non réglée", html)
        self.assertIn("12 jours", html)

    def test_overdue_unfinished_works_are_action_required(self):
        works = make(FICHE_DOSSIER_TRAVAUX, self.marie)
        _set(works, statut="en_cours", fin_travaux=False, date_fin=TODAY - 3 * DAY)
        finished = make(FICHE_DOSSIER_TRAVAUX, self.marie)
        _set(finished, statut="terminee", fin_travaux=True, date_fin=TODAY - 30 * DAY)
        html = self.open_home()
        self.assertIn("1 dossier de travaux en retard", html)

    def test_calm_sentence_is_never_shown_when_something_is_urgent(self):
        mandat(self.marie, ends_in=-1)
        mandat(self.marie, ends_in=200)
        html = self.open_home()
        self.assertNotIn("Tout est en ordre", html)
        self.assertIn("nécessite votre attention", html)

    def test_other_accounts_data_never_shows_up(self):
        mandat(self.paul, ends_in=-30)
        html = self.open_home(self.marie)
        self.assertNotIn("mandat expiré", html)
        self.assertIn("Commençons simplement", html)

    def test_recent_documents_are_listed_for_the_owner_only(self):
        from md_GED.models import FICHE_DOCUMENT
        mine = make(FICHE_DOCUMENT, self.marie)
        _set(mine, name="Bail Dupont")
        theirs = make(FICHE_DOCUMENT, self.paul)
        _set(theirs, name="Document confidentiel de Paul")
        html = self.open_home(self.marie)
        self.assertIn("Bail Dupont", html)
        self.assertNotIn("Document confidentiel de Paul", html)

    def test_greeting_uses_first_name_when_known(self):
        self.assertIn("Bonjour Marie", self.open_home())


def tearDownModule():
    shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)
