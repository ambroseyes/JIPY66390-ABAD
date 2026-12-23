"""SEC-03/SEC-17 : le balayage de secrets trouve les secrets (arbre, diff, historique, fichiers supprimés) sans jamais écrire une valeur.

Tous les secrets de ces tests sont fabriqués à l'exécution dans un dépôt Git jetable : aucun secret littéral dans le dépôt.
Les valeurs sont construites SANS caractère répété ni séparateur (échantillon de caractères distincts) : elles ne peuvent jamais
ressembler à une valeur factice (« test », « xxx »…), les tests sont donc déterministes.
"""
import hashlib
import os
import secrets
import shutil
import string
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "balayage_secrets.py"
HOOK = ROOT / ".githooks" / "pre-commit"
ALNUM = string.ascii_letters + string.digits
HASARD = secrets.SystemRandom()


def empreinte(valeur):
    return hashlib.sha256(valeur.encode()).hexdigest()[:12]


def mot(longueur, alphabet=ALNUM):
    """Valeur aléatoire à caractères tous distincts (longueur <= taille de l'alphabet)."""
    return "".join(HASARD.sample(alphabet, longueur))


def cle_aws():
    return "AKIA" + mot(16, string.ascii_uppercase + string.digits)


def cle_django():
    return mot(40) + mot(20)


class DepotJetable:
    def __init__(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.chemin = Path(self.dossier.name)
        self.git("init", "-q")

    def git(self, *args, env=None):
        base = {"PATH": os.environ.get("PATH", ""), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@exemple.test",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@exemple.test", "HOME": self.dossier.name}
        return subprocess.run(["git", *args], cwd=self.chemin, env={**base, **(env or {})}, capture_output=True, text=True, check=True)  # noqa: S603, S607 - arguments internes

    def ecrire(self, nom, texte):
        return self.ecrire_octets(nom, texte.encode("utf-8"))

    def ecrire_octets(self, nom, octets):
        fichier = self.chemin / nom
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(octets)
        self.git("add", nom)

    def valider(self, message="m"):
        self.git("commit", "-q", "-m", message)

    def balayer(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "--depot", str(self.chemin), *args], capture_output=True, text=True)  # noqa: S603 - arguments internes


class BalayageCase(unittest.TestCase):
    def setUp(self):
        self.depot = DepotJetable()
        self.addCleanup(self.depot.dossier.cleanup)

    def verifier_sans_valeur(self, resultat, *valeurs):
        for valeur in valeurs:
            self.assertNotIn(valeur, resultat.stdout + resultat.stderr, "le rapport ne doit jamais contenir la valeur")

    def verifier_trouve(self, nom, texte, valeur, mode="--diff"):
        """Écrit un fichier, balaie, exige code 1, l'emplacement et l'empreinte, jamais la valeur."""
        self.depot.ecrire(nom, texte)
        resultat = self.depot.balayer(mode)
        self.assertEqual(resultat.returncode, 1, f"{nom} : non détecté\n{resultat.stdout}{resultat.stderr}")
        self.assertIn(empreinte(valeur), resultat.stdout)
        self.verifier_sans_valeur(resultat, valeur)
        return resultat


class BalayageTests(BalayageCase):
    def test_a_staged_aws_key_blocks_the_commit_and_is_reported_by_fingerprint_only(self):
        cle = cle_aws()
        resultat = self.verifier_trouve("service.py", f'CLE = "{cle}"\n', cle)
        self.assertIn("service.py:1", resultat.stdout)

    def test_a_literal_django_secret_key_and_a_password_in_a_url_are_found(self):
        cle, mdp = cle_django(), mot(18)
        self.depot.ecrire("reglages.py", f"SECRET_KEY = '{cle}'\nBASE = 'postgresql://abad:{mdp}@db.interne:5432/abad'\n")
        resultat = self.depot.balayer("--diff")
        self.assertEqual(resultat.returncode, 1)
        self.assertIn(empreinte(cle), resultat.stdout)
        self.assertIn(empreinte(mdp), resultat.stdout)
        self.verifier_sans_valeur(resultat, cle, mdp)

    def test_a_private_key_block_is_found(self):
        self.depot.ecrire("cle.txt", "-----BEGIN " + "RSA PRIVATE KEY-----\n" + mot(40) + "\n")
        self.assertEqual(self.depot.balayer("--diff").returncode, 1)

    def test_the_fingerprint_of_a_private_key_depends_on_its_location_not_only_on_its_header(self):
        corps = "-----BEGIN " + "PRIVATE KEY-----\n" + mot(40) + "\n"
        self.depot.ecrire("a.pem.txt", corps)
        self.depot.ecrire("b/autre.txt", corps)
        lignes = [ligne for ligne in self.depot.balayer("--diff").stdout.splitlines() if "PEM" in ligne]
        empreintes = {ligne.split(" | ")[2] for ligne in lignes}
        self.assertEqual(len(lignes), 2)
        self.assertEqual(len(empreintes), 2, "deux clés à deux emplacements ne doivent pas partager une empreinte")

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


class LectureEtRapportTests(BalayageCase):
    """Un fichier mal lu ne doit jamais devenir un succès silencieux."""

    def test_files_that_are_not_utf8_are_still_analysed(self):
        valeur = mot(30)
        self.depot.ecrire_octets("latin.py", b"# caf\xe9\nSECRET_KEY = \"" + valeur.encode() + b"\"\n")
        resultat = self.depot.balayer("--tree")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn("latin.py:2", resultat.stdout)
        self.verifier_sans_valeur(resultat, valeur)

    def test_a_file_of_three_megabytes_is_analysed_and_one_over_five_is_listed_as_not_analysed(self):
        valeur = mot(30)
        self.depot.ecrire_octets("gros.py", b"x = 1\n" * 500_000 + f'API_TOKEN = "{valeur}"\n'.encode())
        self.depot.ecrire_octets("enorme.txt", b"a" * 5_100_000)
        resultat = self.depot.balayer("--tree")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn("gros.py:500001", resultat.stdout)
        self.assertIn("NON ANALYSÉ : enorme.txt (plus de 5 Mo)", resultat.stdout)

    def test_a_tracked_file_that_cannot_be_read_ends_with_code_2_never_0(self):
        self.depot.ecrire("ok.py", "x = 1\n")
        os.symlink(self.depot.chemin / "inexistant", self.depot.chemin / "lien.py")
        self.depot.git("add", "lien.py")
        resultat = self.depot.balayer("--tree")
        self.assertEqual(resultat.returncode, 2)
        self.assertIn("ILLISIBLE : lien.py", resultat.stderr)
        self.assertEqual(self.depot.balayer("--tree", "--rapport-seul").returncode, 2, "--rapport-seul ne masque jamais un fichier illisible")

    def test_files_that_are_not_read_are_listed(self):
        for nom in ("archive.zip", "dessin.svg", "app.js.map", "notice.pdf"):
            self.depot.ecrire_octets(nom, b"PK\x03\x04 " + mot(20).encode())
        for mode in ("--tree", "--diff"):
            with self.subTest(mode=mode):
                sortie = self.depot.balayer(mode).stdout
                for nom in ("archive.zip", "dessin.svg", "app.js.map", "notice.pdf"):
                    self.assertIn(f"NON ANALYSÉ : {nom} (binaire ou non texte)", sortie)

    def test_a_line_longer_than_two_thousand_characters_is_still_scanned(self):
        cle = cle_aws()
        ligne = "a" * 5000 + f' CLE = "{cle}" ' + "b" * 5000
        self.verifier_trouve("minifie.js", ligne + "\n", cle, "--tree")
        self.verifier_trouve("autre.js", ligne + "\n", cle, "--diff")

    def test_an_added_line_that_starts_with_two_plus_signs_is_content_not_a_header(self):
        valeur = mot(30)
        resultat = self.verifier_trouve("notes.conf", f'++ API_TOKEN = "{valeur}"\n', valeur)
        self.assertIn("notes.conf:1", resultat.stdout)

    def test_line_numbers_ignore_the_no_newline_marker(self):
        self.depot.ecrire_octets("liste.conf", b"l1\nl2\nl3")  # sans saut de ligne final
        self.depot.valider("base")
        self.depot.git("branch", "base")
        valeur = mot(30)
        self.depot.ecrire("liste.conf", f'l1\nl2\nl3\nAPI_TOKEN = "{valeur}"\n')
        self.depot.valider("ajout")
        resultat = self.depot.balayer("--history")
        self.assertIn("liste.conf:4", resultat.stdout, resultat.stdout)


class CasVidesTests(BalayageCase):
    def test_an_empty_diff_an_empty_file_and_empty_values_are_clean(self):
        self.assertEqual(self.depot.balayer("--diff").returncode, 0, "rien d'indexé")
        self.depot.ecrire("vide.py", "")
        self.depot.ecrire("vides.conf", 'password = ""\nSECRET_KEY = \'\'\nAPI_TOKEN=\nPASSWORD: ""\n')
        for mode in ("--tree", "--diff"):
            with self.subTest(mode=mode):
                resultat = self.depot.balayer(mode)
                self.assertEqual(resultat.returncode, 0, resultat.stdout)
                self.assertIn("0 constat", resultat.stderr)


class FauxNegatifsTests(BalayageCase):
    """Régressions : valeurs courtes, noms pointés ou à tirets, en-têtes, webhooks, leurres seulement en mots entiers."""

    def test_quoted_passwords_of_nine_to_eleven_characters_are_found(self):
        for longueur in (8, 9, 10, 11):
            with self.subTest(longueur=longueur):
                depot = DepotJetable()
                self.addCleanup(depot.dossier.cleanup)
                valeur = mot(longueur)
                depot.ecrire("conf.py", f'password = "{valeur}"\n')
                resultat = depot.balayer("--diff")
                self.assertEqual(resultat.returncode, 1)
                self.assertIn(empreinte(valeur), resultat.stdout)
                self.verifier_sans_valeur(resultat, valeur)

    def test_dotted_and_hyphenated_names_are_found(self):
        for nom_fichier, gabarit in (("application.properties", "spring.datasource.password={v}\n"), ("compose.yml", "db-password: {v}\n"),
                                     ("conf.json", '{{"db.api-key": "{v}"}}\n')):
            with self.subTest(fichier=nom_fichier):
                depot = DepotJetable()
                self.addCleanup(depot.dossier.cleanup)
                valeur = mot(24)
                depot.ecrire(nom_fichier, gabarit.format(v=valeur))
                resultat = depot.balayer("--diff")
                self.assertEqual(resultat.returncode, 1, nom_fichier)
                self.assertIn(empreinte(valeur), resultat.stdout)

    def test_an_authorization_bearer_header_is_found(self):
        valeur = mot(30)
        self.verifier_trouve("appel.sh", f'curl -H "Authorization: Bearer {valeur}" https://api.exemple.test\n', valeur)

    def test_a_slack_webhook_url_is_found(self):
        valeur = mot(24)
        url = f"https://hooks.slack.com/services/T{mot(9, string.ascii_uppercase)}/B{mot(9, string.ascii_uppercase)}/{valeur}"
        self.verifier_trouve("alerte.py", f'WEBHOOK = "{url}"\n', valeur)

    def test_a_short_password_in_a_url_is_found(self):
        valeur = mot(5)
        self.verifier_trouve("base.env", f"URL=postgresql://appli:{valeur}@db.interne/base\n", valeur)

    def test_the_decoy_filter_looks_at_whole_words_of_the_value_only(self):
        for fragment in ("attest", "xxx", "changeme", "exemple"):
            with self.subTest(fragment=fragment):
                depot = DepotJetable()
                self.addCleanup(depot.dossier.cleanup)
                valeur = mot(10) + fragment + mot(10)
                depot.ecrire("conf.py", f'password = "{valeur}"\n')
                self.assertEqual(depot.balayer("--diff").returncode, 1, fragment)
        for leurre in ("motdepasse-exemple", "changeme-valeur", "mot-de-passe-test", "votre-mot-de-passe-ici", "xxx-yyy-zzz1"):
            with self.subTest(leurre=leurre):
                depot = DepotJetable()
                self.addCleanup(depot.dossier.cleanup)
                depot.ecrire("conf.py", f'password = "{leurre}"\n')
                self.assertEqual(depot.balayer("--diff").returncode, 0, leurre)

    def test_references_to_variables_the_environment_and_templates_are_not_findings(self):
        self.depot.ecrire("a.py", 'mot_de_passe = autre_variable_longue\nPASSWORD = os.environ["DB_PASSWORD"]\njeton = request.POST["jeton_secret"]\n')
        self.depot.ecrire("b.yml", "PASSWORD: ${DB_PASSWORD}\nSECRET: {{ secret }}\nTOKEN: <à renseigner>\n")
        self.depot.ecrire("c.md", "le jeton : valeurlongue dans la prose\n")
        resultat = self.depot.balayer("--diff")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    def test_a_random_key_containing_filler_like_fragments_is_still_found(self):
        """Valeurs construites sans séparateur : aucun mot entier ne peut être « test », « true »… (déterministe)."""
        for fragment in ("$b", "true", "test", "none", "null", "xxxx"):
            with self.subTest(fragment=fragment):
                depot = DepotJetable()
                self.addCleanup(depot.dossier.cleanup)
                cle = mot(20) + fragment + mot(20)
                depot.ecrire("reglages.py", f"SECRET_KEY = '{cle}'\n")
                self.assertIn(empreinte(cle), depot.balayer("--diff").stdout)


class ListeDesValeursConnuesTests(BalayageCase):
    def liste(self, *entrees):
        self.depot.ecrire("scripts/balayage_secrets_connus.txt", "".join(f"{e}  # motif de la décision\n" for e in entrees))

    def test_a_full_fingerprint_or_a_prefix_of_twelve_characters_silences_a_known_decoy(self):
        valeur = mot(20)
        complet = hashlib.sha256(valeur.encode()).hexdigest()
        for entree in (complet, complet[:12]):
            with self.subTest(longueur=len(entree)):
                depot = DepotJetable()
                self.addCleanup(depot.dossier.cleanup)
                depot.ecrire("tests/test_x.py", f'client.login(password="{valeur}")\n')
                self.assertEqual(depot.balayer("--tree").returncode, 1)
                depot.ecrire("scripts/balayage_secrets_connus.txt", f"{entree}  # compte de test fictif\n")
                self.assertEqual(depot.balayer("--tree").returncode, 0)

    def test_an_entry_shorter_than_twelve_characters_is_refused(self):
        valeur = mot(20)
        self.depot.ecrire("tests/test_x.py", f'client.login(password="{valeur}")\n')
        self.liste(hashlib.sha256(valeur.encode()).hexdigest()[:8])
        resultat = self.depot.balayer("--tree")
        self.assertEqual(resultat.returncode, 2, "une liste blanche trop courte est une erreur, pas une exemption")
        self.verifier_sans_valeur(resultat, valeur)


class DepotCourantTests(unittest.TestCase):
    def test_the_current_working_tree_has_no_unreviewed_secret(self):
        """Contrôle réexécutable (CI) : échoue dès qu'un motif de secret apparaît dans un fichier suivi."""
        resultat = subprocess.run([sys.executable, "-I", str(SCRIPT), "--tree"], cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes
        self.assertEqual(resultat.returncode, 0, "secret probable dans l'arbre :\n" + "\n".join(
            ligne for ligne in resultat.stdout.splitlines() if not ligne.startswith("NON ANALYSÉ")))

    def test_the_list_of_known_values_has_only_long_hexadecimal_fingerprints(self):
        lignes = (ROOT / "scripts" / "balayage_secrets_connus.txt").read_text(encoding="utf-8").splitlines()
        entrees = [ligne.split("#", 1)[0].strip() for ligne in lignes if ligne.split("#", 1)[0].strip()]
        self.assertTrue(entrees)
        for entree in entrees:
            self.assertRegex(entree, r"^[0-9a-f]{12,64}$")
        self.assertEqual(len(entrees), len(set(entrees)), "une empreinte par ligne, sans doublon")


class HookPreCommitTests(unittest.TestCase):
    """Le hook réel `.githooks/pre-commit` bloque un commit qui contient un secret et laisse passer un commit propre."""

    def setUp(self):
        self.depot = DepotJetable()
        self.addCleanup(self.depot.dossier.cleanup)
        (self.depot.chemin / "scripts").mkdir()
        shutil.copy(SCRIPT, self.depot.chemin / "scripts" / "balayage_secrets.py")
        self.depot.git("config", "core.hooksPath", str(HOOK.parent))
        self.env = {"PYTHON": sys.executable}

    def tete(self):
        sortie = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=self.depot.chemin, capture_output=True, text=True)  # noqa: S603, S607 - arguments internes
        return sortie.stdout.strip()

    def test_the_hook_refuses_a_commit_with_a_secret_and_accepts_a_clean_one(self):
        cle = cle_aws()
        self.depot.ecrire("service.py", f'CLE = "{cle}"\n')
        refus = subprocess.run(["git", "commit", "-q", "-m", "fuite"], cwd=self.depot.chemin, capture_output=True, text=True,  # noqa: S603, S607
                               env={**os.environ, "HOME": self.depot.dossier.name, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@exemple.test",
                                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@exemple.test", **self.env})
        self.assertNotEqual(refus.returncode, 0)
        self.assertEqual(self.tete(), "", "aucun commit ne doit avoir été créé")
        self.assertIn(empreinte(cle), refus.stdout + refus.stderr)
        self.assertNotIn(cle, refus.stdout + refus.stderr)
        self.depot.ecrire("service.py", "CLE = None\n")
        accepte = subprocess.run(["git", "commit", "-q", "-m", "propre"], cwd=self.depot.chemin, capture_output=True, text=True,  # noqa: S603, S607
                                 env={**os.environ, "HOME": self.depot.dossier.name, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@exemple.test",
                                      "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@exemple.test", **self.env})
        self.assertEqual(accepte.returncode, 0, accepte.stderr)
        self.assertNotEqual(self.tete(), "")
