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
        (Path(tmp) / nom).parent.mkdir(parents=True, exist_ok=True)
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


class DetectionDesAffectationsTests(unittest.TestCase):
    """Valeurs tirées au hasard à l'exécution (jamais en dur) ; aucune valeur ne doit apparaître dans la sortie."""

    def lancer(self, fichiers, fichiers_binaires=None):
        with tempfile.TemporaryDirectory() as tmp:
            depot_temporaire(tmp, fichiers)
            for nom, octets in (fichiers_binaires or {}).items():
                (Path(tmp) / nom).write_bytes(octets)
            subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)  # noqa: S603, S607 - commande fixe
            return subprocess.run([sys.executable, str(ROOT / "scripts" / "analyse_secrets.py"), tmp], capture_output=True, text=True)  # noqa: S603

    def trouver(self, nom_fichier, gabarit, longueur=24):
        valeur = secrets.token_urlsafe(longueur)
        fait = self.lancer({nom_fichier: gabarit.format(v=valeur)})
        self.assertEqual(fait.returncode, 1, f"{nom_fichier} : {gabarit.split('{')[0]}… non détecté")
        self.assertIn(f"{nom_fichier}:1", fait.stdout)
        self.assertNotIn(valeur, fait.stdout + fait.stderr)

    def test_names_that_contain_a_secret_word_after_a_prefix_are_found(self):
        for gabarit in ('DJANGO_SECRET_KEY = "{v}"\n', 'POSTGRES_PASSWORD="{v}"\n', "API_TOKEN = '{v}'\n", 'AWS_SECRET_ACCESS_KEY = "{v}"\n'):
            with self.subTest(gabarit=gabarit.split("{")[0]):
                self.trouver("conf.py", gabarit)

    def test_unquoted_values_in_yaml_and_env_files_are_found(self):
        self.trouver("compose.yml", "PASSWORD: {v}\n")
        self.trouver("prod.env", "DB_PASSWORD={v}\n")

    def test_short_secrets_and_special_characters_are_found(self):
        valeur = "A!" + secrets.token_hex(2) + "#$@" + secrets.token_hex(1)
        fait = self.lancer({"x.py": f'password = "{valeur}"\n'})
        self.assertEqual(fait.returncode, 1)
        self.assertNotIn(valeur, fait.stdout + fait.stderr)

    def test_references_to_variables_the_environment_and_templates_are_not_findings(self):
        fait = self.lancer({
            "a.py": 'mot_de_passe = autre_variable_longue\nPASSWORD = os.environ["DB_PASSWORD"]\njeton = request.POST["jeton_secret"]\n',
            "b.yml": "PASSWORD: ${DB_PASSWORD}\nSECRET: {{ secret }}\nTOKEN: <à renseigner>\n",
            "c.md": "le jeton : valeurlongue dans la prose\n"})
        self.assertEqual(fait.returncode, 0, fait.stdout)

    def test_the_decoy_filter_applies_to_the_value_with_whole_words_only(self):
        valeur = secrets.token_urlsafe(20)
        ligne_attestation = f'password = "{valeur}"  # attestation de test\n'  # « test » dans le commentaire, pas dans la valeur
        self.assertEqual(self.lancer({"a.py": ligne_attestation}).returncode, 1)
        self.assertEqual(self.lancer({"b.py": f'password = "{valeur}attestation"\n'}).returncode, 1)  # « test » n'est pas un mot de cette valeur
        self.assertEqual(self.lancer({"c.py": 'password = "motdepasse-exemple"\n'}).returncode, 0)
        self.assertEqual(self.lancer({"d.py": 'password = "changeme-' + 'valeur"\n'}).returncode, 0)

    def test_files_that_are_not_utf8_are_still_analysed(self):
        valeur = secrets.token_urlsafe(24)
        fait = self.lancer({}, {"latin.py": b"# caf\xe9\nSECRET_KEY = \"" + valeur.encode() + b"\"\n"})
        self.assertEqual(fait.returncode, 1)
        self.assertIn("latin.py:2", fait.stdout)

    def test_large_files_are_analysed_and_unanalysed_files_are_listed(self):
        valeur = secrets.token_urlsafe(24)
        gros = b"x = 1\n" * 200000 + f'API_TOKEN = "{valeur}"\n'.encode()  # plus d'1 Mo
        fait = self.lancer({}, {"gros.py": gros, "image.png": b"\x89PNG"})
        self.assertEqual(fait.returncode, 1)
        self.assertIn("gros.py", fait.stdout)
        self.assertIn("NON ANALYSÉ : image.png (binaire)", fait.stdout)

    def test_a_tracked_file_that_cannot_be_read_is_never_reported_as_a_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            depot_temporaire(tmp, {"ok.py": "x = 1\n"})
            os.symlink(Path(tmp) / "inexistant", Path(tmp) / "lien.py")
            subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)  # noqa: S603, S607 - commande fixe
            fait = subprocess.run([sys.executable, str(ROOT / "scripts" / "analyse_secrets.py"), tmp], capture_output=True, text=True)  # noqa: S603
        self.assertEqual(fait.returncode, 2)
        self.assertIn("ILLISIBLE : lien.py", fait.stderr)

    def test_test_files_are_scanned_and_only_the_fingerprints_of_known_decoys_are_allowed(self):
        valeur = secrets.token_urlsafe(20)
        self.assertEqual(self.lancer({"tests/test_x.py": f'client.login(password="{valeur}")\n'}).returncode, 1)
        import hashlib
        empreinte = hashlib.sha256(valeur.encode()).hexdigest()
        fait = self.lancer({"tests/test_x.py": f'client.login(password="{valeur}")\n', "scripts/secrets_factices.txt": f"{empreinte}  # compte de test fictif\n"})
        self.assertEqual(fait.returncode, 0, fait.stdout)
        self.assertNotIn(valeur, fait.stdout)

    def test_additional_credential_formats_are_found_without_printing_them(self):
        alnum = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
        alea = lambda n, alphabet=alnum: "".join(secrets.choice(alphabet) for _ in range(n))  # noqa: E731
        cas = {
            "google.py": "CLE = '" + "AI" + "za" + alea(35, alnum + "_-") + "'\n",
            "jwt.txt": "jeton " + "eyJ" + alea(20) + "." + "eyJ" + alea(20) + "." + alea(24) + "\n",
            "temp.py": "ACCES = '" + "AS" + "IA" + alea(16, alnum.upper()[:26] + "234567") + "'\n",
            "pat.py": "J = '" + "github" + "_pat_" + alea(40, alnum + "_") + "'\n",
            "lancer.sh": "export DB_PASSWORD=" + alea(14) + "\n",
        }
        for nom, contenu in cas.items():
            with self.subTest(fichier=nom):
                fait = self.lancer({nom: contenu})
                self.assertEqual(fait.returncode, 1, nom)
                self.assertIn(f"{nom}:1", fait.stdout)
                self.assertNotIn(contenu.split("'")[1] if "'" in contenu else contenu.strip().split("=")[-1], fait.stdout)

    def test_a_shell_export_of_a_variable_or_a_command_is_not_a_finding(self):
        fait = self.lancer({"ok.sh": 'export DB_PASSWORD="$(cat /run/secrets/db)"\nexport TOKEN_FILE=$HOME/jeton\nexport PASSWORD_MIN=12\n'})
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

    def test_once_the_hsts_decision_is_made_the_check_passes_with_no_tolerated_warning(self):
        """HSTS_DECIDE=true : la configuration de production porte un HSTS complet et plus aucun avertissement n'est toléré."""
        env = {"PATH": os.environ.get("PATH", ""), "HSTS_DECIDE": "true"}
        fait = subprocess.run([sys.executable, str(ROOT / "scripts" / "verifier_production.py")], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603
        self.assertEqual(fait.returncode, 0, fait.stdout + fait.stderr)
        self.assertNotIn("security.W004", fait.stdout)


class ScriptDeSecuriteTests(unittest.TestCase):
    def test_the_script_is_executable_valid_shell_and_runs_every_control(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        self.assertEqual(subprocess.run(["sh", "-n", str(SCRIPT)]).returncode, 0)  # noqa: S603, S607
        texte = SCRIPT.read_text(encoding="utf-8")
        for attendu in ("analyse_secrets.py", "verifier_production.py", "bandit", "semgrep", "pip_audit", "manage.py test", "tests.test_permissions_iam",
                        "tests.test_data_isolation", "tests.test_extranet_isolation", "tests.test_csrf", "tests.test_infra_securite"):
            self.assertIn(attendu, texte)
        self.assertNotRegex(texte, r"\|\|\s*true", "un contrôle de sécurité ne doit jamais être neutralisé")

    def test_the_secret_scanner_is_called_from_one_single_replaceable_function(self):
        """Une seule ligne appelle le scanner : la remplacer par `python scripts/balayage_secrets.py --tree` (autre branche) suffit."""
        texte = SCRIPT.read_text(encoding="utf-8")
        self.assertRegex(texte, r"(?m)^analyser_secrets\(\) \{\n[^\n]*\n\}$")
        self.assertEqual(len(re.findall(r"analyse_secrets\.py", re.sub(r"(?m)^\s*#.*$", "", texte))), 1)
        self.assertRegex(texte, r"(?m)^analyser_secrets$")
        self.assertIn("balayage_secrets.py --tree", texte)
        self.assertIn("balayage_secrets.py --tree", (ROOT / "docs" / "ops" / "FUSION_SECURITE_INFRA.md").read_text(encoding="utf-8"))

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
