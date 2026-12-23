"""Liens envoyés par e-mail : schéma selon l'environnement, domaine de confiance obligatoire en production ; contrat de la dernière activité."""
import os
import secrets
import subprocess
import sys
import unittest
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from src.controle_domaine_public import (
    MESSAGE_DOMAINE_OBLIGATOIRE,
    exiger_domaine_public,
    verifier_domaine_public,
)

ADRESSE = "titulaire@exemple.test"


class SchemaDuLienDeReinitialisationTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user(ADRESSE, ADRESSE, "Zq8!" + secrets.token_urlsafe(14))

    def _lien(self, **extra):
        self.client.post(reverse("password_reset"), {"email": ADRESSE}, **extra)
        return next(l for l in mail.outbox[-1].body.splitlines() if "/reinitialiser-mot-de-passe/" in l).strip()

    @override_settings(DEBUG=True, DOMAINE_PUBLIC="")
    def test_in_development_an_insecure_request_gets_an_http_link(self):
        self.assertTrue(self._lien().startswith("http://testserver/"))

    @override_settings(DEBUG=True, DOMAINE_PUBLIC="")
    def test_in_development_a_secure_request_gets_an_https_link(self):
        self.assertTrue(self._lien(secure=True).startswith("https://testserver/"))

    @override_settings(DEBUG=False, DOMAINE_PUBLIC="app.exemple.test")
    def test_in_production_the_link_is_always_https_even_for_an_insecure_request(self):
        self.assertTrue(self._lien().startswith("https://app.exemple.test/"))

    @override_settings(DEBUG=True, DOMAINE_PUBLIC="app.exemple.test")
    def test_a_configured_domain_wins_in_development_too(self):
        self.assertTrue(self._lien().startswith("http://app.exemple.test/"))


class LienDeConnexionDeLInscriptionTests(TestCase):
    def _envoyer(self, hote="testserver"):
        from accounts.utility.function import send_email_login
        user = User(username=ADRESSE, email=ADRESSE)
        send_email_login(RequestFactory().get("/", HTTP_HOST=hote), user)
        return mail.outbox[-1].body + "".join(a[0] for a in mail.outbox[-1].alternatives)

    @override_settings(DEBUG=False, DOMAINE_PUBLIC="app.exemple.test")
    def test_the_login_link_uses_the_configured_domain_not_the_request_host(self):
        corps = self._envoyer(hote="evil.example")
        self.assertIn("https://app.exemple.test/XXL-IMMO", corps)
        self.assertNotIn("evil.example", corps)

    @override_settings(DEBUG=False, DOMAINE_PUBLIC="")
    def test_without_configuration_the_link_is_https_on_the_validated_host(self):
        self.assertIn("https://testserver/XXL-IMMO", self._envoyer())


class DomainePublicObligatoireEnProductionTests(unittest.TestCase):
    def test_production_without_a_domain_stops_with_a_clear_message(self):
        with self.assertRaises(RuntimeError) as erreur:
            exiger_domaine_public(debug=False, domaine="")
        self.assertIn("DJANGO_DOMAINE_PUBLIC", str(erreur.exception))
        self.assertEqual(str(erreur.exception), MESSAGE_DOMAINE_OBLIGATOIRE)

    def test_development_or_a_configured_domain_is_accepted(self):
        exiger_domaine_public(debug=True, domaine="")
        exiger_domaine_public(debug=False, domaine="app.exemple.test")

    def test_the_deploy_check_is_an_error_without_domain_outside_development(self):
        with override_settings(DEBUG=False, DOMAINE_PUBLIC=""):
            erreurs = verifier_domaine_public(None)
        self.assertEqual([e.id for e in erreurs], ["accounts.E001"])
        self.assertEqual(erreurs[0].level, 40)
        with override_settings(DEBUG=False, DOMAINE_PUBLIC="app.exemple.test"), self.subTest("configuré"):
            self.assertEqual(verifier_domaine_public(None), [])
        with override_settings(DEBUG=True, DOMAINE_PUBLIC=""):
            self.assertEqual(verifier_domaine_public(None), [])

    def _demarrer(self, domaine):
        env = {**os.environ, "DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": secrets.token_urlsafe(40), "DJANGO_ALLOWED_HOSTS": "app.exemple.test",
               "DJANGO_DATABASE_URL": "sqlite:///:memory:", "DJANGO_SETTINGS_MODULE": "src.settings", "DJANGO_DOMAINE_PUBLIC": domaine}
        return subprocess.run([sys.executable, "-c", "import django.conf as c; c.settings.DEBUG"], env=env, capture_output=True, text=True, check=False,
                              cwd=str(settings.BASE_DIR))

    def test_production_settings_refuse_to_load_without_the_domain(self):
        sortie = self._demarrer("")
        self.assertNotEqual(sortie.returncode, 0)
        self.assertIn("DJANGO_DOMAINE_PUBLIC", sortie.stderr)

    def test_production_settings_load_with_the_domain(self):
        self.assertEqual(self._demarrer("app.exemple.test").returncode, 0)


class ContratDeLaDerniereActiviteTests(TestCase):
    """Contrat figé pour les autres branches : clé de session `_derniere_activite` (horodatage `time.time()`), lue par `derniere_activite(session)`.
    Réécrite au plus une fois toutes les 60 s (ou à chaque requête si le délai d'inactivité est plus court)."""

    def setUp(self):
        cache.clear()
        self.mot = "Sx7!" + secrets.token_urlsafe(14)
        User.objects.create_user(ADRESSE, ADRESSE, self.mot)

    def _requete(self, instant):
        with mock.patch("src.middleware_inactivite.time.time", return_value=instant):
            return self.client.get(reverse("accounts_mon_compte"))

    def test_the_key_name_and_accessor_are_stable(self):
        from src import middleware_inactivite as m
        self.assertEqual(m.CLE_ACTIVITE, "_derniere_activite")
        self.assertEqual(m.PAS_ECRITURE_SECONDES, 60)
        self.assertIsNone(m.derniere_activite({}))
        self.assertEqual(m.derniere_activite({"_derniere_activite": 12.5}), 12.5)

    def test_the_key_is_present_after_an_authenticated_request_and_refreshed_by_later_ones(self):
        from src.middleware_inactivite import derniere_activite
        with mock.patch("src.middleware_inactivite.time.time", return_value=4_999_900.0):
            self.assertTrue(self.client.login(username=ADRESSE, password=self.mot))
        self._requete(5_000_000.0)                                      # 100 s après la connexion : réécrite
        self.assertEqual(derniere_activite(self.client.session), 5_000_000.0)
        self._requete(5_000_000.0 + 10)                                 # moins de 60 s : pas de réécriture
        self.assertEqual(derniere_activite(self.client.session), 5_000_000.0)
        self._requete(5_000_000.0 + 120)
        self.assertEqual(derniere_activite(self.client.session), 5_000_120.0)

    def test_an_anonymous_request_leaves_no_activity(self):
        from src.middleware_inactivite import derniere_activite
        self._requete(5_000_000.0)
        self.assertIsNone(derniere_activite(self.client.session))
