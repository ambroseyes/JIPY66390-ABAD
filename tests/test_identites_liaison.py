"""Liaison, déliaison, dernière méthode et ré-authentification d'un compte connecté."""
import secrets
import time

from django.contrib.auth.models import User
from django.urls import reverse

from accounts.utility import login_throttle
from identites import reauth
from identites.models import EvenementIdentite, IdentiteExterne
from tests.test_identites_parcours import ParcoursBase


class LiaisonBase(ParcoursBase):
    def setUp(self):
        super().setUp()
        self.mdp = secrets.token_urlsafe(16)
        self.user = User.objects.create_user("lia", "lia@exemple.test", self.mdp)
        self.client.force_login(self.user)

    def perimer_reauth(self):
        session = self.client.session
        session[reauth.CLE_SESSION] = int(time.time()) - reauth.duree() - 5
        session.save()

    def retour(self, code, faux, **claims):
        depart = self.client.post(reverse("identites_lier", args=[code]))
        self.assertEqual(depart.status_code, 302)
        requete = faux.preparer(depart["Location"], **claims)
        return self.client.get(reverse("identites_retour", args=[code]), {"code": "c", "state": requete["state"]})

    def lier(self, code="google", sub="s-lie"):
        faux = self.prestataire(code)
        reponse = self.retour(code, faux, sub=sub)
        self.assertRedirects(reponse, reverse("identites_methodes"), fetch_redirect_response=False)
        return faux


class LiaisonTests(LiaisonBase):
    def test_liaison_reussie_journalisee(self):
        self.lier(sub="s1")
        identite = IdentiteExterne.objects.get()
        self.assertEqual((identite.user_id, identite.sujet), (self.user.pk, "s1"))
        self.assertIn(("liaison", "succes"), self.types())

    def test_liaison_ne_depend_pas_de_l_email(self):
        self.prestataire("google")
        self.lier(sub="s2")
        self.assertNotEqual(IdentiteExterne.objects.get().email, self.user.email)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "lia@exemple.test")

    def test_liaison_exige_une_authentification_recente(self):
        self.prestataire("google")
        self.perimer_reauth()
        reponse = self.client.post(reverse("identites_lier", args=["google"]))
        self.assertRedirects(reponse, reverse("identites_reauth"), fetch_redirect_response=False)
        self.assertEqual(FluxCount.total(), 0)

    def test_reauth_expiree_pendant_l_aller_retour_refuse(self):
        faux = self.prestataire("google")
        depart = self.client.post(reverse("identites_lier", args=["google"]))
        requete = faux.preparer(depart["Location"], sub="s3")
        self.perimer_reauth()
        self.client.get(reverse("identites_retour", args=["google"]), {"code": "c", "state": requete["state"]})
        self.assertFalse(IdentiteExterne.objects.exists())
        self.assertIn(("liaison_refusee", "refus"), self.types())

    def test_identite_deja_liee_a_un_autre_compte_refusee(self):
        autre = User.objects.create_user("autre", "autre@exemple.test", secrets.token_urlsafe(16))
        IdentiteExterne.objects.create(user=autre, fournisseur="google", sujet="s4")
        faux = self.prestataire("google")
        self.retour("google", faux, sub="s4")
        self.assertEqual(IdentiteExterne.objects.get().user_id, autre.pk)
        self.assertIn(("liaison_refusee", "refus"), self.types())

    def test_un_seul_compte_externe_par_fournisseur(self):
        IdentiteExterne.objects.create(user=self.user, fournisseur="google", sujet="s5")
        faux = self.prestataire("google")
        self.retour("google", faux, sub="s5-bis")
        self.assertEqual(IdentiteExterne.objects.filter(user=self.user).count(), 1)

    def test_deja_liee_au_meme_compte_ne_duplique_pas(self):
        IdentiteExterne.objects.create(user=self.user, fournisseur="google", sujet="s6")
        self.retour("google", self.prestataire("google"), sub="s6")
        self.assertEqual(IdentiteExterne.objects.count(), 1)

    def test_retour_dans_un_autre_compte_refuse(self):
        faux = self.prestataire("google")
        depart = self.client.post(reverse("identites_lier", args=["google"]))
        requete = faux.preparer(depart["Location"], sub="s7")
        intrus = User.objects.create_user("intrus", "i@exemple.test", secrets.token_urlsafe(16))
        session = self.client.session
        flux_state = session["identites_state"]
        self.client.force_login(intrus)
        session = self.client.session
        session["identites_state"] = flux_state                 # même navigateur, autre compte connecté entre-temps
        session.save()
        self.client.get(reverse("identites_retour", args=["google"]), {"code": "c", "state": requete["state"]})
        self.assertFalse(IdentiteExterne.objects.exists())

    def test_lier_demande_un_post_et_une_session(self):
        self.prestataire("google")
        self.assertEqual(self.client.get(reverse("identites_lier", args=["google"])).status_code, 405)
        self.client.logout()
        reponse = self.client.post(reverse("identites_lier", args=["google"]))
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith(reverse("accounts_login")))
        self.assertFalse(IdentiteExterne.objects.exists())


class FluxCount:
    @staticmethod
    def total():
        from identites.models import FluxAuthentification
        return FluxAuthentification.objects.count()


class DelierTests(LiaisonBase):
    def test_delier_avec_mot_de_passe(self):
        IdentiteExterne.objects.create(user=self.user, fournisseur="google", sujet="d1")
        reponse = self.client.post(reverse("identites_delier", args=["google"]))
        self.assertRedirects(reponse, reverse("identites_methodes"), fetch_redirect_response=False)
        self.assertFalse(IdentiteExterne.objects.exists())
        self.assertIn(("deliaison", "succes"), self.types())

    def test_derniere_methode_jamais_retiree(self):
        fed = User.objects.create_user("fed", "", None)
        fed.set_unusable_password()
        fed.save()
        IdentiteExterne.objects.create(user=fed, fournisseur="google", sujet="d2")
        self.client.force_login(fed)
        self.client.post(reverse("identites_delier", args=["google"]))
        self.assertEqual(IdentiteExterne.objects.filter(user=fed).count(), 1)
        self.assertIn(("deliaison_refusee", "refus"), self.types())

    def test_avec_deux_identites_on_peut_en_retirer_une_pas_les_deux(self):
        fed = User.objects.create_user("fed2", "", None)
        fed.set_unusable_password()
        fed.save()
        IdentiteExterne.objects.create(user=fed, fournisseur="google", sujet="d3")
        IdentiteExterne.objects.create(user=fed, fournisseur="microsoft", sujet="d4")
        self.client.force_login(fed)
        self.client.post(reverse("identites_delier", args=["google"]))
        self.client.post(reverse("identites_delier", args=["microsoft"]))
        self.assertEqual(list(IdentiteExterne.objects.filter(user=fed).values_list("fournisseur", flat=True)), ["microsoft"])

    def test_delier_exige_une_authentification_recente(self):
        IdentiteExterne.objects.create(user=self.user, fournisseur="google", sujet="d5")
        self.perimer_reauth()
        self.client.post(reverse("identites_delier", args=["google"]))
        self.assertEqual(IdentiteExterne.objects.count(), 1)
        self.assertIn(("deliaison_refusee", "refus"), self.types())

    def test_delier_une_methode_non_liee(self):
        self.client.post(reverse("identites_delier", args=["google"]))
        self.assertIn(("deliaison_refusee", "refus"), self.types())

    def test_delier_n_agit_que_sur_son_propre_compte(self):
        autre = User.objects.create_user("autre", "autre@exemple.test", secrets.token_urlsafe(16))
        IdentiteExterne.objects.create(user=autre, fournisseur="google", sujet="d6")
        self.client.post(reverse("identites_delier", args=["google"]))
        self.assertEqual(IdentiteExterne.objects.filter(user=autre).count(), 1)

    def test_delier_exige_post_et_connexion(self):
        self.assertEqual(self.client.get(reverse("identites_delier", args=["google"])).status_code, 405)
        self.client.logout()
        self.client.post(reverse("identites_delier", args=["google"]))
        self.assertFalse(EvenementIdentite.objects.filter(type="deliaison").exists())


class ReauthTests(LiaisonBase):
    def test_mot_de_passe_correct_renouvelle(self):
        self.perimer_reauth()
        self.assertFalse(reauth.est_recente(self._requete()))
        reponse = self.client.post(reverse("identites_reauth"), {"password": self.mdp})
        self.assertRedirects(reponse, reverse("identites_methodes"), fetch_redirect_response=False)
        self.assertTrue(reauth.est_recente(self._requete()))
        self.assertIn(("reauth", "succes"), self.types())

    def test_mot_de_passe_faux_refuse_et_journalise(self):
        self.perimer_reauth()
        reponse = self.client.post(reverse("identites_reauth"), {"password": "faux-" + secrets.token_hex(3)})
        self.assertContains(reponse, "incorrect")
        self.assertFalse(reauth.est_recente(self._requete()))
        self.assertIn(("reauth", "echec"), self.types())

    def test_trop_d_essais_bloque(self):
        for _ in range(login_throttle.MAX_FAILURES):
            self.client.post(reverse("identites_reauth"), {"password": "x"})
        reponse = self.client.post(reverse("identites_reauth"), {"password": self.mdp})
        self.assertEqual(reponse.status_code, 429)

    def test_reauth_par_fournisseur_lie(self):
        IdentiteExterne.objects.create(user=self.user, fournisseur="google", sujet="r1")
        self.perimer_reauth()
        faux = self.prestataire("google")
        depart = self.client.post(reverse("identites_verifier", args=["google"]))
        requete = faux.preparer(depart["Location"], sub="r1")
        self.client.get(reverse("identites_retour", args=["google"]), {"code": "c", "state": requete["state"]})
        self.assertTrue(reauth.est_recente(self._requete()))

    def test_reauth_par_une_autre_identite_refusee(self):
        IdentiteExterne.objects.create(user=self.user, fournisseur="google", sujet="r2")
        self.perimer_reauth()
        faux = self.prestataire("google")
        depart = self.client.post(reverse("identites_verifier", args=["google"]))
        requete = faux.preparer(depart["Location"], sub="un-autre-sujet")
        self.client.get(reverse("identites_retour", args=["google"]), {"code": "c", "state": requete["state"]})
        self.assertFalse(reauth.est_recente(self._requete()))

    def test_verifier_une_methode_non_liee_refuse(self):
        self.prestataire("google")
        self.client.post(reverse("identites_verifier", args=["google"]))
        self.assertEqual(FluxCount.total(), 0)

    def test_une_connexion_par_mot_de_passe_compte_comme_recente(self):
        self.client.logout()
        self.client.post(reverse("accounts_login"), {"email": "lia@exemple.test", "password": self.mdp})
        self.assertTrue(reauth.est_recente(self._requete()))

    def _requete(self):
        class R:
            session = self.client.session
        return R


class PageMethodesTests(LiaisonBase):
    def test_page_liste_les_fournisseurs(self):
        IdentiteExterne.objects.create(user=self.user, fournisseur="google", sujet="p1")
        page = self.client.get(reverse("identites_methodes"))
        self.assertContains(page, "Google")
        self.assertContains(page, "Délier")
        self.assertContains(page, "Microsoft")

    def test_page_exige_une_connexion(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("identites_methodes")).status_code, 302)
