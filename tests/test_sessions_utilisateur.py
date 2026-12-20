"""IAM-6 : sessions d'un utilisateur — liste, fermeture d'une session ou de toutes les autres, révocation IMMÉDIATE à la désactivation.
La clé d'une session n'est jamais affichée (c'est un secret) : l'interface désigne une session par un identifiant opaque.
"""
from django.contrib.auth.models import User
from django.contrib.sessions.backends.db import SessionStore
from django.test import Client, TestCase
from django.urls import reverse

from core import sessions
from core.models import Membre, Organisation, Role, SessionUtilisateur


def utilisateur(nom, role, agence):
    user = User.objects.create_user(nom, f"{nom}@x.fr", "Mot-de-passe-solide-42")
    Membre.objects.filter(user=user).update(role=role, organisation=agence)
    return user


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.gerant = utilisateur("gerant", Role.GERANT, self.agence)
        self.collab = utilisateur("collab", Role.COLLABORATEUR, self.agence)
        self.autre_agence = Organisation.objects.create(nom="B")
        self.etranger = utilisateur("etranger", Role.GERANT, self.autre_agence)

    def connecter(self, user):
        client = Client()
        self.assertTrue(client.login(username=user.username, password="Mot-de-passe-solide-42"))
        return client


class EnregistrementTests(Base):
    def test_a_login_records_one_session_and_a_logout_forgets_it(self):
        client = self.connecter(self.collab)
        self.assertEqual(SessionUtilisateur.objects.filter(user=self.collab).count(), 1)
        client.logout()
        self.assertEqual(SessionUtilisateur.objects.filter(user=self.collab).count(), 0)

    def test_two_devices_are_two_sessions(self):
        self.connecter(self.collab)
        self.connecter(self.collab)
        self.assertEqual(SessionUtilisateur.objects.filter(user=self.collab).count(), 2)

    def test_the_session_key_is_never_shown_on_the_page(self):
        client = self.connecter(self.collab)
        cle = SessionUtilisateur.objects.get(user=self.collab).session_key
        page = client.get(reverse("sessions_liste"))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, cle)
        self.assertContains(page, "Session actuelle")


class FermetureTests(Base):
    def test_closing_a_session_logs_that_device_out_and_keeps_the_others(self):
        telephone, ordinateur = self.connecter(self.collab), self.connecter(self.collab)
        cible = SessionUtilisateur.objects.get(session_key=telephone.session.session_key)
        reponse = ordinateur.post(reverse("sessions_fermer", args=[cible.pk]))
        self.assertRedirects(reponse, reverse("sessions_liste"), fetch_redirect_response=False)
        self.assertEqual(telephone.get(reverse("accounts_mon_compte")).status_code, 302)  # renvoyé vers la connexion
        self.assertEqual(ordinateur.get(reverse("accounts_mon_compte")).status_code, 200)

    def test_close_all_the_others_keeps_the_current_session(self):
        a, b, courant = self.connecter(self.collab), self.connecter(self.collab), self.connecter(self.collab)
        courant.post(reverse("sessions_fermer_autres"))
        self.assertEqual(a.get(reverse("accounts_mon_compte")).status_code, 302)
        self.assertEqual(b.get(reverse("accounts_mon_compte")).status_code, 302)
        self.assertEqual(courant.get(reverse("accounts_mon_compte")).status_code, 200)

    def test_one_cannot_close_or_see_the_session_of_someone_else(self):
        autre = self.connecter(self.etranger)
        victime = SessionUtilisateur.objects.get(user=self.etranger)
        client = self.connecter(self.collab)
        self.assertEqual(client.post(reverse("sessions_fermer", args=[victime.pk])).status_code, 404)
        self.assertEqual(autre.get(reverse("accounts_mon_compte")).status_code, 200)
        self.assertEqual(len(client.get(reverse("sessions_liste")).context["sessions"]), 1)

    def test_get_is_not_allowed_and_anonymous_is_sent_to_login(self):
        client = self.connecter(self.collab)
        cible = SessionUtilisateur.objects.get(user=self.collab)
        self.assertEqual(client.get(reverse("sessions_fermer", args=[cible.pk])).status_code, 405)
        self.assertEqual(Client().get(reverse("sessions_liste")).status_code, 302)

    def test_a_session_that_expired_in_the_store_is_forgotten_by_the_list(self):
        client = self.connecter(self.collab)
        SessionStore(session_key=client.session.session_key).delete()
        fantome = self.connecter(self.collab)
        SessionStore(session_key=fantome.session.session_key).delete()
        lister = self.connecter(self.collab)
        self.assertEqual(len(lister.get(reverse("sessions_liste")).context["sessions"]), 1)


class RevocationTests(Base):
    def test_deactivating_a_member_closes_every_session_at_once(self):
        a, b = self.connecter(self.collab), self.connecter(self.collab)
        gerant = self.connecter(self.gerant)
        membre = Membre.objects.get(user=self.collab)
        gerant.post(reverse("equipe_desactiver_membre", args=[membre.pk]))
        self.assertEqual(SessionUtilisateur.objects.filter(user=self.collab).count(), 0)
        self.assertFalse(SessionStore(session_key=a.session.session_key).exists(a.session.session_key))
        self.assertFalse(SessionStore(session_key=b.session.session_key).exists(b.session.session_key))

    def test_the_service_only_touches_the_given_user(self):
        self.connecter(self.collab)
        autre = self.connecter(self.etranger)
        self.assertEqual(sessions.fermer_toutes(self.collab), 1)
        self.assertEqual(autre.get(reverse("accounts_mon_compte")).status_code, 200)


class PanneDeBaseTests(Base):
    def test_a_database_outage_gives_a_503_on_every_session_page(self):
        from unittest import mock

        from django.db import DatabaseError

        client = self.connecter(self.collab)
        cible = SessionUtilisateur.objects.get(user=self.collab)
        with mock.patch("core.views_sessions.sessions.lister", side_effect=DatabaseError("hors service")):
            self.assertEqual(client.get(reverse("sessions_liste")).status_code, 503)
        with mock.patch("core.views_sessions.sessions.fermer", side_effect=DatabaseError("hors service")):
            reponse = client.post(reverse("sessions_fermer", args=[cible.pk]))
        self.assertEqual((reponse.status_code, reponse["Retry-After"]), (503, "30"))
        self.assertNotIn("hors service", reponse.content.decode())
        with mock.patch("core.views_sessions.sessions.fermer_toutes", side_effect=DatabaseError("hors service")):
            self.assertEqual(client.post(reverse("sessions_fermer_autres")).status_code, 503)


class PanneDuMagasinDeSessionsTests(Base):
    """Le magasin de sessions peut être Redis : son erreur remonte au gestionnaire 500 du projet, qui répond 503 sans montrer le détail."""

    def test_a_session_store_outage_gives_a_readable_503_and_leaks_nothing(self):
        from unittest import mock

        from redis.exceptions import RedisError

        self.connecter(self.collab)               # une autre session à fermer : sinon « fermer les autres » n'a rien à toucher
        client = self.connecter(self.collab)
        client.raise_request_exception = False
        cible = SessionUtilisateur.objects.exclude(session_key=client.session.session_key).get(user=self.collab)
        for methode, adresse in (("get", reverse("sessions_liste")), ("post", reverse("sessions_fermer", args=[cible.pk])),
                                 ("post", reverse("sessions_fermer_autres"))):
            with self.subTest(adresse=adresse), mock.patch("core.sessions._magasin", side_effect=RedisError("redis://:motdepasse@hote:6379")):
                reponse = getattr(client, methode)(adresse)
                self.assertEqual(reponse.status_code, 503)
                self.assertEqual(reponse["Retry-After"], "30")
                self.assertNotIn("motdepasse", reponse.content.decode())
        self.assertTrue(SessionUtilisateur.objects.filter(pk=cible.pk).exists(), "rien n'a été supprimé")

    def test_deactivation_is_not_silently_half_done_when_the_store_is_down(self):
        from unittest import mock

        from redis.exceptions import RedisError

        gerant = self.connecter(self.gerant)
        gerant.raise_request_exception = False
        membre = Membre.objects.get(user=self.collab)
        self.connecter(self.collab)
        with mock.patch("core.sessions._magasin", side_effect=RedisError("hors service")):
            reponse = gerant.post(reverse("equipe_desactiver_membre", args=[membre.pk]))
        self.assertEqual(reponse.status_code, 503)
        self.collab.refresh_from_db()
        self.assertTrue(self.collab.is_active, "la désactivation est annulée avec la transaction : pas d'état à moitié appliqué")
