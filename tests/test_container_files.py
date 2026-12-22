"""R4.2 : contrôles statiques du conteneur (valables même sans démon Docker)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCKERFILE = ROOT / "Dockerfile"
DOCKERIGNORE = ROOT / ".dockerignore"


class DockerfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = DOCKERFILE.read_text(encoding="utf-8") if DOCKERFILE.is_file() else ""
        cls.lines = [l.strip() for l in cls.text.splitlines() if l.strip() and not l.strip().startswith("#")]

    def test_it_exists(self):
        self.assertTrue(DOCKERFILE.is_file(), "Dockerfile manquant")

    def test_the_base_image_is_pinned_to_a_version_never_latest(self):
        froms = [l for l in self.lines if l.upper().startswith("FROM ")]
        self.assertTrue(froms)
        for line in froms:
            image = line.split()[1]
            self.assertRegex(image, r":\d+\.\d+", f"image non épinglée : {image}")
            self.assertNotIn("latest", image)

    def test_it_runs_as_a_non_root_user(self):
        users = [l.split()[1] for l in self.lines if l.upper().startswith("USER ")]
        self.assertTrue(users, "aucune instruction USER")
        self.assertNotIn(users[-1], ("root", "0"))

    def test_no_secret_is_baked_into_the_image(self):
        for line in self.lines:
            if line.upper().startswith(("ENV ", "ARG ")):
                self.assertNotRegex(line, r"(?i)(secret|password|passwd|token|key)\s*=\s*\S+", f"secret possible : {line}")
        self.assertNotIn("DJANGO_SECRET_KEY=", self.text)

    def test_it_serves_with_gunicorn_checks_health_and_collects_static_files(self):
        self.assertIn("gunicorn", self.text)
        self.assertTrue(any(l.upper().startswith("HEALTHCHECK") for l in self.lines))
        self.assertIn("collectstatic", self.text)

    def test_migrations_are_not_run_at_startup(self):
        """Plusieurs instances qui migrent en même temps se marchent dessus ; et le rôle d'exécution ne migre pas."""
        cmd = " ".join(l for l in self.lines if l.upper().startswith(("CMD", "ENTRYPOINT")))
        self.assertNotIn("migrate", cmd)

    def test_dependencies_are_installed_from_the_locked_requirements(self):
        self.assertRegex(self.text, r"pip install[^\n]*-r\s+requirements\.txt")

    def test_data_folders_are_volumes_outside_the_application_folder(self):
        self.assertRegex(self.text, r"DJANGO_MEDIA_ROOT=/data/")
        self.assertRegex(self.text, r"DJANGO_PRIVATE_MEDIA_ROOT=/data/")


class DockerignoreTests(unittest.TestCase):
    def test_sensitive_and_useless_files_stay_out_of_the_build_context(self):
        self.assertTrue(DOCKERIGNORE.is_file(), ".dockerignore manquant")
        entries = {l.strip().rstrip("/") for l in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
                   if l.strip() and not l.startswith("#")}
        for required in (".git", ".env", "db.sqlite3", "media", "private_media", "tests", "docs", ".github", ".cto-toolkit"):
            self.assertIn(required, entries, f"{required} doit être exclu du contexte de construction")

    def test_an_environment_file_in_a_subfolder_stays_out_of_the_build_context(self):
        # SEC-01 : `.env` seul ne vise que la racine du contexte ; le fichier de déploiement
        # `deploy/local/.env` (clé secrète, mots de passe) serait copié par `COPY . .`.
        entries = {l.strip() for l in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
                   if l.strip() and not l.startswith("#")}
        self.assertIn("**/.env", entries)
        self.assertIn("**/.env.*", entries)
