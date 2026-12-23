"""P0-18 : sauvegarde CHIFFRÉE et restauration rejouée sur une instance PostgreSQL TEMPORAIRE (jamais un serveur réel).

Se saute avec une raison explicite si PostgreSQL (initdb, pg_ctl, pg_dump, pg_restore, psql) ou openssl manque.
Les données sont synthétiques (scripts/jeu_synthetique.py). L'instance et ses dossiers sont supprimés à la fin.
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
CANDIDATS_BIN = ("/opt/homebrew/opt/postgresql@16/bin", "/usr/lib/postgresql/16/bin", "/usr/local/opt/postgresql@16/bin")
OUTILS = ("initdb", "pg_ctl", "pg_dump", "pg_restore", "psql", "createdb")
PHRASE = "phrase-de-test-jetable-0123456789"


def trouver_bin():
    """Dossier des outils PostgreSQL (PATH puis emplacements usuels) et raison du saut s'il manque quelque chose."""
    for dossier in [None, *CANDIDATS_BIN]:
        chemin = os.environ.get("PATH", "") if dossier is None else dossier + os.pathsep + os.environ.get("PATH", "")
        if all(shutil.which(o, path=chemin) for o in OUTILS):
            return (dossier or ""), None
    return None, "PostgreSQL (initdb, pg_ctl, pg_dump, pg_restore, psql, createdb) est absent de la machine"


BIN, RAISON = trouver_bin()
if RAISON is None and not shutil.which("openssl"):
    RAISON = "openssl est absent de la machine"
if RAISON is None and not shutil.which("bash"):
    RAISON = "bash est absent de la machine"


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipIf(RAISON is not None, RAISON or "")
class SauvegardeRestaurationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix="abad-p018-"))
        # Chemin de socket Unix limité à ~103 caractères : le lanceur de tests redirige tempfile vers un chemin long.
        cls.socket_dir = Path(tempfile.mkdtemp(prefix="abad-s-", dir="/tmp"))
        cls.addClassCleanup(cls.nettoyer)
        cls.port = port_libre()
        cls.data = cls.work / "pgdata"
        cls.sauv = cls.work / "sauvegardes"
        cls.cle = cls.work / "cle"
        cls.cle.mkdir(mode=0o700)
        cls.phrase_file = cls.cle / "phrase"
        cls.phrase_file.write_text(PHRASE)
        cls.phrase_file.chmod(0o600)
        cls.env = {**os.environ, "PATH": BIN + os.pathsep + os.environ.get("PATH", ""), "PYTHON": sys.executable,
                   "PYTHONDONTWRITEBYTECODE": "1", "DJANGO_DEBUG": "true"}
        cls.sh(["initdb", "-D", str(cls.data), "-A", "trust", "-U", "owner", "--no-instructions", "-E", "UTF8"])
        cls.sh(["pg_ctl", "-D", str(cls.data), "-w", "-l", str(cls.work / "pg.log"), "-o",
                f"-p {cls.port} -c listen_addresses=127.0.0.1 -c unix_socket_directories={cls.socket_dir} -c fsync=off", "start"])
        cls.sql("postgres", "CREATE DATABASE src")
        env = {**cls.env, "DJANGO_DATABASE_URL": cls.url("src")}
        for cmd in ([sys.executable, "manage.py", "migrate", "--noinput"], [sys.executable, "scripts/jeu_synthetique.py"]):
            fait = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)  # noqa: S603
            assert fait.returncode == 0, fait.stderr[-500:]
        sauvee = cls.script("sauvegarde.sh", SAUVEGARDE_DIR=str(cls.sauv), DJANGO_DATABASE_URL=cls.url("src"),
                            SAUVEGARDE_PASSPHRASE_FILE=str(cls.phrase_file))
        assert sauvee.returncode == 0, sauvee.stderr[-500:]
        cls.fichier = Path(sauvee.stdout.strip().splitlines()[-1])

    @classmethod
    def nettoyer(cls):
        if getattr(cls, "data", None) and cls.data.exists():
            subprocess.run(["pg_ctl", "-D", str(cls.data), "-m", "immediate", "-w", "stop"], env=cls.env, capture_output=True)  # noqa: S603, S607
        shutil.rmtree(cls.work, ignore_errors=True)
        shutil.rmtree(getattr(cls, "socket_dir", cls.work), ignore_errors=True)

    @classmethod
    def sh(cls, cmd):
        fait = subprocess.run(cmd, env=cls.env, capture_output=True, text=True, timeout=300)  # noqa: S603
        assert fait.returncode == 0, f"{cmd[0]} : {fait.stderr[-300:]}"
        return fait.stdout

    @classmethod
    def url(cls, base):
        return f"postgresql://owner@127.0.0.1:{cls.port}/{base}"

    @classmethod
    def sql(cls, base, requete):
        return cls.sh(["psql", "-h", "127.0.0.1", "-p", str(cls.port), "-U", "owner", "-d", base, "--no-psqlrc", "-qtAc", requete]).strip()

    @classmethod
    def script(cls, nom, **env):
        return subprocess.run(["bash", str(SCRIPTS / nom)], cwd=ROOT, env={**cls.env, **env}, capture_output=True, text=True, timeout=900)  # noqa: S603, S607

    def restaurer(self, base, fichier=None, phrase_file=None, **extra):
        return self.script("restauration.sh", SAUVEGARDE_FICHIER=str(fichier or self.fichier), RESTORE_DATABASE_URL=self.url(base),
                           SAUVEGARDE_PASSPHRASE_FILE=str(phrase_file or self.phrase_file), **extra)

    def empreintes(self, base):
        """Effectif et empreinte des données de chaque table (valeurs triées : indépendant de l'ordre physique)."""
        tables = self.sql(base, "SELECT table_name FROM information_schema.tables WHERE table_schema='public' "
                                "AND table_type='BASE TABLE' ORDER BY 1").splitlines()
        resultat = {}
        for t in tables:
            q = f'SELECT count(*) || \'|\' || coalesce(md5(string_agg(x::text, \'~\' ORDER BY x::text)), \'\') FROM "{t}" x'
            resultat[t] = self.sql(base, q)
        return resultat

    # --- la preuve -------------------------------------------------------------------------------------------------

    def test_a_le_fichier_est_chiffre_et_prive(self):
        octets = self.fichier.read_bytes()
        self.assertTrue(octets.startswith(b"Salted__"), "format openssl chiffré attendu")
        self.assertNotIn(b"PGDMP", octets[:64], "le dump ne doit pas apparaître en clair")
        self.assertNotIn(b"exemple.test", octets)
        for f in self.sauv.iterdir():
            self.assertEqual(f.stat().st_mode & 0o077, 0, f"{f.name} doit être en mode 600")

    def test_b_restauration_identique_lignes_et_donnees(self):
        fait = self.restaurer("dst", RESTAURATION_CREER="oui")
        self.assertEqual(fait.returncode, 0, fait.stderr[-500:])
        avant, apres = self.empreintes("src"), self.empreintes("dst")
        self.assertGreater(sum(int(v.split("|")[0]) for v in avant.values()), 50)
        self.assertGreater(len(avant), 80)
        self.assertEqual(avant, apres, "effectifs ou valeurs différents après restauration")
        self.assertEqual(self.sql("dst", "SELECT count(*) FROM audit_auditevent"), self.sql("src", "SELECT count(*) FROM audit_auditevent"))

    def test_c_mauvaise_cle_refusee_sans_ecrire(self):
        mauvaise = self.cle / "mauvaise"
        mauvaise.write_text("une-autre-phrase-de-passe-0123456789")
        mauvaise.chmod(0o600)
        fait = self.restaurer("cible_mauvaise_cle", phrase_file=mauvaise, RESTAURATION_CREER="oui")
        self.assertEqual(fait.returncode, 5, fait.stderr[-300:])
        self.assertEqual(self.sql("postgres", "SELECT count(*) FROM pg_database WHERE datname='cible_mauvaise_cle'"), "0")

    def test_d_sauvegarde_corrompue_refusee_sans_ecrire(self):
        copie_dir = self.work / "corrompue"
        copie_dir.mkdir()
        for suffixe in ("", ".sha256"):
            shutil.copy(str(self.fichier) + suffixe, copie_dir / (self.fichier.name + suffixe))
        shutil.copy(str(self.fichier).replace(".dump.enc", ".dump.clair.sha256"), copie_dir)
        copie = copie_dir / self.fichier.name
        octets = bytearray(copie.read_bytes())
        octets[len(octets) // 2] ^= 0x01     # un seul octet modifié
        copie.write_bytes(bytes(octets))
        fait = self.restaurer("cible_corrompue", fichier=copie, RESTAURATION_CREER="oui")
        self.assertEqual(fait.returncode, 4, fait.stderr[-300:])
        self.assertEqual(self.sql("postgres", "SELECT count(*) FROM pg_database WHERE datname='cible_corrompue'"), "0")

    def test_e_corruption_avec_somme_recalculee_refusee_par_le_dechiffrement(self):
        """Même si l'attaquant recalcule la somme du fichier chiffré, la somme du dump en clair le trahit."""
        copie_dir = self.work / "corrompue2"
        copie_dir.mkdir()
        copie = copie_dir / self.fichier.name
        octets = bytearray(self.fichier.read_bytes())
        octets[len(octets) // 2] ^= 0x01
        copie.write_bytes(bytes(octets))
        shutil.copy(str(self.fichier).replace(".dump.enc", ".dump.clair.sha256"), copie_dir)
        import hashlib
        (copie_dir / (copie.name + ".sha256")).write_text(f"{hashlib.sha256(octets).hexdigest()}  {copie.name}\n")
        fait = self.restaurer("cible_corrompue2", fichier=copie, RESTAURATION_CREER="oui")
        self.assertIn(fait.returncode, (4, 5), fait.stderr[-300:])
        self.assertEqual(self.sql("postgres", "SELECT count(*) FROM pg_database WHERE datname='cible_corrompue2'"), "0")

    def test_f_base_non_vide_et_base_absente_refusees(self):
        refus = self.restaurer("src")
        self.assertEqual(refus.returncode, 3, refus.stderr[-300:])
        absente = self.restaurer("base_inexistante")
        self.assertEqual(absente.returncode, 3, absente.stderr[-300:])
        self.assertEqual(self.sql("postgres", "SELECT count(*) FROM pg_database WHERE datname='base_inexistante'"), "0")

    def test_g_aucun_secret_dans_les_journaux(self):
        fait = self.script("sauvegarde.sh", SAUVEGARDE_DIR=str(self.work / "s2"), DJANGO_DATABASE_URL=self.url("src"),
                           SAUVEGARDE_PASSPHRASE=PHRASE, SAUVEGARDE_JOURNAL=str(self.work / "journal.log"))
        self.assertEqual(fait.returncode, 0, fait.stderr[-300:])
        tout = fait.stdout + fait.stderr + (self.work / "journal.log").read_text()
        self.assertNotIn(PHRASE, tout)
        self.assertNotIn("postgresql://", tout)

    def test_h_configuration_dangereuse_refusee(self):
        base = dict(SAUVEGARDE_DIR=str(self.work / "s3"), DJANGO_DATABASE_URL=self.url("src"))
        sans_cle = self.script("sauvegarde.sh", **base)
        self.assertEqual(sans_cle.returncode, 2)
        courte = self.script("sauvegarde.sh", SAUVEGARDE_PASSPHRASE="court", **base)
        self.assertEqual(courte.returncode, 2)
        ouverte = self.cle / "ouverte"
        ouverte.write_text(PHRASE)
        ouverte.chmod(0o644)
        lisible = self.script("sauvegarde.sh", SAUVEGARDE_PASSPHRASE_FILE=str(ouverte), **base)
        self.assertEqual(lisible.returncode, 2)
        dans_depot = self.script("sauvegarde.sh", SAUVEGARDE_DIR=str(ROOT / "sauvegardes_interdites"), DJANGO_DATABASE_URL=self.url("src"),
                                 SAUVEGARDE_PASSPHRASE_FILE=str(self.phrase_file))
        self.assertEqual(dans_depot.returncode, 2)
        self.assertFalse((ROOT / "sauvegardes_interdites").exists())

    def test_i_echec_de_pg_dump_laisse_aucun_fichier_et_sort_non_nul(self):
        dossier = self.work / "s4"
        fait = self.script("sauvegarde.sh", SAUVEGARDE_DIR=str(dossier), SAUVEGARDE_PASSPHRASE_FILE=str(self.phrase_file),
                           DJANGO_DATABASE_URL=self.url("base_qui_n_existe_pas"))
        self.assertNotEqual(fait.returncode, 0)
        self.assertEqual([p.name for p in dossier.iterdir()], [])

    def test_j_rotation_garde_les_n_plus_recentes(self):
        dossier = self.work / "s5"
        for _ in range(3):
            fait = self.script("sauvegarde.sh", SAUVEGARDE_DIR=str(dossier), DJANGO_DATABASE_URL=self.url("src"),
                               SAUVEGARDE_PASSPHRASE_FILE=str(self.phrase_file), SAUVEGARDE_RETENTION="2")
            self.assertEqual(fait.returncode, 0, fait.stderr[-300:])
            import time
            time.sleep(1.1)
        self.assertEqual(len(list(dossier.glob("*.dump.enc"))), 2)
        self.assertEqual(len(list(dossier.glob("*.sha256"))), 4)


if __name__ == "__main__":
    unittest.main()
