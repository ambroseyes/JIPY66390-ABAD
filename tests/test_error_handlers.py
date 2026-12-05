"""Gestionnaires d'erreur de l'application que la suite ne parcourait jamais (mesure par traceur de lignes, 2026-11-26).

La mesure a listé 28 blocs `except` jamais exécutés ; ce fichier couvre ceux de l'application qui sont atteignables. Chaque test provoque
l'erreur à l'endroit exact où le gestionnaire la rattrape, puis vérifie l'effet : message expliqué, rien de perdu, jamais une erreur 500.
Les classes `*DemandeDevis` de `md_travaux`, qu'aucune route n'atteignait (code mort, non testable), ont été supprimées (voir test_vues_atteignables).
"""
import datetime
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import DataError, IntegrityError
from django.forms.utils import ErrorDict
from django.http import Http404
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils.html import escape

from accounts.utility import login_throttle
from audit.models import AuditEvent
from core import invitations, members
from core.views import MESSAGE_DERNIER_GERANT
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from md_cptable.views import _supprimer_si_libre
from md_locative.loyers import generer_echeances
from md_locative.models import (FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat, FICHE_PROPRIETAIRE_locat, RelanceLoyer)
from tests.factories import make
from tests.test_leases import Base as LeaseBase
from tests.test_legacy_hardening import REGISTRATION_DATA
from tests.test_members import Base as MembersBase
from tests.test_reminders import Base as ReminderBase
from tests.test_siret import entreprise
from tests.juridique import cgu_publiee, donnees_acceptation

DOUBLON = "doublon /var/interne/base"
D = datetime.date


class DefectiveStrTests(TestCase):
    def test_a_defective_str_does_not_prevent_the_deletion_page(self):
        alice = User.objects.create_user("alice", "alice@agence-a.fr")
        locataire = make(FICHE_LOCATAIRE_locat, alice)
        self.client.force_login(alice)
        for erreur in (AttributeError, TypeError, ValueError):
            with self.subTest(erreur=erreur.__name__), mock.patch.object(FICHE_LOCATAIRE_locat, "__str__", side_effect=erreur("boom")):
                reponse = self.client.get(reverse("supprimer_locataire", args=[locataire.pk]))
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, f"n° {locataire.pk}")


class ThrottleExpiryRaceTests(SimpleTestCase):
    def test_a_counter_that_expires_between_creation_and_increment_restarts_at_one(self):
        requete = RequestFactory().post("/connexion/", REMOTE_ADDR="203.0.113.5")
        cache.clear()
        with mock.patch.object(cache, "incr", side_effect=ValueError("clé expirée")):
            login_throttle.record_failure(requete, "alice@agence-a.fr")
        self.assertEqual(cache.get(login_throttle._key(requete, "alice@agence-a.fr")), 1)   # noqa: SLF001 - clé interne, vérifiée ici
        cache.clear()


class TeamHandlersTests(MembersBase):
    def test_deactivating_the_last_manager_is_explained_not_applied(self):
        self.client.force_login(self.chef)
        with mock.patch.object(members, "desactiver", side_effect=members.DernierGerantError()):
            reponse = self.client.post(self.deactivate_url(self.collab))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, escape(MESSAGE_DERNIER_GERANT))

    def test_an_invitation_that_becomes_invalid_while_it_is_accepted_gives_the_invalid_page(self):
        faux_jeton = "jeton-fictif"
        invitation = mock.MagicMock(organisation=self.org)
        donnees = {"prenom": "Nouvelle", "mot_de_passe": "Zx9-un-mot-de-passe-solide", "confirmation": "Zx9-un-mot-de-passe-solide"}
        with mock.patch.object(invitations, "trouver_valide", return_value=invitation), \
                mock.patch.object(invitations, "accepter", side_effect=invitations.InvitationInvalideError()):
            reponse = self.client.post(reverse("equipe_accepter_invitation", args=[faux_jeton]), donnees)
        self.assertEqual(reponse.status_code, 404)
        self.assertTemplateUsed(reponse, "core/invitation_invalide.html")


class AccountingDeletionRaceTests(TestCase):
    def test_a_row_deleted_between_the_check_and_the_locked_deletion_is_a_404(self):
        alice = User.objects.create_user("alice", "alice@agence-a.fr")
        requete = RequestFactory().post("/")
        requete.user = alice
        with self.assertRaises(Http404):
            _supprimer_si_libre(requete, FICHE_CLASSE_COMPTABLE, 987654, lambda: None, "supprimée", "list_classe_comptable")


class UnknownIdTests(TestCase):
    def test_an_unknown_loan_gives_a_404_on_the_installment_creation_page(self):
        alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.client.force_login(alice)
        self.client.raise_request_exception = False
        self.assertEqual(self.client.get(reverse("ajouter_echeance", args=[987654])).status_code, 404)


class RentGenerationLimitTests(TestCase):
    def test_the_generation_stops_at_the_last_valid_date_instead_of_crashing(self):
        alice = User.objects.create_user("alice", "alice@agence-a.fr")
        bail = make(FICHE_CONTRAT_BAIL_locat, alice, date_debut=D(9999, 11, 1), date_fin=D(9999, 12, 31))
        self.assertEqual(generer_echeances(bail, aujourd_hui=D(2026, 1, 1)), 2)       # novembre et décembre 9999, puis plus de date valide


class LeaseRaceTests(LeaseBase):
    def test_a_duplicate_reference_created_at_the_same_moment_is_a_form_error(self):
        with mock.patch.object(FICHE_CONTRAT_BAIL_locat, "save", side_effect=IntegrityError(DOUBLON)):
            reponse = self.as_user(self.bob).post(reverse("add_bail"), self.form_data())
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "a déjà cette référence")
        self.assertNotContains(reponse, "/var/interne")


class ReminderRaceTests(ReminderBase):
    def test_a_reminder_created_twice_at_the_same_moment_is_refused_cleanly(self):
        self.as_user(self.alice)
        avant = AuditEvent.objects.count()
        with mock.patch.object(RelanceLoyer.objects, "create", side_effect=IntegrityError(DOUBLON)):
            reponse = self.client.post(reverse("creer_relance", args=[self.late.pk, 1]), follow=True)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("existe déjà", " ".join(str(m) for m in reponse.context["messages"]))
        self.assertEqual(AuditEvent.objects.count(), avant)


class OwnerRaceTests(TestCase):
    def test_a_duplicate_owner_created_at_the_same_moment_is_a_form_error(self):
        alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.client.force_login(alice)
        with mock.patch.object(FICHE_PROPRIETAIRE_locat, "save", side_effect=IntegrityError(DOUBLON)):
            reponse = self.client.post(reverse("add_proprietaire"), {"name": "SCI Exemple", "email": "sci@exemple.test", "adress": "1 rue"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "avez déjà un propriétaire avec cette adresse")


def valide_quand_meme(self):
    """Formulaire déclaré valide (pour atteindre le gestionnaire sans connaître chaque champ obligatoire de ce formulaire)."""
    self._errors = ErrorDict()    # noqa: SLF001
    self.cleaned_data = {}
    return True


@override_settings(PUBLIC_SIGNUP=True)
class RegistrationHandlersTests(TestCase):
    """Les trois vues d'inscription ont le même gestionnaire ; le test existant n'en couvrait qu'une."""
    MESSAGE = "pas pu être créé"

    def setUp(self):
        self.cgu = cgu_publiee()
        self.acceptation = donnees_acceptation(self.cgu)
        self.client.raise_request_exception = False

    def test_the_individual_registration_shows_the_same_explanation(self):
        for erreur in (IntegrityError, DataError):
            with self.subTest(erreur=erreur.__name__), mock.patch("accounts.views._creer_compte", side_effect=erreur(DOUBLON)):
                reponse = self.client.post(reverse("accounts_register_particulier"), {**REGISTRATION_DATA, **self.acceptation})
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, self.MESSAGE)
            self.assertNotContains(reponse, "/var/interne")

    def test_the_enterprise_registration_refuses_a_database_conflict_and_a_too_long_value(self):
        for erreur in (IntegrityError, DataError):
            with self.subTest(erreur=erreur.__name__), mock.patch("accounts.views._creer_compte", side_effect=erreur(DOUBLON)):
                reponse = self.client.post(reverse("accounts_register_entrep"), {**entreprise(), **self.acceptation})
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, self.MESSAGE)
            self.assertNotContains(reponse, "/var/interne")
        self.assertFalse(User.objects.exists())

    def test_the_establishment_registration_refuses_a_database_conflict_and_a_too_long_value(self):
        for erreur in (IntegrityError, DataError):
            with self.subTest(erreur=erreur.__name__), mock.patch("accounts.views._creer_compte", side_effect=erreur(DOUBLON)), \
                    mock.patch("django.forms.forms.BaseForm.is_valid", valide_quand_meme):
                reponse = self.client.post(reverse("accounts_register_pro"), self.acceptation)
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, self.MESSAGE)
            self.assertNotContains(reponse, "/var/interne")
        self.assertFalse(User.objects.exists())
