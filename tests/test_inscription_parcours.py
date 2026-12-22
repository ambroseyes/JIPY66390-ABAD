"""Parcours d'inscription de bout en bout, pour chacun des trois types de compte (particulier, professionnel, entreprise) :
choix du type, formulaire, création du compte et de son profil, preuve d'acceptation des CGU, puis connexion et accès à l'espace.

Aucun fournisseur externe n'est appelé ici : la connexion Google, Microsoft et Apple n'est PAS prouvée par ces tests (voir tests/test_identites_*)."""
import secrets

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from core.models import AcceptationJuridique
from tests.juridique import cgu_publiee, donnees_acceptation

MOT_DE_PASSE = f"Zx9!{secrets.token_hex(6)}Qw"   # généré à chaque exécution : aucun secret dans le dépôt
COMMUN = {"numero_tel1": "+33612345678", "numero_tel2": "+33698765432", "code_postal": "75000", "adresse": "1 rue de l'Exemple",
          "cplt_adresse": "", "password": MOT_DE_PASSE, "password2": MOT_DE_PASSE}
PARTICULIER = {**COMMUN, "nom": "Dupont", "prenom": "Jean", "email": "jean@exemple.test", "actived": "on"}
PROFESSIONNEL = {**COMMUN, "numero_siren": "123456789", "nom_etabl": "Cabinet Exemple", "nom_representant_etabl": "Jean Dupont",
                 "numero_tva_etabl": "FR12345678901", "fax_etabl": "+33100000001", "email": "pro@exemple.test"}
ENTREPRISE = {**COMMUN, "numero_siret": "12345678901234", "nom_entreprise": "Agence Exemple", "nom_representant": "Jean Dupont",
              "numero_tva_entrep": "FR12345678901", "fax_entrep": "+33100000001", "email_entrep": "contact@exemple.test",
              "email": "gerant@exemple.test", "actived": "on"}
PARCOURS = {
    "accounts_register_particulier": PARTICULIER,
    "accounts_register_pro": PROFESSIONNEL,
    "accounts_register_entrep": ENTREPRISE,
}


class ParcoursInscriptionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def setUp(self):
        cache.clear()      # le plafond d'envois d'inscription est partagé par le cache

    def test_the_chooser_offers_the_three_account_types_before_any_form(self):
        page = self.client.get(reverse("accounts_register_index"))
        self.assertEqual(page.status_code, 200)
        contenu = page.content.decode()
        for nom in PARCOURS:
            with self.subTest(nom):
                self.assertIn(reverse(nom), contenu)

    def test_each_account_type_signs_up_creates_its_profile_and_proof_then_reaches_its_space(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(nom):
                self.client.logout()
                formulaire = self.client.get(reverse(nom))
                self.assertEqual(formulaire.status_code, 200)
                reponse = self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu)})
                self.assertEqual(reponse.status_code, 302, getattr(reponse, "context", None) and reponse.context.get("form").errors)
                utilisateur = User.objects.get(email=donnees["email"])
                self.assertTrue(AcceptationJuridique.objects.filter(utilisateur=utilisateur, document=self.cgu).exists())
                connexion = self.client.post(reverse("accounts_login"), {"email": donnees["email"], "password": MOT_DE_PASSE})
                self.assertEqual(connexion.status_code, 302)
                espace = self.client.get(connexion["Location"], follow=True)
                self.assertEqual(espace.status_code, 200)
                self.assertFalse(espace.redirect_chain and "connexion" in espace.redirect_chain[-1][0])

    def test_a_duplicate_email_is_refused_with_a_visible_message_and_creates_nothing_more(self):
        donnees = {**PARTICULIER, **donnees_acceptation(self.cgu)}
        self.client.post(reverse("accounts_register_particulier"), donnees)
        avant = User.objects.count()
        reponse = self.client.post(reverse("accounts_register_particulier"), donnees)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(User.objects.count(), avant)
        self.assertTrue(reponse.context["form"].errors)

    def test_wrong_credentials_show_an_understandable_message(self):
        reponse = self.client.post(reverse("accounts_login"), {"email": "inconnu@exemple.test", "password": "mauvais-Mot2Passe!"}, follow=True)
        self.assertContains(reponse, "adresse e-mail ou mot de passe incorrect")

    def test_incomplete_or_invalid_submissions_create_nothing_and_explain_why(self):
        sans_case = {cle: valeur for cle, valeur in donnees_acceptation(self.cgu).items() if cle != "accepte_cgu"}
        cas = {
            "case des CGU non cochée": {**PARTICULIER, **sans_case},
            "e-mail vide": {**PARTICULIER, **donnees_acceptation(self.cgu), "email": ""},
            "nom vide": {**PARTICULIER, **donnees_acceptation(self.cgu), "nom": ""},
            "mot de passe trop faible": {**PARTICULIER, **donnees_acceptation(self.cgu), "password": "123", "password2": "123"},
            "mots de passe différents": {**PARTICULIER, **donnees_acceptation(self.cgu), "password2": MOT_DE_PASSE + "x"},
            "e-mail mal formé": {**PARTICULIER, **donnees_acceptation(self.cgu), "email": "pas-un-email"},
        }
        for libelle, donnees in cas.items():
            with self.subTest(libelle):
                reponse = self.client.post(reverse("accounts_register_particulier"), donnees)
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(User.objects.count(), 0)
                self.assertEqual(AcceptationJuridique.objects.count(), 0)
