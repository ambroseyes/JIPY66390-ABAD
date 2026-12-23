"""Parcours de connexion et d'inscription par fournisseur (simulé et signé) : inscription, connexion, doublons, fusion refusée, erreurs, journal."""
import secrets
from contextlib import ExitStack
from urllib.parse import urlsplit

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.models import Membre
from identites.models import EvenementIdentite, FluxAuthentification, IdentiteExterne
from tests.juridique import cgu_publiee, donnees_acceptation
from tests.support_identites import FaussairePrestataire, environnement

CODES = ("google", "microsoft", "apple")


class ParcoursBase(TestCase):
    def setUp(self):
        cache.clear()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(environnement())
        self.stack.enter_context(override_settings(PUBLIC_SIGNUP=True))
        self.cgu = cgu_publiee()
        self.client = Client()

    def prestataire(self, code):
        return FaussairePrestataire(code).installer(self.stack)

    def aller_et_revenir(self, code, faux, client=None, sub=None, etat=None, **claims):
        """Clique « Continuer avec … », l'utilisateur s'authentifie chez le fournisseur, puis le navigateur revient sur /retour."""
        client = client or self.client
        depart = client.get(reverse("identites_connexion", args=[code]))
        self.assertEqual(depart.status_code, 302, depart.content[:200])
        if sub:
            claims["sub"] = sub
        requete = faux.preparer(depart["Location"], **claims)
        parametres = {"code": "code-" + secrets.token_hex(4), "state": etat or requete["state"]}
        url = reverse("identites_retour", args=[code])
        if code == "apple":
            reponse = client.post(url, parametres)
            self.assertEqual(reponse.status_code, 303)
            return client.get(reponse["Location"])
        return client.get(url, parametres)

    def inscrire(self, code, faux, **kw):
        """Retour réussi d'un inconnu : la page de confirmation (CGU) puis la création."""
        retour = self.aller_et_revenir(code, faux, **kw)
        self.assertRedirects(retour, reverse("identites_inscription"), fetch_redirect_response=False)
        return self.client.post(reverse("identites_inscription"), donnees_acceptation(self.cgu))

    def types(self):
        return list(EvenementIdentite.objects.order_by("pk").values_list("type", "resultat"))


class InscriptionEtConnexionTests(ParcoursBase):
    def test_inscription_puis_connexion_pour_chaque_fournisseur(self):
        for code in CODES:
            with self.subTest(code=code):
                faux, client = self.prestataire(code), Client()
                self.client = client
                sub = f"sub-{code}"
                reponse = self.inscrire(code, faux, client=client, sub=sub)
                self.assertEqual(reponse.status_code, 302)
                identite = IdentiteExterne.objects.get(fournisseur=code)
                user = identite.user
                self.assertFalse(user.has_usable_password())
                self.assertEqual(int(client.session["_auth_user_id"]), user.pk)
                self.assertTrue(Membre.objects.filter(user=user).exists(), "l'agence du nouveau compte est provisionnée")
                self.assertEqual(user.first_name, "Camille" if code != "apple" else "")
                client.post(reverse("accounts_logout"))
                self.assertNotIn("_auth_user_id", client.session)
                retour = self.aller_et_revenir(code, faux, client=client, sub=sub)
                self.assertEqual(retour.status_code, 302)
                self.assertEqual(int(client.session["_auth_user_id"]), user.pk)
                self.assertEqual(User.objects.filter(pk=user.pk).count(), 1)
                self.assertIsNotNone(IdentiteExterne.objects.get(pk=identite.pk).derniere_utilisation)

    def test_profil_minimal_ni_telephone_ni_adresse(self):
        faux = self.prestataire("google")
        self.inscrire("google", faux, sub="g1")
        user = IdentiteExterne.objects.get().user
        self.assertEqual(user.email, "g1@exemple.test")
        self.assertTrue(user.username)
        self.assertNotEqual(user.username, user.email)

    def test_microsoft_email_non_certifie_n_est_pas_porte_par_le_compte(self):
        faux = self.prestataire("microsoft")
        self.inscrire("microsoft", faux, sub="m1")
        identite = IdentiteExterne.objects.get()
        self.assertEqual(identite.user.email, "")
        self.assertFalse(identite.email_verifie)

    def test_apple_nom_fourni_une_seule_fois_et_email_relais(self):
        import json
        faux = self.prestataire("apple")
        depart = self.client.get(reverse("identites_connexion", args=["apple"]))
        requete = faux.preparer(depart["Location"], sub="a1", email="abc@privaterelay.appleid.com", is_private_email="true")
        utilisateur = json.dumps({"name": {"firstName": "Zoé", "lastName": "Martin"}, "email": "abc@privaterelay.appleid.com"})
        reponse = self.client.post(reverse("identites_retour", args=["apple"]), {"code": "c", "state": requete["state"], "user": utilisateur})
        self.client.get(reponse["Location"])
        self.client.post(reverse("identites_inscription"), donnees_acceptation(self.cgu))
        user = IdentiteExterne.objects.get().user
        self.assertEqual((user.first_name, user.last_name), ("Zoé", "Martin"))
        self.assertEqual(user.email, "abc@privaterelay.appleid.com")

    def test_inscription_exige_l_acceptation_des_cgu(self):
        faux = self.prestataire("google")
        self.aller_et_revenir("google", faux, sub="g2")
        reponse = self.client.post(reverse("identites_inscription"), {})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(User.objects.filter(identites_externes__isnull=False).exists())
        self.assertContains(reponse, "conditions générales")

    def test_inscription_fermee_refusee(self):
        faux = self.prestataire("google")
        with override_settings(PUBLIC_SIGNUP=False):
            retour = self.aller_et_revenir("google", faux, sub="g3")
            self.assertRedirects(retour, reverse("accounts_login"), fetch_redirect_response=False)
        self.assertFalse(User.objects.exists())

    def test_confirmation_d_inscription_ne_sert_qu_une_fois(self):
        faux = self.prestataire("google")
        self.aller_et_revenir("google", faux, sub="g4")
        self.client.post(reverse("identites_inscription"), donnees_acceptation(self.cgu))
        reponse = self.client.post(reverse("identites_inscription"), donnees_acceptation(self.cgu))
        self.assertEqual(IdentiteExterne.objects.count(), 1)
        self.assertEqual(reponse.status_code, 302)

    def test_inscription_sans_flux_redirige(self):
        reponse = self.client.get(reverse("identites_inscription"))
        self.assertRedirects(reponse, reverse("accounts_login"), fetch_redirect_response=False)


class DoublonsEtFusionTests(ParcoursBase):
    def test_compte_existant_meme_email_jamais_fusionne(self):
        mot_de_passe = secrets.token_urlsafe(16)
        existant = User.objects.create_user("existant", "g5@exemple.test", mot_de_passe)
        faux = self.prestataire("google")
        retour = self.aller_et_revenir("google", faux, sub="g5")
        self.assertRedirects(retour, reverse("accounts_login"), fetch_redirect_response=False)
        page = self.client.get(reverse("accounts_login"))
        self.assertContains(page, "liez")
        self.assertFalse(IdentiteExterne.objects.exists())
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(self.types()[-1], ("fusion_refusee", "refus"))
        self.assertEqual(EvenementIdentite.objects.last().utilisateur_id, existant.pk)

    def test_fusion_refusee_aussi_si_l_email_est_dans_l_identifiant(self):
        User.objects.create_user("g6@exemple.test", "", secrets.token_urlsafe(16))
        retour = self.aller_et_revenir("google", self.prestataire("google"), sub="g6")
        self.assertRedirects(retour, reverse("accounts_login"), fetch_redirect_response=False)
        self.assertFalse(IdentiteExterne.objects.exists())

    def test_fusion_refusee_meme_si_l_email_n_est_pas_certifie(self):
        """Adresse non certifiée : jamais comparée aux comptes (sinon énumération) ; elle ne mène à aucun compte existant."""
        existant = User.objects.create_user("existant", "m7@exemple.test", secrets.token_urlsafe(16))
        retour = self.aller_et_revenir("microsoft", self.prestataire("microsoft"), sub="m7")
        self.assertRedirects(retour, reverse("identites_inscription"), fetch_redirect_response=False)
        self.assertFalse(IdentiteExterne.objects.exists())
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(User.objects.filter(pk=existant.pk).count(), 1)

    def test_connexion_suit_le_sujet_pas_l_email(self):
        faux = self.prestataire("google")
        self.inscrire("google", faux, sub="g8")
        user = IdentiteExterne.objects.get().user
        self.client.post(reverse("accounts_logout"))
        autre = User.objects.create_user("autre", "nouveau@exemple.test", secrets.token_urlsafe(16))
        self.aller_et_revenir("google", faux, sub="g8", email="nouveau@exemple.test")   # l'e-mail a changé chez Google et vaut celui d'un autre compte
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertNotEqual(user.pk, autre.pk)
        identite = IdentiteExterne.objects.get()
        self.assertEqual(identite.email, "nouveau@exemple.test")        # on met à jour l'e-mail connu…
        user.refresh_from_db()
        self.assertEqual(user.email, "g8@exemple.test")                  # …sans effet sur le compte

    def test_compte_desactive_ne_se_connecte_pas(self):
        faux = self.prestataire("google")
        self.inscrire("google", faux, sub="g9")
        identite = IdentiteExterne.objects.get()
        self.client.post(reverse("accounts_logout"))
        User.objects.filter(pk=identite.user_id).update(is_active=False)
        self.aller_et_revenir("google", faux, sub="g9")
        self.assertNotIn("_auth_user_id", self.client.session)


class SecuriteDuRetourTests(ParcoursBase):
    def refuse(self, retour):
        self.assertRedirects(retour, reverse("accounts_login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertFalse(IdentiteExterne.objects.exists())
        self.assertFalse(User.objects.exists())

    def test_state_invalide(self):
        self.refuse(self.aller_et_revenir("google", self.prestataire("google"), etat="state-forge"))

    def test_nonce_invalide(self):
        faux = self.prestataire("google")
        self.refuse(self.aller_et_revenir("google", faux, nonce="nonce-d-un-autre-flux"))
        self.assertEqual(self.types()[-1], ("echec", "echec"))

    def test_audience_invalide(self):
        self.refuse(self.aller_et_revenir("google", self.prestataire("google"), aud="un-autre-client"))

    def test_issuer_invalide(self):
        self.refuse(self.aller_et_revenir("google", self.prestataire("google"), iss="https://evil.example"))

    def test_jeton_expire(self):
        import time
        self.refuse(self.aller_et_revenir("google", self.prestataire("google"), exp=int(time.time()) - 900, iat=int(time.time()) - 1200))

    def test_signature_invalide(self):
        from joserfc.jwk import RSAKey
        faux = self.prestataire("google")
        faux.cle_de_signature = RSAKey.generate_key(2048, parameters={"kid": faux.cle.kid})
        self.refuse(self.aller_et_revenir("google", faux))

    def test_rejeu_du_state_refuse_et_journalise(self):
        faux = self.prestataire("google")
        depart = self.client.get(reverse("identites_connexion", args=["google"]))
        requete = faux.preparer(depart["Location"], sub="g10")
        parametres = {"code": "c1", "state": requete["state"]}
        url = reverse("identites_retour", args=["google"])
        premier = self.client.get(url, parametres)
        self.assertRedirects(premier, reverse("identites_inscription"), fetch_redirect_response=False)
        rejeu = self.client.get(url, parametres)
        self.assertRedirects(rejeu, reverse("accounts_login"), fetch_redirect_response=False)
        self.assertIn(("rejeu_refuse", "refus"), self.types())
        self.assertEqual(len(faux.appels_jeton), 1, "le code n'est jamais échangé deux fois")

    def test_state_d_un_autre_navigateur_refuse(self):
        faux = self.prestataire("google")
        depart = Client().get(reverse("identites_connexion", args=["google"]))
        requete = faux.preparer(depart["Location"], sub="g11")
        retour = self.client.get(reverse("identites_retour", args=["google"]), {"code": "c", "state": requete["state"]})
        self.refuse(retour)
        self.assertEqual(faux.appels_jeton, [])

    def test_acces_refuse_par_l_utilisateur(self):
        self.prestataire("google")
        depart = self.client.get(reverse("identites_connexion", args=["google"]))
        etat = dict(p.split("=") for p in urlsplit(depart["Location"]).query.split("&"))["state"]
        retour = self.client.get(reverse("identites_retour", args=["google"]), {"error": "access_denied", "state": etat})
        self.refuse(retour)
        self.assertContains(self.client.get(reverse("accounts_login")), "annulé")

    def test_fournisseur_indisponible_message_lisible_jamais_500(self):
        faux = self.prestataire("google")
        faux.jeton_indisponible = True
        retour = self.aller_et_revenir("google", faux)
        self.refuse(retour)
        self.assertContains(self.client.get(reverse("accounts_login")), "pas répondu")

    def test_jwks_indisponible(self):
        faux = self.prestataire("google")
        faux.jwks_indisponible = True
        self.refuse(self.aller_et_revenir("google", faux))

    def test_reponse_sans_id_token(self):
        faux = self.prestataire("google")
        depart = self.client.get(reverse("identites_connexion", args=["google"]))
        requete = faux.preparer(depart["Location"])
        faux.id_token_suivant = None
        self.refuse(self.client.get(reverse("identites_retour", args=["google"]), {"code": "c", "state": requete["state"]}))

    def test_aucun_jeton_ni_secret_dans_le_journal_ni_en_base(self):
        faux = self.prestataire("google")
        self.inscrire("google", faux, sub="g12")
        jeton = faux.id_token_suivant
        contenu = " ".join(f"{e.code}{e.fournisseur}{e.empreinte_sujet}" for e in EvenementIdentite.objects.all())
        self.assertNotIn(jeton[:20], contenu)
        for flux in FluxAuthentification.objects.all():
            self.assertEqual((flux.nonce, flux.code_verifier, flux.code_recu), ("", "", ""))
            self.assertNotIn(jeton[:20], str(flux.inscription))

    def test_journal_immuable(self):
        self.aller_et_revenir("google", self.prestataire("google"), nonce="x")
        evenement = EvenementIdentite.objects.first()
        with self.assertRaises(ValueError):
            evenement.save()
        with self.assertRaises(ValueError):
            EvenementIdentite.objects.all().delete()


class DisponibiliteTests(TestCase):
    def test_fournisseur_non_configure_route_404_et_bouton_absent(self):
        with environnement(IDENTITES_MICROSOFT_CLIENT_ID=""):
            self.assertEqual(Client().get(reverse("identites_connexion", args=["microsoft"])).status_code, 404)
            page = Client().get(reverse("accounts_login"))
            self.assertContains(page, "Continuer avec Google")
            self.assertNotContains(page, "Continuer avec Microsoft")

    def test_fournisseur_inconnu_404(self):
        with environnement():
            self.assertEqual(Client().get("/identites/facebook/connexion").status_code, 404)

    def test_aucun_fournisseur_aucun_bouton(self):
        with environnement(IDENTITES_GOOGLE_CLIENT_ID="", IDENTITES_MICROSOFT_CLIENT_ID="", IDENTITES_APPLE_CLIENT_ID=""):
            self.assertNotContains(Client().get(reverse("accounts_login")), "Continuer avec")

    def test_retour_sans_connexion_prealable(self):
        with environnement():
            reponse = Client().get(reverse("identites_retour", args=["google"]), {"code": "c", "state": "s"})
            self.assertRedirects(reponse, reverse("accounts_login"), fetch_redirect_response=False)

    def test_retour_post_refuse_hors_form_post(self):
        with environnement():
            self.assertEqual(Client().post(reverse("identites_retour", args=["google"]), {"code": "c"}).status_code, 405)
