"""R4.4 : sauvegarde et restauration TESTÉE (une sauvegarde jamais restaurée n'est pas une sauvegarde)."""
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
CHECKSUMS = SCRIPTS / "checksums.py"
WITH_ENV = SCRIPTS / "with_pg_env.py"
SH_SCRIPTS = ("backup.sh", "restore.sh", "restore_drill.sh")


def run(args, env_extra=None, cwd=ROOT):
    env = {"PATH": os.environ.get("PATH", ""), **(env_extra or {})}
    return subprocess.run(args, env=env, cwd=cwd, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell


class ChecksumTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="abad-sums-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        (self.dir / "base.dump").write_bytes(b"contenu de la base")
        (self.dir / "fichiers.tar.gz").write_bytes(b"contenu des fichiers")

    def write(self):
        return run([sys.executable, str(CHECKSUMS), "write", str(self.dir)])

    def verify(self):
        return run([sys.executable, str(CHECKSUMS), "verify", str(self.dir)])

    def test_a_untouched_backup_verifies(self):
        self.assertEqual(self.write().returncode, 0)
        self.assertEqual(self.verify().returncode, 0)
        self.assertTrue((self.dir / "SHA256SUMS").is_file())

    def test_a_modified_file_is_detected_and_named(self):
        self.write()
        (self.dir / "base.dump").write_bytes(b"contenu altere")
        done = self.verify()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("base.dump", done.stdout + done.stderr)

    def test_a_missing_file_is_detected(self):
        self.write()
        (self.dir / "fichiers.tar.gz").unlink()
        self.assertNotEqual(self.verify().returncode, 0)

    def test_an_unlisted_extra_file_is_refused(self):
        self.write()
        (self.dir / "intrus.sql").write_bytes(b"-- ajoute apres coup")
        self.assertNotEqual(self.verify().returncode, 0)

    def test_without_a_checksum_file_nothing_is_trusted(self):
        self.assertNotEqual(self.verify().returncode, 0)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root lit tout : le cas ne peut pas être produit")
    def test_an_unreadable_file_is_reported_cleanly_not_with_a_traceback(self):
        self.write()
        locked = self.dir / "base.dump"
        locked.chmod(0o000)
        self.addCleanup(locked.chmod, 0o600)
        done = self.verify()
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("ILLISIBLE", done.stderr)
        self.assertIn("base.dump", done.stderr)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root lit tout : le cas ne peut pas être produit")
    def test_signing_with_an_unreadable_file_fails_cleanly_and_writes_no_checksum_file(self):
        locked = self.dir / "base.dump"
        locked.chmod(0o000)
        self.addCleanup(locked.chmod, 0o600)
        done = self.write()
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("ILLISIBLE", done.stderr)
        self.assertFalse((self.dir / "SHA256SUMS").exists(), "une signature partielle ne doit jamais exister")

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root lit tout : le cas ne peut pas être produit")
    def test_an_unreadable_checksum_file_is_reported_cleanly(self):
        self.write()
        sums = self.dir / "SHA256SUMS"
        sums.chmod(0o000)
        self.addCleanup(sums.chmod, 0o600)
        done = self.verify()
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("ILLISIBLE", done.stderr)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root lit tout : le cas ne peut pas être produit")
    def test_an_inaccessible_folder_is_reported_cleanly(self):
        self.write()
        self.dir.chmod(0o000)
        self.addCleanup(self.dir.chmod, 0o700)
        for action in ("write", "verify"):
            with self.subTest(action=action):
                done = run([sys.executable, str(CHECKSUMS), action, str(self.dir)])
                self.assertNotEqual(done.returncode, 0)
                self.assertNotIn("Traceback", done.stderr)

    def test_a_listed_name_with_a_path_separator_is_refused(self):
        self.write()
        (self.dir / "SHA256SUMS").write_text("0" * 64 + "  ../ailleurs.txt\n", encoding="utf-8")
        done = self.verify()
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("NOM INVALIDE", done.stderr)

    def test_the_checksum_file_itself_is_not_listed_in_itself(self):
        self.write()
        listed = [line.split("  ", 1)[1] for line in (self.dir / "SHA256SUMS").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(sorted(listed), ["base.dump", "fichiers.tar.gz"])


class ConnectionLauncherTests(unittest.TestCase):
    URL = "postgresql://agence:pa%40ss%2Fword@db.interne:6543/abad?sslmode=require"

    def launch(self, *command, env=None):
        return run([sys.executable, str(WITH_ENV), "--", *command], env_extra=env)

    def test_the_connection_goes_into_the_environment_not_the_command_line(self):
        done = self.launch("sh", "-c",
                           'printf "%s|%s|%s|%s|%s" "$PGHOST" "$PGPORT" "$PGUSER" "$PGDATABASE" "$PGSSLMODE"; '
                           'test "$PGPASSWORD" = "pa@ss/word" || exit 9',
                           env={"DJANGO_DATABASE_URL": self.URL})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, "db.interne|6543|agence|abad|require")

    def test_another_variable_can_be_used_for_the_restore_target(self):
        done = self.launch("sh", "-c", 'printf "%s" "$PGDATABASE"',
                           env={"DJANGO_DATABASE_URL": self.URL, "RESTORE_DATABASE_URL": "postgresql://u:p@h/cible"})
        self.assertEqual(done.stdout, "abad")  # par défaut, DJANGO_DATABASE_URL
        done = run([sys.executable, str(WITH_ENV), "--url-var", "RESTORE_DATABASE_URL", "--", "sh", "-c", 'printf "%s" "$PGDATABASE"'],
                   env_extra={"DJANGO_DATABASE_URL": self.URL, "RESTORE_DATABASE_URL": "postgresql://u:p@h/cible"})
        self.assertEqual(done.stdout, "cible")

    def test_a_non_postgres_or_missing_url_is_refused_without_echoing_the_password(self):
        secret = "motdepasse-" + secrets.token_hex(6)
        for env in ({"DJANGO_DATABASE_URL": f"mysql://u:{secret}@h/n"}, {"DJANGO_DATABASE_URL": f"sqlite:///{secret}.db"}, {}):
            with self.subTest(env=list(env)):
                done = self.launch("true", env=env)
                # Code 2 et message clair : un plantage non géré donnerait aussi un code non nul, mais avec une trace.
                self.assertEqual(done.returncode, 2, done.stderr[-200:])
                self.assertNotIn("Traceback", done.stderr)
                self.assertIn("DJANGO_DATABASE_URL", done.stderr)
                self.assertNotIn(secret, done.stdout + done.stderr)

    def test_an_unknown_command_is_reported_cleanly_with_exit_127(self):
        done = self.launch("commande-qui-n-existe-pas-abad", env={"DJANGO_DATABASE_URL": self.URL})
        self.assertEqual(done.returncode, 127)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("introuvable", done.stderr)
        self.assertNotIn("pa@ss", done.stdout + done.stderr)

    def test_a_command_that_cannot_be_executed_is_reported_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            not_executable = Path(tmp) / "pas-executable"
            not_executable.write_text("#!/bin/sh\n", encoding="utf-8")
            not_executable.chmod(0o600)
            done = self.launch(str(not_executable), env={"DJANGO_DATABASE_URL": self.URL})
        self.assertEqual(done.returncode, 126)
        self.assertNotIn("Traceback", done.stderr)
        self.assertNotIn("pa@ss", done.stdout + done.stderr)

    def test_the_launcher_never_prints_the_password(self):
        done = self.launch("true", env={"DJANGO_DATABASE_URL": self.URL})
        self.assertNotIn("pa@ss", done.stdout + done.stderr)


class ScriptGuardTests(unittest.TestCase):
    def test_scripts_exist_are_executable_and_valid_shell(self):
        for name in SH_SCRIPTS:
            path = SCRIPTS / name
            with self.subTest(script=name):
                self.assertTrue(path.is_file(), f"scripts/{name} manquant")
                self.assertTrue(os.access(path, os.X_OK), f"scripts/{name} n'est pas exécutable")
                self.assertEqual(run(["sh", "-n", str(path)]).returncode, 0)

    def test_the_backup_is_private_by_default_and_never_puts_the_password_on_a_command_line(self):
        text = (SCRIPTS / "backup.sh").read_text(encoding="utf-8")
        self.assertIn("umask 077", text)
        self.assertIn("with_pg_env.py", text)
        for script in SH_SCRIPTS:
            body = (SCRIPTS / script).read_text(encoding="utf-8")
            self.assertNotRegex(body, r'pg_(dump|restore)[^\n]*\$\{?(DJANGO|RESTORE)_DATABASE_URL', f"{script} : URL en argument")
            self.assertNotIn("PGPASSWORD=", body, f"{script} : mot de passe en clair")

    def test_the_restore_refuses_to_overwrite_and_verifies_integrity_first(self):
        text = (SCRIPTS / "restore.sh").read_text(encoding="utf-8")
        self.assertIn("checksums.py", text)
        self.assertIn("verify", text)
        self.assertRegex(text, r"(?i)vide|empty")


class DrillRobustnessTests(unittest.TestCase):
    def test_missing_client_tools_give_a_clear_message_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as empty_path:
            done = run([sys.executable, str(SCRIPTS / "restore_drill.py")],
                       env_extra={"PATH": empty_path, "DJANGO_DATABASE_URL": "postgresql://u:p@localhost/x"})
        self.assertEqual(done.returncode, 2)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("pg_dump", done.stderr)
        self.assertNotIn(":p@", done.stdout + done.stderr)


@unittest.skipUnless(shutil.which("pg_dump") and shutil.which("psql"), "outils clients PostgreSQL requis")
class DrillUnreachableServerTests(unittest.TestCase):
    def test_an_unreachable_server_gives_a_clear_message_not_a_traceback(self):
        secret = "mdp-" + secrets.token_hex(6)
        done = run([sys.executable, str(SCRIPTS / "restore_drill.py")],
                   env_extra={"PATH": os.environ.get("PATH", ""), "DJANGO_DATABASE_URL": f"postgresql://u:{secret}@127.0.0.1:1/x"})
        self.assertEqual(done.returncode, 2, done.stderr[-300:])
        self.assertNotIn("Traceback", done.stderr)
        self.assertNotIn(secret, done.stdout + done.stderr)


def _postgres_available():
    url = os.environ.get("DJANGO_DATABASE_URL", "")
    return url.startswith(("postgres://", "postgresql://")) and all(shutil.which(t) for t in ("pg_dump", "pg_restore", "psql"))


@unittest.skipUnless(_postgres_available(), "exercice de restauration : PostgreSQL et ses outils clients requis")
class RestoreDrillTests(unittest.TestCase):
    """Sauvegarde réelle, restauration dans une base neuve, puis comparaison : c'est le test qui compte."""

    def test_the_restored_database_is_identical_and_still_protected(self):
        done = run(["sh", str(SCRIPTS / "restore_drill.sh")],
                   env_extra={**os.environ, "PYTHON": sys.executable, "DJANGO_DEBUG": "true"})
        output = done.stdout + done.stderr
        if done.returncode == 77:
            self.skipTest("outils clients PostgreSQL plus anciens que le serveur : " + output[-200:])
        self.assertEqual(done.returncode, 0, output[-2500:])
        for check in ("effectifs identiques", "déclencheurs d'ajout seul restaurés", "migrations à jour",
                      "fichier restauré identique", "sauvegarde altérée refusée", "base non vide refusée",
                      "RESTAURATION VÉRIFIÉE"):
            self.assertIn(check, output, f"vérification absente : {check}")
        self.assertNotIn("ÉCHEC", output)


class DrillHelpersTests(unittest.TestCase):
    """Fonctions pures de scripts/restore_drill.py (chargé par chemin : `scripts` n'est pas un paquet)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("restore_drill", SCRIPTS / "restore_drill.py")
        cls.drill = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.drill)

    # -- main() : les deux gestionnaires d'erreur de l'exercice, sans PostgreSQL (tout est simulé) -----------------------------
    URL = "postgresql://utilisateur:mdp-fictif@127.0.0.1:1/postgres"

    def lancer(self, **patches):
        import contextlib
        import io
        import unittest.mock as mock
        from types import SimpleNamespace
        self.drill.failures.clear()
        self.addCleanup(self.drill.failures.clear)
        sortie, erreur = io.StringIO(), io.StringIO()
        outil = SimpleNamespace(stdout="pg_dump (PostgreSQL) 16.4")
        with mock.patch.dict(os.environ, {"DJANGO_DATABASE_URL": self.URL}), \
                mock.patch.object(self.drill.subprocess, "run", return_value=outil), \
                mock.patch.object(self.drill, "query", **patches.get("query", {"return_value": "160000"})), \
                mock.patch.object(self.drill, "pg", **patches.get("pg", {"return_value": SimpleNamespace(returncode=0, stdout="", stderr="")})), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = self.drill.main()
        return code, sortie.getvalue(), erreur.getvalue()

    def test_an_unreachable_server_is_explained_without_the_password_and_exits_with_2(self):
        for nom, patch in (("la requête échoue", {"side_effect": RuntimeError("psql a échoué : connexion refusée")}),
                           ("la réponse n'est pas un nombre", {"return_value": "pas-un-nombre"})):
            with self.subTest(cas=nom):
                code, sortie, erreur = self.lancer(query=patch)
                self.assertEqual(code, 2)
                self.assertIn("Impossible d'interroger le serveur PostgreSQL", erreur)
                self.assertNotIn("mdp-fictif", sortie + erreur)

    def test_a_step_that_fails_midway_is_reported_cleans_up_and_exits_with_1(self):
        for nom, erreur_simulee in (("RuntimeError", RuntimeError("psql a échoué : disque plein")), ("OSError", OSError("disque plein"))):
            with self.subTest(erreur=nom):
                code, sortie, erreur = self.lancer(pg={"side_effect": erreur_simulee})
                self.assertEqual(code, 1)
                self.assertIn("ÉCHEC", sortie)
                self.assertIn("disque plein", sortie)
                self.assertEqual(len(self.drill.failures), 1)
                self.assertNotIn("mdp-fictif", sortie + erreur)
                self.assertFalse([d for d in Path(tempfile.gettempdir()).glob("abad-drill-*")], "le dossier de travail doit être supprimé")

    # -- chaque sous-processus de main() échoue avec une erreur d'entrée-sortie : jamais une trace, jamais le mot de passe ----------
    POSITIONS = {1: "pg_dump --version", 2: "interrogation du serveur", 3: "CREATE DATABASE", 6: "migration (manage)",
                 7: "jeu d'exemple (manage)", 8: "sauvegarde (script)"}

    def lancer_main_avec_echec_au_sous_processus(self, position, erreur):
        import contextlib
        import io
        import unittest.mock as mock
        from types import SimpleNamespace
        appels = []

        def faux(commande, *args, **kwargs):
            appels.append(commande)
            if len(appels) == position:
                raise erreur
            return SimpleNamespace(returncode=0, stdout="pg_dump (PostgreSQL) 16.4" if len(appels) == 1 else "160000", stderr="")

        self.drill.failures.clear()
        self.addCleanup(self.drill.failures.clear)
        sortie, flux_erreur = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"DJANGO_DATABASE_URL": self.URL}), mock.patch.object(self.drill.subprocess, "run", side_effect=faux), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(flux_erreur):
            code = self.drill.main()
        return code, sortie.getvalue(), flux_erreur.getvalue(), len(appels)

    def test_a_failure_to_launch_any_of_the_first_listed_subprocesses_ends_cleanly_without_a_traceback_or_the_password(self):
        erreurs = (FileNotFoundError(2, "No such file or directory", "/var/interne/outil"),
                   PermissionError(13, "Permission denied", "/var/interne/outil"),
                   subprocess.TimeoutExpired(["/var/interne/outil"], 5))
        for position, nom in self.POSITIONS.items():
            for erreur in erreurs:
                with self.subTest(sous_processus=nom, erreur=type(erreur).__name__):
                    code, sortie, flux_erreur, appels = self.lancer_main_avec_echec_au_sous_processus(position, erreur)   # une exception ici = test en échec
                    self.assertEqual(appels, position, "le sous-processus visé n'a pas été atteint")
                    self.assertEqual(code, 2 if position <= 2 else 1)
                    self.assertTrue((sortie + flux_erreur).strip(), "le script doit expliquer ce qui s'est passé")
                    self.assertNotIn("mdp-fictif", sortie + flux_erreur)
                    self.assertNotIn("Traceback", sortie + flux_erreur)

    def lancer_main_avec(self, faux_run, **autres_patchs):
        """Lance main() avec un `subprocess.run` simulé ; renvoie (code, sortie, erreur, noms des commandes appelées)."""
        import contextlib
        import io
        import unittest.mock as mock
        appels = []

        def run(commande, *args, **kwargs):
            appels.append(commande)
            return faux_run(len(appels), commande)

        self.drill.failures.clear()
        self.addCleanup(self.drill.failures.clear)
        sortie, flux_erreur = io.StringIO(), io.StringIO()
        patchs = [mock.patch.dict(os.environ, {"DJANGO_DATABASE_URL": self.URL}), mock.patch.object(self.drill.subprocess, "run", side_effect=run)]
        patchs += [mock.patch.object(self.drill.tempfile, nom, side_effect=erreur) for nom, erreur in autres_patchs.items()]
        with contextlib.ExitStack() as pile:
            for patch in patchs:
                pile.enter_context(patch)
            pile.enter_context(contextlib.redirect_stdout(sortie))
            pile.enter_context(contextlib.redirect_stderr(flux_erreur))
            code = self.drill.main()
        return code, sortie.getvalue(), flux_erreur.getvalue(), appels

    @staticmethod
    def reponse(stdout="", returncode=0):
        from types import SimpleNamespace
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")

    def test_a_temporary_folder_that_cannot_be_created_ends_cleanly_before_any_database_is_created(self):
        def faux(numero, commande):
            return self.reponse("pg_dump (PostgreSQL) 16.4" if numero == 1 else "160000")
        code, sortie, erreur, appels = self.lancer_main_avec(faux, mkdtemp=PermissionError(13, "Permission denied", "/var/interne/tmp"))
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", sortie + erreur)
        self.assertNotIn("/var/interne", sortie + erreur)
        self.assertIn("dossier temporaire", sortie + erreur)
        self.assertEqual(len(appels), 2, "aucune base ne doit être créée avant d'avoir un dossier de travail")

    def test_a_backup_that_prints_nothing_is_reported_not_crashed_on(self):
        def faux(numero, commande):
            if numero == 1:
                return self.reponse("pg_dump (PostgreSQL) 16.4")
            if "backup.sh" in " ".join(map(str, commande)):
                return self.reponse(stdout="")          # sortie 0 mais aucun chemin de sauvegarde
            return self.reponse("160000")
        code, sortie, erreur, _ = self.lancer_main_avec(faux)
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", sortie + erreur)
        self.assertNotIn("IndexError", sortie + erreur)
        self.assertIn("aucun chemin", sortie + erreur)

    def test_a_timeout_message_is_clear_names_no_command_and_leaks_no_password(self):
        code, sortie, erreur, _ = self.lancer_main_avec_echec_au_sous_processus(2, subprocess.TimeoutExpired(["psql", "--secret"], 5))[:4]
        self.assertEqual(code, 2)
        self.assertIn("délai", (sortie + erreur).lower())
        self.assertNotIn("--secret", sortie + erreur)
        self.assertNotIn("mdp-fictif", sortie + erreur)

    def test_a_missing_client_tool_and_an_unreachable_server_are_not_confused(self):
        absent = FileNotFoundError(2, "No such file or directory", "pg_dump")
        _, _, erreur_outil, _ = self.lancer_main_avec_echec_au_sous_processus(1, absent)
        self.assertIn("pg_dump est introuvable", erreur_outil)
        _, _, erreur_serveur, _ = self.lancer_main_avec_echec_au_sous_processus(2, absent)
        self.assertIn("Impossible d'interroger le serveur PostgreSQL", erreur_serveur)
        self.assertNotIn("pg_dump est introuvable", erreur_serveur)

    def test_the_hash_of_a_missing_file_is_none_not_an_exception(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(self.drill.sha(Path(folder) / "absent.bin"))
            present = Path(folder) / "present.bin"
            present.write_bytes(b"contenu")
            self.assertEqual(len(self.drill.sha(present)), 64)

    def test_identifiers_are_quoted_and_embedded_quotes_doubled(self):
        quote = self.drill.quote_identifier
        self.assertEqual(quote("auth_user"), '"auth_user"')
        self.assertEqual(quote('a"b'), '"a""b"')
        self.assertEqual(quote('x"; SELECT 1; --'), '"x""; SELECT 1; --"')

