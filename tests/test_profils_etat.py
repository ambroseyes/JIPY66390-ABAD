"""État du profil : dérivé de la complétude, plus un statut explicite (en vérification / suspendu), défaut sûr, lecture jamais bloquée."""
import secrets

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from profils.completude import progression
from profils.etat import EtatProfil, deriver_etat, etat_profil
from profils.models import ProfilUtilisateur, StatutProfil
from profils.services import assurer_profil
from profils.valeurs import lire_valeurs

User = get_user_model()
COMPLET = {"telephone": "0612345678", "adresse": "1 rue A", "code_postal": "75001", "ville": "Paris", "pays": "FR", "type_utilisateur": "personnel", "type_activite": "proprietaire_bailleur"}


def utilisateur(nom="ines", **extra):
    return User.objects.create_user(nom, f"{nom}@exemple.test", secrets.token_urlsafe(16), **extra)


class DerivationPureTests(SimpleTestCase):
    def test_suspended_wins_over_everything(self):
        self.assertEqual(deriver_etat(StatutProfil.SUSPENDU, True), EtatProfil.SUSPENDED)

    def test_pending_verification_wins_over_completeness(self):
        self.assertEqual(deriver_etat(StatutProfil.EN_VERIFICATION, True), EtatProfil.PENDING_VERIFICATION)

    def test_no_explicit_status_follows_completeness(self):
        self.assertEqual(deriver_etat("", True), EtatProfil.COMPLETE)
        self.assertEqual(deriver_etat("", False), EtatProfil.INCOMPLETE)

    def test_unknown_status_value_is_treated_as_incomplete_never_complete(self):
        self.assertEqual(deriver_etat("valeur-inconnue", True), EtatProfil.INCOMPLETE)


class EtatProfilTests(TestCase):
    def test_account_without_profile_row_is_incomplete_and_nothing_is_created(self):
        user = utilisateur()
        self.assertEqual(etat_profil(user), EtatProfil.INCOMPLETE)
        self.assertFalse(ProfilUtilisateur.objects.filter(user=user).exists())

    def test_anonymous_or_missing_user_is_incomplete(self):
        self.assertEqual(etat_profil(AnonymousUser()), EtatProfil.INCOMPLETE)
        self.assertEqual(etat_profil(None), EtatProfil.INCOMPLETE)

    def test_filled_profile_is_complete(self):
        user = utilisateur(first_name="Ines", last_name="Mba")
        ProfilUtilisateur.objects.create(user=user, **COMPLET)
        self.assertEqual(etat_profil(user), EtatProfil.COMPLETE)

    def test_default_status_of_a_new_profile_is_neutral(self):
        self.assertEqual(assurer_profil(utilisateur()).statut, "")

    def test_suspended_profile_is_exposed_as_suspended(self):
        user = utilisateur(first_name="Ines", last_name="Mba")
        ProfilUtilisateur.objects.create(user=user, statut=StatutProfil.SUSPENDU, **COMPLET)
        self.assertEqual(etat_profil(user), EtatProfil.SUSPENDED)

    def test_pending_verification_is_exposed(self):
        user = utilisateur()
        ProfilUtilisateur.objects.create(user=user, statut=StatutProfil.EN_VERIFICATION)
        self.assertEqual(etat_profil(user), EtatProfil.PENDING_VERIFICATION)

    def test_suspension_does_not_block_reading_the_data(self):
        user = utilisateur(first_name="Ines", last_name="Mba")
        ProfilUtilisateur.objects.create(user=user, statut=StatutProfil.SUSPENDU, **COMPLET)
        self.assertEqual(lire_valeurs(user)["ville"], "Paris")
        self.assertTrue(progression(user).complet)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("profils_informations")).status_code, 200)

    def test_the_user_cannot_lift_a_suspension_through_the_form(self):
        user = utilisateur()
        ProfilUtilisateur.objects.create(user=user, statut=StatutProfil.SUSPENDU)
        self.client.force_login(user)
        self.client.post(reverse("profils_informations"), {"ville": "Lyon", "statut": ""})
        self.assertEqual(ProfilUtilisateur.objects.get(user=user).statut, StatutProfil.SUSPENDU)
        self.assertEqual(etat_profil(user), EtatProfil.SUSPENDED)
