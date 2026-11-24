"""Kit de déploiement de la démo (deploy/demo) : ce qu'il ne doit jamais contenir ni exposer.

Aucun Docker n'est lancé ici : on contrôle le texte des fichiers (les fichiers sont lus par un humain et par un
hébergeur, une erreur y est silencieuse jusqu'au déploiement).
"""
import re
import stat
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "deploy" / "demo"
COMPOSE = KIT / "docker-compose.yml"
CADDY = KIT / "Caddyfile"
ENV_EXAMPLE = KIT / "env.example"
INIT = ROOT / "scripts" / "demo_init.sh"
REQUIRED_PUBLIC_NAME = "demo.exemple.com"


def text(path):
    return path.read_text(encoding="utf-8")


def variables(path):
    return {m.group(1) for m in re.finditer(r"^([A-Z][A-Z0-9_]+)=", text(path), re.M)}


class KitFilesTests(unittest.TestCase):
    def test_every_file_of_the_kit_exists(self):
        for path in (COMPOSE, CADDY, ENV_EXAMPLE, INIT):
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file(), f"{path} manque")

    def test_the_init_script_is_executable_and_stops_on_error(self):
        self.assertTrue(INIT.stat().st_mode & stat.S_IXUSR, "scripts/demo_init.sh doit être exécutable")
        self.assertRegex(text(INIT), r"(?m)^set -eu", "le script doit s'arrêter à la première erreur")


class NoSecretInTheKitTests(unittest.TestCase):
    SECRET_NAMES = ("SECRET_KEY", "PASSWORD", "TOKEN", "_KEY")

    def test_the_env_example_holds_placeholders_only(self):
        for line in text(ENV_EXAMPLE).splitlines():
            name, _, value = line.partition("=")
            if line.startswith("#") or not any(word in name for word in self.SECRET_NAMES):
                continue
            with self.subTest(variable=name):
                self.assertTrue(value == "" or value.startswith("CHANGER") or value.startswith("<"),
                                f"{name} doit rester vide ou un repère à remplacer, jamais une valeur")

    def test_no_secret_looking_value_anywhere_in_the_kit(self):
        pattern = re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|"
                             r"(?i:password|secret_key|token)\s*[=:]\s*['\"]?[A-Za-z0-9+/_\-]{16,}['\"]?(?!\s*\}|\$)")
        for path in (COMPOSE, CADDY, ENV_EXAMPLE, INIT):
            for number, line in enumerate(text(path).splitlines(), 1):
                if "${" in line or line.lstrip().startswith("#") or "CHANGER" in line:
                    continue
                with self.subTest(path=path.name, line=number):
                    self.assertIsNone(pattern.search(line))

    def test_a_database_url_in_the_kit_never_carries_a_real_password(self):
        pattern = re.compile(r"://[^:/\s@]+:([^@\s]+)@")
        for path in (COMPOSE, ENV_EXAMPLE, INIT):
            for number, line in enumerate(text(path).splitlines(), 1):
                for password in pattern.findall(line):
                    with self.subTest(path=path.name, line=number):
                        self.assertTrue(password.startswith("CHANGER") or password.startswith("$"), "mot de passe en clair dans une adresse")

    def test_the_real_env_file_is_never_tracked(self):
        self.assertRegex(text(ROOT / ".gitignore"), r"(?m)^\.env$|^deploy/demo/\.env$|^\*\.env$", "c'est Git qu'il faut protéger, pas seulement Docker")


class ExposureTests(unittest.TestCase):
    def test_only_the_proxy_publishes_ports_and_only_80_and_443(self):
        compose = text(COMPOSE)
        published = re.findall(r'(?m)^\s+-\s*"?(?:[0-9.]+:)?(\d+):\d+"?\s*$', compose)
        self.assertEqual(sorted(set(published)), ["443", "80"], "seuls 80 et 443 peuvent être publiés")

    def test_the_database_and_the_application_are_not_published(self):
        services = re.split(r"(?m)^  (?=[a-z_]+:\s*$)", text(COMPOSE))
        for block in services:
            name = block.split(":", 1)[0].strip()
            if name in ("db", "app"):
                with self.subTest(service=name):
                    self.assertNotRegex(block, r"(?m)^\s+ports:", f"{name} ne doit publier aucun port")

    def test_the_proxy_terminates_tls_for_the_public_name_only(self):
        caddy = text(CADDY)
        self.assertIn("{$DEMO_DOMAIN}", caddy)
        self.assertIn("reverse_proxy app:8000", caddy)

    def test_the_app_trusts_the_proxy_header_because_only_the_proxy_can_reach_it(self):
        self.assertIn("DJANGO_BEHIND_TLS_PROXY=true", text(ENV_EXAMPLE))


def service_block(name):
    blocks = re.split(r"(?m)^  (?=[a-z_]+:\s*$)", text(COMPOSE))
    return next(block for block in blocks if block.split(":", 1)[0].strip() == name)


class LeastPrivilegeTests(unittest.TestCase):
    """Relecture indépendante : le conteneur qui sert les requêtes ne doit pas porter les identifiants du propriétaire de la base."""

    def test_the_web_application_receives_no_owner_credential_and_no_env_file(self):
        app = service_block("app")
        self.assertNotRegex(app, r"(?m)^\s+env_file:", "env_file donnerait toutes les variables, propriétaire compris")
        for forbidden in ("OWNER", "DEMO_PASSWORD", "POSTGRES_RUNTIME_PASSWORD"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, app)

    def test_the_web_application_gets_exactly_the_settings_it_needs(self):
        app = service_block("app")
        for needed in ("DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS", "DJANGO_DEMO_MODE",
                       "DJANGO_EMAIL_BACKEND", "DJANGO_RENT_REMINDER_EMAIL", "DJANGO_BEHIND_TLS_PROXY",
                       "DJANGO_HSTS_SECONDS", "DJANGO_DATABASE_URL"):
            with self.subTest(needed=needed):
                self.assertRegex(app, rf"(?m)^\s+{needed}:\s*\$\{{{needed}(:-[^}}]*)?\}}")

    def test_only_the_one_shot_init_service_gets_the_owner_credentials(self):
        self.assertRegex(service_block("init"), r"(?m)^\s+env_file:")
        services = [n for n in re.findall(r"(?m)^  ([a-z_]+):\s*$", text(COMPOSE).split("\nnetworks:")[0]) if n != "init"]
        self.assertTrue({"app", "proxy"} <= set(services), services)
        for name in services:
            block = service_block(name)
            with self.subTest(service=name):
                if name != "db":  # la base crée le rôle propriétaire : elle le connaît forcément
                    self.assertNotIn("OWNER", block)
                self.assertNotRegex(block, r"(?m)^\s+env_file:", "tout le .env, propriétaire compris, atteindrait ce conteneur")
                self.assertNotRegex(block, r"(?m)^\s+-\s*\S*\.env\b", "le fichier .env ne se monte pas non plus")
                self.assertNotIn("<<:", block, "une ancre YAML pourrait importer l'environnement de init")


class DemoSafetyTests(unittest.TestCase):
    def test_the_demo_is_a_demo_and_never_sends_real_mail_by_default(self):
        env = text(ENV_EXAMPLE)
        self.assertIn("DJANGO_DEMO_MODE=true", env)
        self.assertRegex(env, r"(?m)^DJANGO_EMAIL_BACKEND=django\.core\.mail\.backends\.console\.EmailBackend$")

    def test_the_kit_asks_for_https_origins_and_a_long_hsts_only_after_a_decision(self):
        env = text(ENV_EXAMPLE)
        self.assertIn("DJANGO_CSRF_TRUSTED_ORIGINS=https://", env)
        self.assertRegex(env, r"(?m)^DJANGO_HSTS_SECONDS=3600$", "HSTS court au départ : il est difficile à défaire")
        self.assertNotRegex(env, r"(?m)^DJANGO_HSTS_(INCLUDE_SUBDOMAINS|PRELOAD)=true")

    def test_the_init_script_never_resets_or_deletes_data(self):
        script = text(INIT)
        for forbidden in ("flush", "DROP ", "dropdb", "rm -r", "sqlflush", "reset_db"):
            with self.subTest(word=forbidden):
                self.assertNotIn(forbidden, script)
        self.assertIn("seed_demo", script)

    def test_the_init_script_migrates_with_the_owner_role_and_runs_the_app_with_the_runtime_role(self):
        script = text(INIT)
        self.assertRegex(script, r'(?m)^\s*DJANGO_DATABASE_URL="\$DJANGO_DATABASE_URL_OWNER"\s+python manage\.py migrate',
                         "la migration doit s'exécuter AVEC l'adresse du rôle propriétaire, sur la même ligne")

    def test_every_variable_of_the_compose_file_is_documented_in_the_env_example(self):
        used = set(re.findall(r"\$\{([A-Z][A-Z0-9_]+)", text(COMPOSE) + text(CADDY)))
        self.assertLessEqual(used, variables(ENV_EXAMPLE) | {"DEMO_DOMAIN"}, "variable utilisée mais non documentée")


if __name__ == "__main__":
    unittest.main()
