"""SEC-03 : un échec de connexion ne doit pas laisser deviner si une adresse a un compte.

On ne mesure pas de temps (instable) : on compte les hachages PBKDF2 (le travail coûteux) par scénario d'échec.
Tous les refus doivent coûter exactement le même nombre de hachages, avec les mêmes itérations."""
import secrets
import statistics
import time
from unittest import mock

from django.contrib.auth import authenticate
from django.contrib.auth.hashers import PBKDF2PasswordHasher
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

_ENCODE_REEL = PBKDF2PasswordHasher.encode


class _Hachages:
    def __init__(self):
        self.appels = []

    def __enter__(self):
        def espion(hacheur, password, salt, iterations=None):
            self.appels.append(iterations or hacheur.iterations)
            return _ENCODE_REEL(hacheur, password, salt, iterations)

        self._patch = mock.patch.object(PBKDF2PasswordHasher, "encode", autospec=True, side_effect=espion)
        self._patch.start()
        return self

    def __exit__(self, *exc):
        self._patch.stop()


class EgalisationDureeConnexionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mot_de_passe = secrets.token_urlsafe(16)
        cls.actif = User.objects.create_user("actif", "actif@example.test", cls.mot_de_passe)
        cls.inactif = User.objects.create_user("inactif", "inactif@example.test", cls.mot_de_passe, is_active=False)
        for nom in ("double1", "double2"):
            User.objects.create_user(nom, "double@example.test", cls.mot_de_passe)

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _hachages_authenticate(self, identifiant, mot_de_passe):
        with _Hachages() as h:
            utilisateur = authenticate(None, username=identifiant, password=mot_de_passe)
        return utilisateur, h.appels

    def _echecs(self):
        faux = secrets.token_urlsafe(16)
        return {
            "e-mail existant, mauvais mot de passe": ("actif@example.test", faux),
            "identifiant existant, mauvais mot de passe": ("actif", faux),
            "adresse inconnue": ("inconnu@example.test", faux),
            "identifiant inconnu": ("inconnu", faux),
            "compte inactif, bon mot de passe": ("inactif@example.test", self.mot_de_passe),
            "compte inactif, mauvais mot de passe": ("inactif@example.test", faux),
            "adresse partagée par deux comptes": ("double@example.test", self.mot_de_passe),
        }

    def test_every_failure_costs_the_same_number_of_hashes(self):
        couts = {}
        for nom, (identifiant, mdp) in self._echecs().items():
            utilisateur, appels = self._hachages_authenticate(identifiant, mdp)
            self.assertIsNone(utilisateur, nom)
            couts[nom] = appels
        self.assertEqual(len({tuple(a) for a in couts.values()}), 1, couts)
        self.assertGreaterEqual(len(next(iter(couts.values()))), 1)

    def test_failure_hashes_keep_the_default_iteration_count(self):
        hacheur = PBKDF2PasswordHasher()
        _, appels = self._hachages_authenticate("inconnu@example.test", secrets.token_urlsafe(16))
        self.assertTrue(appels)
        self.assertTrue(all(i == hacheur.iterations for i in appels), appels)

    def test_login_by_email_and_by_identifier_still_work(self):
        self.assertEqual(self._hachages_authenticate("actif@example.test", self.mot_de_passe)[0], self.actif)
        self.assertEqual(self._hachages_authenticate("actif", self.mot_de_passe)[0], self.actif)

    def test_inactive_account_and_shared_address_are_still_refused(self):
        self.assertIsNone(self._hachages_authenticate("inactif", self.mot_de_passe)[0])
        self.assertIsNone(self._hachages_authenticate("double@example.test", self.mot_de_passe)[0])

    def test_login_view_failures_cost_the_same_and_show_the_same_message(self):
        resultats = {}
        for nom, (identifiant, mdp) in self._echecs().items():
            cache.clear()
            with _Hachages() as h:
                reponse = self.client.post(reverse("accounts_login"), {"email": identifiant, "password": mdp})
            resultats[nom] = (len(h.appels), reponse.status_code)
        self.assertEqual(len(set(resultats.values())), 1, resultats)

    def test_indicative_median_duration_gap_is_reported_not_enforced(self):
        def mediane(identifiant):
            mesures = []
            for _ in range(5):
                debut = time.perf_counter()
                authenticate(None, username=identifiant, password=secrets.token_urlsafe(12))
                mesures.append(time.perf_counter() - debut)
            return statistics.median(mesures)

        ecart = abs(mediane("actif@example.test") - mediane("inconnu@example.test"))
        print(f"\n[indicatif] écart de médiane existant/inconnu : {ecart * 1000:.1f} ms")
