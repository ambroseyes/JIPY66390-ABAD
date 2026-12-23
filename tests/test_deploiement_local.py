"""Contrat du kit de serveur local (deploy/local, scripts/local.sh) : les propriétés de sécurité ne se perdent pas silencieusement.

Contrôles statiques (aucun Docker lancé) : un seul port publié et lié à la boucle locale par défaut, aucun secret littéral, `.env` généré
avec des droits privés et ignoré par Git, données fictives ajoutées seulement en mode démonstration, certificat interne.
"""
import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
COMPOSE = (RACINE / "deploy" / "local" / "docker-compose.yml").read_text(encoding="utf-8")
CADDY = (RACINE / "deploy" / "local" / "Caddyfile").read_text(encoding="utf-8")
SCRIPT = (RACINE / "scripts" / "local.sh").read_text(encoding="utf-8")
INIT = (RACINE / "scripts" / "local_init.sh").read_text(encoding="utf-8")


def service(nom):
    """Le bloc d'un service du compose, du nom jusqu'au service suivant (analyse textuelle : pas de dépendance à PyYAML)."""
    bloc = re.search(rf"(?ms)^  {nom}:\n(.*?)(?=^  \w[\w-]*:\n|^volumes:|\Z)", COMPOSE)
    assert bloc, f"service {nom} introuvable"
    return bloc.group(1)


class ExpositionTests(unittest.TestCase):
    def test_only_the_proxy_publishes_a_port(self):
        self.assertEqual(COMPOSE.count("ports:"), 1)
        self.assertIn("ports:", service("proxy"))
        for nom in ("db", "app", "init"):
            self.assertNotIn("ports:", service(nom), nom)

    def test_the_proxy_listens_on_the_loopback_interface_by_default(self):
        self.assertRegex(service("proxy"), r'\$\{LOCAL_BIND:-127\.0\.0\.1\}')

    def test_the_certificate_is_issued_by_the_internal_authority_and_http_is_not_redirected_to_a_wrong_port(self):
        self.assertIn("tls internal", CADDY)
        self.assertIn("auto_https disable_redirects", CADDY)

    def test_the_application_trusts_the_proxy_header_only_because_only_the_proxy_reaches_it(self):
        self.assertIn('DJANGO_BEHIND_TLS_PROXY: "true"', service("app"))


class SecretsEtRolesTests(unittest.TestCase):
    def test_no_literal_secret_in_the_kit(self):
        for nom, texte in (("compose", COMPOSE), ("script", SCRIPT), ("init", INIT), ("caddy", CADDY)):
            with self.subTest(nom):
                self.assertNotRegex(texte, r"(?i)(password|secret|token)\w*\s*[:=]\s*['\"]?[A-Za-z0-9]{16,}")

    def test_secrets_are_generated_at_random_and_the_file_is_private_and_ignored(self):
        self.assertIn("openssl rand", SCRIPT)
        self.assertIn("chmod 600", SCRIPT)
        self.assertIn("umask 077", SCRIPT)
        self.assertRegex((RACINE / ".gitignore").read_text(encoding="utf-8"), r"(?m)^\.env$")

    def test_the_owner_credentials_go_only_to_the_init_service(self):
        self.assertNotIn("DJANGO_DATABASE_URL_OWNER", service("app"))
        self.assertIn("env_file: .env", service("init"))
        self.assertNotIn("env_file", service("app"))

    def test_the_database_link_is_explicit_about_tls_because_the_internal_database_has_none(self):
        self.assertEqual(SCRIPT.count("sslmode=disable"), 3)    # deux adresses et le commentaire qui l'explique


class CacheDeSessionTests(unittest.TestCase):
    """D-QA-2 : les sessions sont dans Redis, jamais exposé, protégé par mot de passe, et l'application l'utilise."""

    def test_the_cache_publishes_no_port_and_demands_a_password(self):
        bloc = service("cache")
        self.assertNotIn("ports:", bloc)
        self.assertIn("--requirepass", bloc)
        self.assertIn('"--appendonly", "yes"', bloc)

    def test_the_application_waits_for_the_cache_and_receives_its_address(self):
        app = service("app")
        self.assertIn("DJANGO_REDIS_URL", app)
        self.assertRegex(app, r"cache:\s+condition: service_healthy")

    def test_the_password_is_generated_at_random_and_an_older_install_is_completed(self):
        self.assertIn("REDIS_PASSWORD=$cache", SCRIPT)
        self.assertRegex(SCRIPT, r"completer_env\(\)")
        self.assertRegex(SCRIPT, r'creer_env "\$\{1:-\}"\s+completer_env')


class DonneesEtSauvegardeTests(unittest.TestCase):
    def test_fictitious_data_is_added_only_in_demo_mode(self):
        self.assertRegex(INIT, r'if \[ "\$\{DJANGO_DEMO_MODE:-false\}" = "true" \]; then\s+echo[^\n]*\n\s+python manage\.py seed_demo')
        self.assertEqual(INIT.count("manage.py seed_demo"), 1)    # une seule fois, et seulement dans la condition vérifiée ci-dessus

    def test_the_demo_mode_never_sends_real_email_or_automatic_reminders(self):
        app = service("app")
        self.assertIn("console.EmailBackend", app)
        self.assertIn('DJANGO_RENT_REMINDER_EMAIL: "false"', app)
        self.assertIn('DJANGO_PROPOSER_RELANCES: "false"', app)

    def test_a_backup_is_private_and_an_empty_one_is_discarded(self):
        self.assertIn("chmod 700", SCRIPT)
        self.assertIn("umask 077", SCRIPT)
        self.assertRegex(SCRIPT, r'\[ -s "\$fichier" \] \|\| \{ rm -f "\$fichier"')

    def test_destroying_the_data_requires_an_explicit_confirmation(self):
        self.assertRegex(SCRIPT, r'\[ "\$reponse" = "OUI" \] \|\| \{ echo "Abandon\."; exit 1; \}')


if __name__ == "__main__":
    unittest.main()
