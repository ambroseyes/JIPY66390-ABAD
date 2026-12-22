"""scripts/migrations_postgresql.sh supprime son dossier de travail à la sortie : il doit refuser tout dossier existant non vide."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "migrations_postgresql.sh"


class WorkDirectoryGuardTests(unittest.TestCase):
    def run_script(self, directory):
        env = {"PATH": os.environ.get("PATH", ""), "MIGRATIONS_PG_DIR": str(directory)}
        return subprocess.run(["sh", str(SCRIPT)], env=env, capture_output=True, text=True)  # noqa: S603, S607 - script du dépôt, dossier jetable

    def test_a_non_empty_directory_is_refused_and_left_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            precious = Path(tmp) / "precieux.txt"
            precious.write_text("à conserver", encoding="utf-8")
            done = self.run_script(tmp)
            self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
            self.assertEqual(precious.read_text(encoding="utf-8"), "à conserver")

    def test_an_existing_file_is_refused_and_left_untouched(self):
        with tempfile.NamedTemporaryFile() as handle:
            done = self.run_script(handle.name)
            self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
            self.assertTrue(Path(handle.name).exists())
