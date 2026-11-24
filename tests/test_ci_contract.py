"""R4.1 : l'intégration continue et la configuration de production sont vérifiables, pas seulement décrites."""
import os
import re
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "ci.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def run_manage(*args, env_extra=None):
    """Lance manage.py dans un interpréteur séparé, avec un environnement entièrement contrôlé."""
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), **(env_extra or {})}
    return subprocess.run([sys.executable, "manage.py", *args], cwd=ROOT, env=env, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell


# Clé tirée au hasard à chaque exécution : jamais de secret littéral dans le dépôt.
PRODUCTION = {"DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": secrets.token_urlsafe(60),
              "DJANGO_ALLOWED_HOSTS": "exemple.test", "DJANGO_HSTS_SECONDS": "3600",
              "DJANGO_HSTS_INCLUDE_SUBDOMAINS": "true", "DJANGO_HSTS_PRELOAD": "true"}


class ProductionConfigurationTests(unittest.TestCase):
    def test_check_deploy_is_clean_in_production_configuration(self):
        """Architecture sécurité : `check --deploy` doit être propre. Tout avertissement fait échouer."""
        done = run_manage("check", "--deploy", "--fail-level", "WARNING", env_extra=PRODUCTION)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("no issues", done.stdout + done.stderr)


class DatabasePathTests(unittest.TestCase):
    def test_the_sqlite_file_can_be_moved_by_the_environment(self):
        """Permet de migrer depuis une base vide sans toucher à la base de développement."""
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "vide.sqlite3"
            done = run_manage("migrate", "--noinput", env_extra={"DJANGO_DEBUG": "true", "DJANGO_SQLITE_PATH": str(target)})
            self.assertEqual(done.returncode, 0, done.stderr[-500:])
            self.assertTrue(target.exists() and target.stat().st_size > 0)


class MigrationConsistencyTests(unittest.TestCase):
    OUR_APPS = ("accounts", "annonces", "core", "audit", "md_cptable", "md_etat_lieu", "md_extranet", "md_finance",
                "md_GED", "md_locative", "md_reg", "md_syndic", "md_transaction", "md_travaux")

    def test_our_models_have_no_unmigrated_change(self):
        done = run_manage("makemigrations", "--check", "--dry-run", *self.OUR_APPS, env_extra={"DJANGO_DEBUG": "true"})
        self.assertEqual(done.returncode, 0, "modèle modifié sans migration :\n" + done.stdout + done.stderr)


class CiFilesTests(unittest.TestCase):
    def test_the_script_exists_is_executable_and_valid_shell(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/ci.sh manquant")
        self.assertTrue(os.access(SCRIPT, os.X_OK), "scripts/ci.sh n'est pas exécutable")
        self.assertEqual(subprocess.run(["sh", "-n", str(SCRIPT)], capture_output=True, text=True).returncode, 0)  # noqa: S603, S607 - arguments internes fixes, sans shell

    def test_the_script_runs_every_required_step(self):
        text = SCRIPT.read_text(encoding="utf-8")
        for needle in ("manage.py check", "makemigrations --check", "migrate", "check --deploy", "--fail-level", "collectstatic", "manage.py test"):
            self.assertIn(needle, text, f"étape absente du script : {needle}")

    def test_the_script_never_embeds_a_secret(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"SECRET_KEY\s*=\s*['\"]?[A-Za-z0-9]{12,}")

    def test_the_workflow_runs_the_same_script_with_least_privilege(self):
        self.assertTrue(WORKFLOW.is_file(), ".github/workflows/ci.yml manquant")
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("sh scripts/ci.sh", text)
        self.assertIn("pull_request", text)
        self.assertRegex(text, r"permissions:\s*\n\s+contents:\s*read")
        self.assertNotIn("secrets.", text, "la CI n'a besoin d'aucun secret")

    def test_the_workflow_also_runs_the_suite_on_postgresql_without_any_password(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("image: postgres:16", text)
        self.assertIn("DJANGO_DATABASE_URL", text)
        # Service éphémère isolé du job : authentification « trust », donc aucun mot de passe à écrire dans le dépôt.
        self.assertIn("POSTGRES_HOST_AUTH_METHOD: trust", text)
        self.assertNotRegex(text, r"postgres(ql)?://[^:@\s]+:[^@\s]+@")


class CiNeverTouchesAnExternalDatabaseByDefaultTests(unittest.TestCase):
    """Un développeur qui a DJANGO_DATABASE_URL dans son environnement ne doit pas voir `ci.sh` migrer cette base."""

    def _seen_url(self, extra):
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "vu.txt"
            shim = Path(tmp) / "python-factice"
            # Faux interpréteur : note la valeur vue par la première commande de ci.sh, puis fait échouer le script.
            shim.write_text(f'#!/bin/sh\nprintf "%s" "${{DJANGO_DATABASE_URL:-<absente>}}" > "{record}"\nexit 1\n', encoding="utf-8")
            shim.chmod(0o755)
            env = {"PATH": os.environ.get("PATH", ""), "PYTHON": str(shim), "DJANGO_DATABASE_URL": "postgresql://u:p@h/vraie", **extra}
            subprocess.run(["sh", str(SCRIPT)], cwd=ROOT, env=env, capture_output=True, text=True)  # noqa: S603, S607 - arguments internes fixes, sans shell
            return record.read_text(encoding="utf-8")

    def test_the_variable_is_ignored_unless_explicitly_allowed(self):
        self.assertEqual(self._seen_url({}), "<absente>")

    def test_the_variable_is_kept_when_explicitly_allowed(self):
        self.assertEqual(self._seen_url({"CI_ALLOW_DATABASE_URL": "true"}), "postgresql://u:p@h/vraie")

    def test_the_postgresql_job_opts_in_explicitly(self):
        self.assertIn('CI_ALLOW_DATABASE_URL: "true"', WORKFLOW.read_text(encoding="utf-8"))



class StaticAnalysisInCiTests(unittest.TestCase):
    """La passe `ruff` (nommage, sécurité, exceptions larges, logique) fait partie de la CI : elle ne dépend plus de la mémoire de quelqu'un."""

    def test_ruff_is_a_pinned_development_dependency_kept_out_of_the_runtime_requirements(self):
        dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
        self.assertRegex(dev, r"(?m)^ruff==\d+\.\d+\.\d+$")
        self.assertNotIn("ruff", (ROOT / "requirements.txt").read_text(encoding="utf-8"), "l'image d'exécution n'a pas besoin de ruff")

    def test_the_script_runs_ruff_with_the_agreed_rules_and_fails_when_it_is_missing(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("ruff", text)
        for rule_set in ("N,S,BLE,E722,B,F", "N,S105,S106,S107,S108,S603,S607,BLE,E722,F"):
            self.assertIn(rule_set, text, f"jeu de règles absent : {rule_set}")
        self.assertIn("requirements-dev.txt", text, "le message d'erreur doit dire comment installer ruff")

    def test_both_workflow_jobs_install_the_development_requirements(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertEqual(text.count("-r requirements-dev.txt"), 2, "les deux jobs qui lancent ci.sh doivent installer ruff")


class LintScopeTests(unittest.TestCase):
    """La porte de lint couvre TOUTES les applications du dépôt, pas une liste de fichiers choisis un à un."""

    def ruff_command(self):
        text = SCRIPT.read_text(encoding="utf-8")
        start = text.index('"$PYTHON" -m ruff check --no-cache --select N,S,BLE,E722,B,F')
        return text[start:text.index("# Tests :", start)]

    def apps_of_the_script(self):
        match = re.search(r'(?m)^APPS="([^"]+)"', SCRIPT.read_text(encoding="utf-8"))
        self.assertIsNotNone(match, "la liste APPS de scripts/ci.sh est introuvable")
        return set(match.group(1).split())

    def test_every_application_directory_of_the_repository_is_in_the_script_list(self):
        on_disk = {path.parent.name for path in ROOT.glob("*/apps.py")}
        self.assertTrue(on_disk, "aucune application trouvée : le test ne vérifierait rien")
        self.assertEqual(on_disk - self.apps_of_the_script(), set(), "application absente de APPS : hors porte de lint")

    def test_the_lint_step_uses_that_list_and_skips_only_migrations_and_empty_test_stubs(self):
        command = self.ruff_command()
        self.assertIn("$APPS", command, "le lint doit analyser la liste APPS, pas des fichiers choisis")
        for excluded in ("migrations", "tests.py"):
            self.assertRegex(command, rf"--extend-exclude\s+['\"]?{re.escape(excluded)}", f"{excluded} doit être exclu explicitement")
        self.assertNotRegex(command, r"--exclude\s", "--exclude remplacerait les exclusions par défaut (venv, .git…)")

