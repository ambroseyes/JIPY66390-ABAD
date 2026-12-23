"""SEC-03/SEC-17 : le balayage de secrets trouve les secrets (arbre, diff, historique, fichiers supprimés) sans jamais écrire une valeur.

Tous les secrets de ces tests sont fabriqués à l'exécution dans un dépôt Git jetable : aucun secret littéral dans le dépôt.
"""
import hashlib
import secrets
import string
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "balayage_secrets.py"


def empreinte(valeur):
    return hashlib.sha256(valeur.encode()).hexdigest()[:8]


def cle_aws():
    return "AKIA" + "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(16))


def cle_django():
    return "".join(secrets.choice(string.ascii_letters + string.digits + "!@#$%^&*") for _ in range(60))


class DepotJetable:
    def __init__(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.chemin = Path(self.dossier.name)
        self.git("init", "-q")

    def git(self, *args):
        env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@exemple.test",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@exemple.test", "HOME": self.dossier.name}
        return subprocess.run(["git", *args], cwd=self.chemin, env=env, capture_output=True, text=True, check=True)  # noqa: S603, S607 - arguments internes

    def ecrire(self, nom, texte):
        fichier = self.chemin / nom
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text(texte)
        self.git("add", nom)

    def valider(self, message="m"):
        self.git("commit", "-q", "-m", message)

    def balayer(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "--depot", str(self.chemin), *args], capture_output=True, text=True)  # noqa: S603 - arguments internes


class BalayageTests(unittest.TestCase):
    def setUp(self):
        self.depot = DepotJetable()
        self.addCleanup(self.depot.dossier.cleanup)

    def verifier_sans_valeur(self, resultat, *valeurs):
        for valeur in valeurs:
            self.assertNotIn(valeur, resultat.stdout + resultat.stderr, "le rapport ne doit jamais contenir la valeur")

    def test_a_staged_aws_key_blocks_the_commit_and_is_reported_by_fingerprint_only(self):
        cle = cle_aws()
        self.depot.ecrire("service.py", f'CLE = "{cle}"\n')
        resultat = self.depot.balayer("--diff")
        self.assertEqual(resultat.returncode, 1, resultat.stderr)
        self.assertIn(empreinte(cle), resultat.stdout)
        self.assertIn("service.py:1", resultat.stdout)
        self.verifier_sans_valeur(resultat, cle)

    def test_a_literal_django_secret_key_and_a_password_in_a_url_are_found(self):
        cle, mdp = cle_django(), secrets.token_urlsafe(18)
        self.depot.ecrire("reglages.py", f"SECRET_KEY = '{cle}'\nBASE = 'postgresql://abad:{mdp}@db.interne:5432/abad'\n")
        resultat = self.depot.balayer("--diff")
        self.assertEqual(resultat.returncode, 1)
        self.assertIn(empreinte(cle), resultat.stdout)
        self.assertIn(empreinte(mdp), resultat.stdout)
        self.verifier_sans_valeur(resultat, cle, mdp)

    def test_a_private_key_block_is_found(self):
        self.depot.ecrire("cle.txt", "-----BEGIN " + "RSA PRIVATE KEY-----\n" + secrets.token_urlsafe(40) + "\n")
        self.assertEqual(self.depot.balayer("--diff").returncode, 1)

    def test_clean_changes_and_placeholders_pass(self):
        self.depot.ecrire("a.py", "import os\nSECRET_KEY = os.environ['DJANGO_SECRET_KEY']\n")
        self.depot.ecrire(".env.example", "DJANGO_SECRET_KEY=\nEMAIL_HOST_PASSWORD=CHANGER-cette-valeur-ici\nDB=postgresql://u:${MOTDEPASSE}@h/b\n")
        resultat = self.depot.balayer("--diff")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    def test_a_real_env_file_is_a_finding_even_without_recognised_pattern(self):
        self.depot.ecrire(".env", "RIEN=1\n")
        self.assertEqual(self.depot.balayer("--diff").returncode, 1)

    def test_a_secret_removed_in_a_later_commit_is_still_found_in_history(self):
        cle = cle_aws()
        self.depot.ecrire("service.py", f'CLE = "{cle}"\n')
        self.depot.valider("ajoute")
        self.depot.ecrire("service.py", "CLE = None\n")
        self.depot.valider("retire")
        self.assertEqual(self.depot.balayer("--tree").returncode, 0, "l'arbre est propre")
        historique = self.depot.balayer("--history")
        self.assertEqual(historique.returncode, 1)
        self.assertIn(empreinte(cle), historique.stdout)
        self.verifier_sans_valeur(historique, cle)

    def test_a_deleted_database_file_and_a_secret_on_another_branch_are_found_in_history(self):
        self.depot.ecrire("lisez.txt", "x\n")
        self.depot.valider("racine")
        self.depot.git("checkout", "-q", "-b", "autre")
        self.depot.ecrire("donnees/db.sqlite3", "SQLite format 3\n")
        cle = cle_django()
        self.depot.ecrire("reglages.py", f"SECRET_KEY = '{cle}'\n")
        self.depot.valider("ajoute")
        self.depot.git("rm", "-q", "-r", "donnees")
        self.depot.valider("supprime la base")
        self.depot.git("checkout", "-q", "-")
        sortie = self.depot.balayer("--history").stdout
        self.assertIn("db.sqlite3", sortie)
        self.assertIn(empreinte(cle), sortie)

    def test_a_secret_in_the_root_commit_is_found(self):
        cle = cle_aws()
        self.depot.ecrire("premier.py", f'K = "{cle}"\n')
        self.depot.valider("racine")
        self.assertIn(empreinte(cle), self.depot.balayer("--history").stdout)

    def test_the_diff_against_a_base_only_reports_added_lines(self):
        ancien = cle_aws()
        self.depot.ecrire("ancien.py", f'K = "{ancien}"\n')
        self.depot.valider("ancien")
        self.depot.git("branch", "base")
        self.depot.ecrire("neuf.py", "x = 1\n")
        self.depot.valider("neuf")
        self.assertEqual(self.depot.balayer("--diff", "base").returncode, 0)
        nouveau = cle_aws()
        self.depot.ecrire("neuf.py", f'K = "{nouveau}"\n')
        self.depot.valider("fuite")
        resultat = self.depot.balayer("--diff", "base")
        self.assertEqual(resultat.returncode, 1)
        self.assertIn(empreinte(nouveau), resultat.stdout)
        self.assertNotIn(empreinte(ancien), resultat.stdout)


class DepotCourantTests(unittest.TestCase):
    def test_the_current_working_tree_has_no_unreviewed_secret(self):
        """Contrôle réexécutable (CI) : échoue dès qu'un motif de secret apparaît dans un fichier suivi."""
        resultat = subprocess.run([sys.executable, "-I", str(SCRIPT), "--tree"], cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes
        self.assertEqual(resultat.returncode, 0, "secret probable dans l'arbre :\n" + resultat.stdout)


class FauxNegatifsTests(unittest.TestCase):
    """Régression : une vraie clé aléatoire contenant « $b », « true » ou « test » était prise pour un remplissage et ignorée."""

    def test_a_random_key_containing_filler_like_fragments_is_still_found(self):
        depot = DepotJetable()
        self.addCleanup(depot.dossier.cleanup)
        cles = [cle_django()[:20] + fragment + cle_django()[:20] for fragment in ("$b", "true", "test", "none", "null")]
        depot.ecrire("reglages.py", "".join(f"SECRET_KEY = '{cle}'\n" for cle in cles))
        sortie = depot.balayer("--diff").stdout
        for cle in cles:
            self.assertIn(empreinte(cle), sortie)
