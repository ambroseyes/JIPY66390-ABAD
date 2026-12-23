"""SEC-20 (DevSecOps) : les contrôles de sécurité de la CI existent, sont bloquants, et fonctionnent réellement (scanner de secrets, vérification de production)."""
import os
import re
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "ci_securite.sh"
WORKFLOW = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
sys.path.insert(0, str(ROOT / "scripts"))
import verifier_production  # noqa: E402


def depot_temporaire(tmp, fichiers):
    subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)  # noqa: S603, S607 - commande fixe
    for nom, contenu in fichiers.items():
        (Path(tmp) / nom).write_text(contenu, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)  # noqa: S603, S607 - commande fixe


class DetectionDeSecretsTests(unittest.TestCase):
    def lancer(self, fichiers):
        with tempfile.TemporaryDirectory() as tmp:
            depot_temporaire(tmp, fichiers)
            return subprocess.run([sys.executable, str(ROOT / "scripts" / "analyse_secrets.py"), tmp], capture_output=True, text=True)  # noqa: S603

    def test_a_cloud_access_key_is_found_and_its_value_is_never_printed(self):
        cle = "AKIA" + "".join(secrets.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567") for _ in range(16))  # construite à l'exécution
        fait = self.lancer({"conf.py": f'ACCES = "{cle}"\n'})
        self.assertEqual(fait.returncode, 1)
        self.assertIn("conf.py:1", fait.stdout)
        self.assertNotIn(cle, fait.stdout + fait.stderr)

    def test_a_private_key_header_and_a_url_with_credentials_are_found(self):
        mdp = secrets.token_urlsafe(12)
        fait = self.lancer({"a.pem": "-----BEGIN " + "PRIVATE KEY-----\n", "b.env": f"URL=postgresql://appli:{mdp}@db.interne/base\n"})
        self.assertEqual(fait.returncode, 1)
        self.assertIn("a.pem:1", fait.stdout)
        self.assertIn("b.env:1", fait.stdout)
        self.assertNotIn(mdp, fait.stdout + fait.stderr)

    def test_a_literal_secret_assignment_is_found(self):
        valeur = secrets.token_urlsafe(30)
        fait = self.lancer({"x.py": f'API_KEY = "{valeur}"\n'})
        self.assertEqual(fait.returncode, 1)
        self.assertNotIn(valeur, fait.stdout)

    def test_environment_reads_placeholders_and_marked_lines_are_not_findings(self):
        fait = self.lancer({
            "ok.py": 'import os\nSECRET_KEY = os.environ["DJANGO_SECRET_KEY"]\nURL = "postgresql://utilisateur:motdepasse@hote/base"\n',
            "doc.md": "DJANGO_DATABASE_URL=postgresql://abad_app:${EXECUTION}@db:5432/abad\n",
            "marque.py": 'JETON = "' + secrets.token_urlsafe(30) + '"  # secret-scan: ok (valeur factice de démonstration)\n'})
        self.assertEqual(fait.returncode, 0, fait.stdout)

    def test_the_repository_itself_is_clean(self):
        fait = subprocess.run([sys.executable, str(ROOT / "scripts" / "analyse_secrets.py"), str(ROOT)], capture_output=True, text=True)  # noqa: S603
        self.assertEqual(fait.returncode, 0, fait.stdout)


class VerificationDeProductionTests(unittest.TestCase):
    SORTIE = "WARNINGS:\n?: (security.W004) HSTS\n?: (security.W008) redirection\n?: (identites.W002) proxy\n"

    def test_an_undecided_warning_is_reported_and_the_decided_one_is_tolerated(self):
        self.assertEqual(verifier_production.avertissements_inattendus(self.SORTIE), {"security.W008", "identites.W002"})

    def test_nothing_is_tolerated_once_the_hsts_decision_is_made(self):
        self.assertEqual(verifier_production.avertissements_inattendus(self.SORTIE, set()), {"security.W004", "security.W008", "identites.W002"})

    def test_the_real_production_configuration_leaves_only_the_decided_warning(self):
        env = {"PATH": os.environ.get("PATH", "")}
        fait = subprocess.run([sys.executable, str(ROOT / "scripts" / "verifier_production.py")], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603
        self.assertEqual(fait.returncode, 0, fait.stdout + fait.stderr)


class ScriptDeSecuriteTests(unittest.TestCase):
    def test_the_script_is_executable_valid_shell_and_runs_every_control(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        self.assertEqual(subprocess.run(["sh", "-n", str(SCRIPT)]).returncode, 0)  # noqa: S603, S607
        texte = SCRIPT.read_text(encoding="utf-8")
        for attendu in ("analyse_secrets.py", "verifier_production.py", "bandit", "semgrep", "pip_audit", "manage.py test", "tests.test_permissions_iam",
                        "tests.test_data_isolation", "tests.test_extranet_isolation", "tests.test_csrf", "tests.test_infra_securite"):
            self.assertIn(attendu, texte)
        self.assertNotRegex(texte, r"\|\|\s*true", "un contrôle de sécurité ne doit jamais être neutralisé")

    def test_every_test_module_named_by_the_script_exists(self):
        for module in re.findall(r"tests\.(test_\w+)", SCRIPT.read_text(encoding="utf-8")):
            self.assertTrue((ROOT / "tests" / f"{module}.py").is_file(), module)

    def _lancer_sans_outils(self, strict):
        with tempfile.TemporaryDirectory() as tmp:
            faux = Path(tmp) / "python"
            # Faux interpréteur : `-m <outil> --version` échoue (outil absent), tout le reste réussit.
            faux.write_text('#!/bin/sh\ncase "$*" in *"--version"*) exit 1;; *) exit 0;; esac\n', encoding="utf-8")
            faux.chmod(0o755)
            env = {"PATH": os.environ.get("PATH", ""), "PYTHON": str(faux), **({"CI_STRICT": "true"} if strict else {})}
            return subprocess.run(["sh", str(SCRIPT)], cwd=ROOT, env=env, capture_output=True, text=True)  # noqa: S603, S607

    def test_locally_a_missing_tool_is_reported_as_not_executed_never_as_passed(self):
        fait = self._lancer_sans_outils(strict=False)
        self.assertEqual(fait.returncode, 0, fait.stderr)
        self.assertIn("NON EXÉCUTÉ : bandit", fait.stdout)
        self.assertIn("NON EXÉCUTÉ : semgrep", fait.stdout)
        self.assertIn("MAIS NON EXÉCUTÉ", fait.stdout)
        self.assertNotIn("tous les contrôles ont réussi", fait.stdout)

    def test_in_strict_mode_a_missing_tool_fails_the_run(self):
        fait = self._lancer_sans_outils(strict=True)
        self.assertNotEqual(fait.returncode, 0)
        self.assertIn("bandit est requis", fait.stderr)


class WorkflowSecuriteTests(unittest.TestCase):
    def bloc(self, nom):
        debut = WORKFLOW.index(f"\n  {nom}:\n")
        suite = re.search(r"\n  [\w-]+:\n", WORKFLOW[debut + 1:])
        return WORKFLOW[debut:debut + 1 + suite.start()] if suite else WORKFLOW[debut:]

    def test_a_blocking_security_job_runs_the_script_in_strict_mode(self):
        bloc = self.bloc("securite")
        self.assertIn("sh scripts/ci_securite.sh", bloc)
        self.assertIn('CI_STRICT: "true"', bloc)
        for outil in ("bandit", "semgrep", "pip-audit"):
            self.assertIn(outil, bloc)
        self.assertNotIn("continue-on-error", bloc)

    def test_only_the_typing_job_may_fail_without_blocking(self):
        self.assertEqual(WORKFLOW.count("continue-on-error"), 1)
        self.assertIn("continue-on-error", self.bloc("typage"))

    def test_no_step_swallows_a_failure(self):
        self.assertNotRegex(WORKFLOW, r"\|\|\s*(true|:)")
        self.assertNotIn("if: failure()", WORKFLOW)

    def test_the_workflow_keeps_least_privilege_and_no_secret(self):
        self.assertRegex(WORKFLOW, r"permissions:\s*\n\s+contents:\s*read")
        self.assertNotIn("secrets.", WORKFLOW)
        self.assertNotIn("pull_request_target", WORKFLOW)

    def test_third_party_actions_are_official_ones_only(self):
        for proprietaire in re.findall(r"uses:\s*([\w.-]+)/", WORKFLOW):
            self.assertEqual(proprietaire, "actions")


if __name__ == "__main__":
    unittest.main()
