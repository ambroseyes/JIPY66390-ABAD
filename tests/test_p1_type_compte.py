"""P1 — le type de compte choisi à l'étape 1 suit tout le parcours, y compris par fournisseur externe (jetons de test signés, aucun vrai fournisseur)."""
import secrets

from django.contrib.auth.models import User
from django.urls import reverse

from core.models import Membre, Role, TypeCompte
from identites.models import IdentiteExterne
from profils.models import ProfilUtilisateur, TypeUtilisateur
from tests.test_identites_parcours import ParcoursBase
from tests.test_inscription_parcours import ENTREPRISE, PARTICULIER, PROFESSIONNEL
from tests.juridique import donnees_acceptation


class TypeParFournisseurTests(ParcoursBase):
    def _inscrire(self, code, type_choisi=None, sub=None):
        faux = self.prestataire(code)
        url = reverse("identites_connexion", args=[code])
        depart = self.client.get(url + (f"?type={type_choisi}" if type_choisi else ""))
        requete = faux.preparer(depart["Location"], sub=sub or "s-" + secrets.token_hex(4))
        retour = self.client.get(reverse("identites_retour", args=[code]), {"code": "c" + secrets.token_hex(3), "state": requete["state"]})
        self.assertRedirects(retour, reverse("identites_inscription"), fetch_redirect_response=False)
        return self.client.post(reverse("identites_inscription"), donnees_acceptation(self.cgu))

    def test_the_chosen_type_is_kept_through_the_provider_round_trip_and_applied_to_the_new_account(self):
        attendu = {"particulier": (TypeCompte.PERSONNEL, TypeUtilisateur.PERSONNEL), "professionnel": (TypeCompte.PROFESSIONNEL, TypeUtilisateur.PROFESSIONNEL),
                   "entreprise": (TypeCompte.ENTREPRISE, TypeUtilisateur.ENTREPRISE)}
        for choix, (type_org, type_profil) in attendu.items():
            for code in ("google", "microsoft", "apple"):
                with self.subTest(choix=choix, fournisseur=code):
                    self.client.logout()
                    self.assertEqual(self._inscrire(code, choix).status_code, 302)
                    user = User.objects.get(identites_externes__fournisseur=code, identites_externes__sujet__isnull=False, pk=User.objects.latest("pk").pk)
                    adhesions = Membre.objects.filter(user=user)
                    self.assertEqual(adhesions.count(), 1)                       # une seule agence, pas de doublon
                    self.assertEqual(adhesions.get().role, Role.GERANT)
                    self.assertEqual(adhesions.get().organisation.type_compte, type_org)
                    self.assertEqual(ProfilUtilisateur.objects.get(user=user).type_utilisateur, type_profil)

    def test_without_a_chosen_type_the_account_keeps_the_personal_default(self):
        self._inscrire("google")
        user = User.objects.latest("pk")
        self.assertEqual(Membre.objects.get(user=user).organisation.type_compte, TypeCompte.PERSONNEL)
        self.assertEqual(ProfilUtilisateur.objects.get(user=user).type_utilisateur, "")

    def test_an_unknown_type_is_ignored_never_trusted(self):
        self._inscrire("google", "administrateur")
        self.assertEqual(Membre.objects.get(user=User.objects.latest("pk")).organisation.type_compte, TypeCompte.PERSONNEL)

    def test_a_type_chosen_for_an_existing_identity_never_changes_that_account(self):
        self._inscrire("google", "entreprise", sub="fixe")
        user = User.objects.latest("pk")
        self.client.logout()
        faux = self.prestataire("google")
        depart = self.client.get(reverse("identites_connexion", args=["google"]) + "?type=professionnel")
        requete = faux.preparer(depart["Location"], sub="fixe")
        self.client.get(reverse("identites_retour", args=["google"]), {"code": "c1", "state": requete["state"]})
        self.assertEqual(Membre.objects.get(user=user).organisation.type_compte, TypeCompte.ENTREPRISE)
        self.assertEqual(IdentiteExterne.objects.filter(user=user).count(), 1)

    def test_a_type_left_in_the_session_by_an_abandoned_attempt_does_not_leak_into_the_next_signup(self):
        self.client.get(reverse("identites_connexion", args=["google"]) + "?type=entreprise")        # abandonné
        self._inscrire("google")                                                                      # nouvel essai sans type
        self.assertEqual(Membre.objects.get(user=User.objects.latest("pk")).organisation.type_compte, TypeCompte.PERSONNEL)

    def test_the_signup_confirmation_page_tells_which_account_type_is_being_created(self):
        faux = self.prestataire("google")
        depart = self.client.get(reverse("identites_connexion", args=["google"]) + "?type=professionnel")
        requete = faux.preparer(depart["Location"])
        self.client.get(reverse("identites_retour", args=["google"]), {"code": "c1", "state": requete["state"]})
        self.assertContains(self.client.get(reverse("identites_inscription")), "Professionnel")


class TypeParEmailTests(ParcoursBase):
    def test_the_email_signup_also_stamps_the_organisation_with_the_chosen_type(self):
        attendu = {"accounts_register_particulier": (PARTICULIER, TypeCompte.PERSONNEL), "accounts_register_pro": (PROFESSIONNEL, TypeCompte.PROFESSIONNEL),
                   "accounts_register_entrep": (ENTREPRISE, TypeCompte.ENTREPRISE)}
        for nom, (donnees, type_org) in attendu.items():
            with self.subTest(nom):
                reponse = self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu)})
                self.assertEqual(reponse.status_code, 302)
                user = User.objects.get(email=donnees["email"])
                self.assertEqual(Membre.objects.get(user=user).organisation.type_compte, type_org)
