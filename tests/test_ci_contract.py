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
              "DJANGO_SQLITE_PATH": os.path.join(tempfile.gettempdir(), "abad-ci-contract.sqlite3"),
              "DJANGO_ALLOWED_HOSTS": "exemple.test", "DJANGO_HSTS_SECONDS": "31536000",
              "DJANGO_HSTS_INCLUDE_SUBDOMAINS": "true", "DJANGO_HSTS_PRELOAD": "true",
              # Comme le serveur de recette (deploy/local/docker-compose.yml) : cache partagé et proxy TLS de confiance (SEC-07, identites.W001/W002).
              "DJANGO_BEHIND_TLS_PROXY": "true", "DJANGO_REDIS_URL": f"redis://:{secrets.token_urlsafe(16)}@cache.exemple.test:6379/0"}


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
    OUR_APPS = ("accounts", "annonces", "core", "audit", "identites", "md_cptable", "md_etat_lieu", "md_extranet", "md_finance",
                "md_GED", "md_locative", "md_reg", "md_syndic", "md_transaction", "md_travaux")

    def test_our_models_have_no_unmigrated_change(self):
        done = run_manage("makemigrations", "--check", "--dry-run", *self.OUR_APPS, env_extra={"DJANGO_DEBUG": "true"})
        self.assertEqual(done.returncode, 0, "modèle modifié sans migration :\n" + done.stdout + done.stderr)


    def test_the_global_check_reports_nothing_outside_the_known_auth_state(self):
        """DB-04 : `makemigrations --check --dry-run` sans argument ne signale QUE `auth` (décision humaine en attente) ; toute autre application (y compris celles absentes de OUR_APPS) fait échouer."""
        done = run_manage("makemigrations", "--check", "--dry-run", env_extra={"DJANGO_DEBUG": "true"})
        reported = set(re.findall(r"^Migrations for '([\w.]+)':", done.stdout, flags=re.MULTILINE))
        self.assertLessEqual(reported, {"auth"}, "modèle modifié sans migration hors auth : " + done.stdout + done.stderr)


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
        # \b : « balayage_secrets.py » (script de détection) n'est pas le contexte GitHub `secrets.X`.
        self.assertNotRegex(text, r"\bsecrets\.", "la CI n'a besoin d'aucun secret")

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
        self.assertEqual(text.count("pip install -r requirements.txt -r requirements-dev.txt"), 2, "les deux jobs qui lancent ci.sh doivent installer ruff")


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



class CoverageGateInCiTests(unittest.TestCase):
    """QA-1 : la couverture est mesurée à chaque CI, un seuil mesuré (jamais inventé) bloque une régression, les rapports sont conservés."""

    def pyproject(self):
        return (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    def test_coverage_is_a_pinned_development_dependency_kept_out_of_the_runtime_requirements(self):
        dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
        self.assertRegex(dev, r"(?m)^coverage==\d+\.\d+(\.\d+)?$")
        self.assertNotIn("coverage", (ROOT / "requirements.txt").read_text(encoding="utf-8"))

    def test_the_threshold_is_declared_once_in_the_project_configuration_and_is_a_real_number(self):
        match = re.search(r"(?m)^fail_under\s*=\s*(\d+(?:\.\d+)?)\s*$", self.pyproject())
        self.assertIsNotNone(match, "seuil `fail_under` absent de pyproject.toml")
        self.assertGreaterEqual(float(match.group(1)), 90, "un seuil sous la ligne de base mesurée ne protège rien")
        self.assertLessEqual(float(match.group(1)), 100)
        self.assertNotIn("fail-under", SCRIPT.read_text(encoding="utf-8"), "un seul endroit pour le seuil : pyproject.toml")

    def test_branch_coverage_is_measured_and_migrations_and_empty_stubs_are_the_only_exclusions(self):
        text = self.pyproject()
        self.assertRegex(text, r"(?m)^branch\s*=\s*true")
        for omitted in ("*/migrations/*", "*/tests.py"):
            self.assertIn(omitted, text)

    def test_the_script_measures_the_test_run_and_fails_when_coverage_is_missing(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertRegex(text, r"coverage run")
        self.assertRegex(text, r"coverage report")
        self.assertRegex(text, r"coverage xml")
        self.assertIn("requirements-dev.txt", text)
        self.assertLess(text.index("coverage run"), text.index("coverage report"))

    def test_the_script_writes_reports_outside_the_tracked_tree_and_git_ignores_them(self):
        self.assertIn("COVERAGE_REPORT_DIR", SCRIPT.read_text(encoding="utf-8"))
        self.assertRegex((ROOT / ".gitignore").read_text(encoding="utf-8"), r"(?m)^/?reports/?$")

    def test_the_workflow_keeps_the_reports_even_when_the_run_fails(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("actions/upload-artifact", text)
        self.assertRegex(text, r"if:\s*always\(\)")


class CoverageScopeTests(unittest.TestCase):
    """La mesure de couverture porte sur les mêmes applications que la porte de lint : une application ajoutée ne peut pas y échapper."""

    def test_coverage_sources_are_the_lint_applications_plus_src(self):
        script = SCRIPT.read_text(encoding="utf-8")
        apps = set(re.search(r'(?m)^APPS="([^"]+)"', script).group(1).split())
        block = re.search(r"(?s)\[tool\.coverage\.run\].*?source\s*=\s*\[(.*?)\]", (ROOT / "pyproject.toml").read_text(encoding="utf-8")).group(1)
        self.assertEqual(set(re.findall(r'"([^"]+)"', block)), apps | {"src"})


class CoverageStepFailureReportingTests(unittest.TestCase):
    """Étape 6 de `ci.sh` : un dossier de rapports impossible à créer et deux échecs de nature différente (seuil, rapport) sont dits clairement.

    Le vrai script est exécuté avec un faux interpréteur qui réussit partout sauf aux commandes `coverage` choisies.
    """

    def run_script(self, *, report_status=0, xml_status=0, reports_dir=None):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "python"
            fake.write_text(
                "#!/bin/sh\n"
                'case "$*" in\n'
                f"  *'coverage report'*) exit {report_status};;\n"
                f"  *'coverage xml'*) exit {xml_status};;\n"
                "  *) exit 0;;\n"
                "esac\n", encoding="utf-8")
            fake.chmod(0o755)
            env = {"PATH": os.environ.get("PATH", ""), "PYTHON": str(fake), "COVERAGE_REPORT_DIR": reports_dir or str(Path(tmp) / "rapports")}
            return subprocess.run(["sh", str(SCRIPT)], cwd=ROOT, env=env, capture_output=True, text=True)  # noqa: S603, S607 - arguments internes fixes, sans shell

    def test_a_reports_folder_that_cannot_be_created_is_named_in_the_error(self):
        resultat = self.run_script(reports_dir="/dev/null/rapports")
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("dossier des rapports", resultat.stderr)
        self.assertIn("/dev/null/rapports", resultat.stderr)

    def test_everything_green_exits_zero(self):
        resultat = self.run_script()
        self.assertEqual(resultat.returncode, 0, resultat.stderr[-400:])
        self.assertIn("toutes les étapes ont réussi", resultat.stdout)

    def test_a_threshold_failure_keeps_its_exit_code_even_when_a_report_step_also_fails(self):
        resultat = self.run_script(report_status=2, xml_status=1)
        self.assertEqual(resultat.returncode, 2)
        self.assertIn("seuil", resultat.stderr)
        self.assertIn("rapport", resultat.stderr, "les deux échecs sont dits, pas confondus")

    def test_a_report_failure_alone_is_not_reported_as_a_threshold_failure(self):
        resultat = self.run_script(xml_status=1)
        self.assertEqual(resultat.returncode, 1)
        self.assertIn("rapport", resultat.stderr)
        self.assertNotIn("seuil", resultat.stderr)

    def test_a_threshold_failure_alone_is_not_reported_as_a_report_failure(self):
        resultat = self.run_script(report_status=2)
        self.assertEqual(resultat.returncode, 2)
        self.assertIn("seuil", resultat.stderr)
        self.assertNotIn("impossible", resultat.stderr)


class SupplyChainAndMergedCoverageTests(unittest.TestCase):
    """QA-4 et QA-6 : audit des dépendances de développement, typage en simple avertissement, couverture fusionnée des deux jobs."""

    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_both_requirement_files_are_audited_for_known_vulnerabilities(self):
        self.assertIn("pip-audit -r requirements.txt", self.workflow)
        self.assertIn("pip-audit -r requirements-dev.txt", self.workflow)

    def test_typing_is_only_a_warning_and_never_blocks_a_merge(self):
        bloc = self.workflow[self.workflow.index("  typage:"):]
        self.assertIn("continue-on-error: true", bloc.split("\n  couverture")[0])
        self.assertIn("mypy", bloc)

    def test_the_script_keeps_the_coverage_data_file_with_the_reports(self):
        self.assertRegex(SCRIPT.read_text(encoding="utf-8"), r'cp "\$COVERAGE_FILE" "\$REPORTS/coverage\.data"')

    def test_a_job_merges_the_sqlite_and_postgresql_coverage_and_applies_the_threshold(self):
        bloc = self.workflow[self.workflow.index("  couverture-fusionnee:"):]
        for attendu in ("needs: [tests, tests-postgresql]", "if: always()", "couverture-sqlite", "couverture-postgresql", "coverage combine", "coverage report"):
            self.assertIn(attendu, bloc)
