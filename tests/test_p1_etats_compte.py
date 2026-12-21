"""P1 — les états d'un compte sont distincts dans le code et testés ; un profil incomplet accède à ce qui n'exige pas les informations manquantes."""
import secrets

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from profils.etat import EtatProfil, etat_profil
from profils.models import ProfilUtilisateur, StatutProfil
from profils.services import assurer_profil
from tests.test_profils_etat import COMPLET, utilisateur

MOT_DE_PASSE = "Zx9!" + secrets.token_urlsafe(12)


class EtatsDistinctsTests(TestCase):
    def test_every_state_is_reachable_and_distinct(self):
        authentifie = utilisateur("ame")                                         # identité authentifiée, aucun profil
        incomplet = utilisateur("bea"); assurer_profil(incomplet)
        complet = utilisateur("cle", first_name="Cle", last_name="Mba"); ProfilUtilisateur.objects.create(user=complet, **COMPLET)
        verification = utilisateur("dan"); ProfilUtilisateur.objects.create(user=verification, statut=StatutProfil.EN_VERIFICATION, **COMPLET)
        suspendu = utilisateur("eve"); ProfilUtilisateur.objects.create(user=suspendu, statut=StatutProfil.SUSPENDU, **COMPLET)
        etats = {u.username: etat_profil(u) for u in (authentifie, incomplet, complet, verification, suspendu)}
        self.assertEqual(etats, {"ame": EtatProfil.INCOMPLETE, "bea": EtatProfil.INCOMPLETE, "cle": EtatProfil.COMPLETE,
                                 "dan": EtatProfil.PENDING_VERIFICATION, "eve": EtatProfil.SUSPENDED})
        self.assertEqual(len(set(EtatProfil)), 4)
        self.assertFalse(ProfilUtilisateur.objects.filter(user=authentifie).exists(), "lire l'état ne crée pas de profil")

    def test_a_deactivated_account_cannot_open_a_session_by_password(self):
        cache.clear()
        user = User.objects.create_user("zoe@exemple.test", "zoe@exemple.test", MOT_DE_PASSE, is_active=False)
        reponse = self.client.post(reverse("accounts_login"), {"email": user.email, "password": MOT_DE_PASSE}, follow=True)
        self.assertContains(reponse, "Données incorrectes")
        self.assertNotIn("_auth_user_id", self.client.session)


class ProfilIncompletTests(TestCase):
    """Un compte qui vient d'être créé n'a rien rempli : il doit pouvoir travailler et compléter son profil au fil de l'usage."""

    def setUp(self):
        self.user = utilisateur("fay")
        assurer_profil(self.user)
        self.client.force_login(self.user)

    def test_an_incomplete_profile_reaches_the_pages_that_do_not_need_the_missing_information(self):
        self.assertEqual(etat_profil(self.user), EtatProfil.INCOMPLETE)
        for nom in ("accounts_mon_compte", "index_annones", "profils_informations", "comptes_organisation", "identites_methodes"):
            with self.subTest(nom):
                reponse = self.client.get(reverse(nom))
                self.assertEqual(reponse.status_code, 200, nom)

    def test_a_suspended_profile_can_still_read_its_own_data_but_cannot_lift_the_suspension(self):
        profil = ProfilUtilisateur.objects.get(user=self.user)
        profil.statut = StatutProfil.SUSPENDU
        profil.save()
        self.assertEqual(self.client.get(reverse("accounts_mon_compte")).status_code, 200)
        self.assertEqual(etat_profil(self.user), EtatProfil.SUSPENDED)
