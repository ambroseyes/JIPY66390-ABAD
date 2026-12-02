"""SAAS-2 : journaux structurés corrélés, contrôle de disponibilité (readiness) et métriques protégées.

Règles testées : chaque ligne JSON porte l'identifiant de requête ; aucun secret ni mot de passe ne sort dans un journal ; l'identifiant reçu est
assaini (jamais d'injection de journal) ; `/readyz/` dit non quand la base ou les migrations manquent, sans détail technique ; `/metrics/` est
fermé par défaut et exige un jeton comparé en temps constant ; les compteurs ne contiennent aucune donnée personnelle.
"""
import json
import logging
import secrets
from unittest import mock

from django.db import OperationalError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from core.journalisation import FormatJson, assainir_identifiant, identifiant_courant
from core.metriques import enregistrer, reinitialiser, rendre_prometheus

JETON = "jeton-de-test-" + "x" * 20


class JournalisationTests(SimpleTestCase):
    def ligne(self, message="bonjour", **extra):
        enregistrement = logging.LogRecord("app.test", logging.WARNING, __file__, 1, message, (), None)
        for cle, valeur in extra.items():
            setattr(enregistrement, cle, valeur)
        return json.loads(FormatJson().format(enregistrement))

    def test_a_line_is_valid_json_with_level_logger_message_and_request_id(self):
        ligne = self.ligne()
        self.assertEqual((ligne["niveau"], ligne["logger"], ligne["message"]), ("WARNING", "app.test", "bonjour"))
        self.assertIn("horodatage", ligne)
        self.assertIn("requete_id", ligne)

    def test_an_exception_is_serialized_without_breaking_the_line(self):
        try:
            raise ValueError("boum")
        except ValueError:
            import sys
            enregistrement = logging.LogRecord("app", logging.ERROR, __file__, 1, "échec", (), sys.exc_info())
        ligne = json.loads(FormatJson().format(enregistrement))
        self.assertIn("ValueError", ligne["exception"])

    def test_a_secret_looking_field_is_masked(self):
        marqueurs = {nom: f"m-{secrets.token_hex(6)}" for nom in ("password", "authorization", "token")}   # marqueurs aléatoires : aucun secret littéral
        ligne = self.ligne(**marqueurs)
        for valeur in marqueurs.values():
            self.assertNotIn(valeur, json.dumps(ligne))

    def test_an_incoming_request_id_is_sanitized_against_log_injection(self):
        self.assertEqual(assainir_identifiant("abc-123_X"), "abc-123_X")
        for hostile in ("a\nb", "a b", "x" * 200, "<script>", "", None):
            resultat = assainir_identifiant(hostile)
            self.assertRegex(resultat, r"^[A-Za-z0-9_-]{8,64}$")
            self.assertNotEqual(resultat, hostile)


class IdentifiantDeRequeteTests(TestCase):
    def test_the_response_carries_a_request_id_and_a_valid_incoming_one_is_kept(self):
        reponse = self.client.get(reverse("healthz"))
        self.assertRegex(reponse["X-Request-ID"], r"^[A-Za-z0-9_-]{8,64}$")
        reponse = self.client.get(reverse("healthz"), headers={"X-Request-ID": "client-req-0001"})
        self.assertEqual(reponse["X-Request-ID"], "client-req-0001")
        reponse = self.client.get(reverse("healthz"), headers={"X-Request-ID": "mauvais id\ninjecté"})
        self.assertNotIn("\n", reponse["X-Request-ID"])

    def test_the_identifier_does_not_leak_from_one_request_to_the_next(self):
        self.client.get(reverse("healthz"), headers={"X-Request-ID": "premiere-requete"})
        self.assertEqual(identifiant_courant(), "-")


class ReadinessTests(TestCase):
    def test_ready_when_the_database_answers_and_migrations_are_applied(self):
        reponse = self.client.get(reverse("readyz"))
        self.assertEqual((reponse.status_code, reponse.json()), (200, {"status": "ok"}))

    def test_not_ready_without_detail_when_the_database_fails(self):
        with mock.patch("core.health.connection.ensure_connection", side_effect=OperationalError("panne-secrete")), \
                self.assertLogs("core.health", level="ERROR"):
            reponse = self.client.get(reverse("readyz"))
        self.assertEqual((reponse.status_code, reponse.json()), (503, {"status": "unavailable"}))
        self.assertNotContains(reponse, "panne-secrete", status_code=503)

    def test_not_ready_when_a_migration_is_pending(self):
        with mock.patch("core.health.migrations_en_attente", return_value=True), self.assertLogs("core.health", level="ERROR"):
            self.assertEqual(self.client.get(reverse("readyz")).status_code, 503)

    def test_only_get_is_accepted(self):
        self.assertEqual(self.client.post(reverse("readyz")).status_code, 405)


class MetriquesTests(TestCase):
    def setUp(self):
        reinitialiser()

    @override_settings(METRICS_TOKEN="")
    def test_metrics_are_closed_when_no_token_is_configured(self):
        self.assertEqual(self.client.get(reverse("metrics")).status_code, 404)

    @override_settings(METRICS_TOKEN=JETON)
    def test_a_missing_or_wrong_token_is_refused_and_the_right_one_is_accepted(self):
        self.assertEqual(self.client.get(reverse("metrics")).status_code, 403)
        self.assertEqual(self.client.get(reverse("metrics"), headers={"Authorization": "Bearer faux"}).status_code, 403)
        reponse = self.client.get(reverse("metrics"), headers={"Authorization": f"Bearer {JETON}"})
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("text/plain", reponse["Content-Type"])

    @override_settings(METRICS_TOKEN=JETON)
    def test_requests_are_counted_by_route_name_and_status_class_without_any_personal_data(self):
        self.client.get(reverse("healthz"))
        self.client.get("/chemin/inexistant/avec/un/email@secret.fr")
        texte = self.client.get(reverse("metrics"), headers={"Authorization": f"Bearer {JETON}"}).content.decode()
        self.assertIn('requetes_http_total{route="healthz",classe="2xx"} 1', texte)
        self.assertIn('classe="4xx"', texte)
        self.assertNotIn("email@secret.fr", texte)
        self.assertIn("duree_http_secondes_somme", texte)

    def test_the_exposition_is_deterministic_and_each_counter_is_exact(self):
        enregistrer("a", 200, 0.5)
        enregistrer("a", 200, 0.25)
        enregistrer("a", 503, 1.0)
        texte = rendre_prometheus()
        self.assertIn('requetes_http_total{route="a",classe="2xx"} 2', texte)
        self.assertIn('requetes_http_total{route="a",classe="5xx"} 1', texte)
        self.assertIn('duree_http_secondes_somme{route="a"} 1.75', texte)
        self.assertEqual(texte, rendre_prometheus())


class MasquageImbriqueTests(SimpleTestCase):
    """D-SAAS-12 : un secret niché dans un dictionnaire ou une liste ajoutés au journal est masqué comme un champ de premier niveau."""

    def test_a_secret_inside_a_nested_structure_is_masked_but_other_values_remain(self):
        marqueur = f"m-{secrets.token_hex(6)}"
        enregistrement = logging.LogRecord("app", logging.WARNING, __file__, 1, "x", (), None)
        enregistrement.contexte = {"agence": "A", "acces": {"password": marqueur, "liste": [{"token": marqueur}, "ok"]}}
        ligne = json.dumps(json.loads(FormatJson().format(enregistrement)))
        self.assertNotIn(marqueur, ligne)
        self.assertIn('"agence": "A"', ligne)
        self.assertIn("ok", ligne)


class CacheDeDisponibiliteTests(TestCase):
    """D-SAAS-11 : le plan de migrations n'est pas recalculé à chaque appel de /readyz/ (sondes fréquentes)."""

    def test_two_probes_close_together_compute_the_migration_plan_once_and_a_failure_is_not_cached(self):
        from core import health
        health.oublier_cache_migrations()
        with mock.patch("core.health.migrations_en_attente", return_value=False) as calcul:
            self.client.get(reverse("readyz"))
            self.client.get(reverse("readyz"))
        self.assertEqual(calcul.call_count, 1)
        health.oublier_cache_migrations()
        with mock.patch("core.health.migrations_en_attente", return_value=True) as calcul, self.assertLogs("core.health", level="ERROR"):
            self.client.get(reverse("readyz"))
            self.client.get(reverse("readyz"))
        self.assertEqual(calcul.call_count, 2)     # « pas prêt » n'est jamais mis en cache : la reprise est vue tout de suite
        health.oublier_cache_migrations()


class SondesIndependantesDeLaSessionTests(TestCase):
    """Les sondes répondent AVANT la couche de session : une base en panne donne 503 (pas 500), même avec un cookie de session."""

    def test_probes_answer_503_when_the_session_store_itself_is_down(self):
        from django.conf import settings
        self.client.cookies[settings.SESSION_COOKIE_NAME] = "x" * 32      # une session est présentée : le magasin de sessions sera interrogé
        with mock.patch("django.contrib.sessions.backends.db.SessionStore.load", side_effect=OperationalError("detail-secret-de-base")), \
                mock.patch("core.health.connection.ensure_connection", side_effect=OperationalError("detail-secret-de-base")), \
                self.assertLogs("core.health", level="ERROR"):
            for nom in ("healthz", "readyz"):
                reponse = self.client.get(reverse(nom))
                self.assertEqual((reponse.status_code, reponse.json()), (503, {"status": "unavailable"}), nom)
                self.assertNotContains(reponse, "detail-secret-de-base", status_code=503)

    def test_a_probe_is_still_get_only_and_other_routes_still_use_the_session(self):
        self.assertEqual(self.client.post(reverse("healthz")).status_code, 405)
        self.assertEqual(self.client.get(reverse("accounts_login")).status_code, 200)
