"""SEC-03 : règles de src/controles_demarrage.py (valeurs limites, leurres en mots entiers, hôtes, clés divulguées).

Les valeurs sont construites à l'exécution avec des caractères DISTINCTS et sans séparateur : elles ne peuvent contenir ni mot factice
entier ni répétition (déterministe). Aucune valeur de secret n'est écrite ni affichée.
"""
import hashlib
import secrets
import string
import subprocess
import unittest
from pathlib import Path

from src import controles_demarrage as controles

ROOT = Path(__file__).resolve().parent.parent
ALNUM = string.ascii_letters + string.digits
HASARD = secrets.SystemRandom()
COMMIT_RACINE = "f394eb6"  # premier commit du dépôt : contient la clé divulguée (voir XXL-Lockimmo_Security/21_GIT_SECRETS_AUDIT.md)


def mot(longueur, alphabet=ALNUM):
    return "".join(HASARD.sample(alphabet, longueur))


def cycle(distincts, longueur):
    """Valeur de `longueur` caractères qui a exactement `distincts` caractères distincts."""
    base = mot(distincts)
    return (base * (longueur // distincts + 1))[:longueur]


class CleSecreteTests(unittest.TestCase):
    def refus(self, valeur):
        with self.assertRaises(RuntimeError) as contexte:
            controles.verifier_cle_secrete(valeur)
        message = str(contexte.exception)
        self.assertFalse(valeur in message, "le message reproduit la valeur")
        self.assertIn("DJANGO_SECRET_KEY", message)
        return message

    def test_limits_of_length_and_distinct_characters(self):
        controles.verifier_cle_secrete(cycle(12, 50))
        self.assertIn("trop courte", self.refus(cycle(12, 49)))
        self.assertIn("caractères distincts", self.refus(cycle(11, 50)))
        controles.verifier_cle_secrete(cycle(12, 200))

    def test_a_repetitive_key_is_refused_with_its_own_message_not_as_an_example(self):
        message = self.refus("x" * 60)
        self.assertIn("caractères distincts", message)
        self.assertNotIn("exemple", message)

    def test_a_short_key_is_refused_with_its_own_message(self):
        self.assertIn("trop courte", self.refus(mot(10)))

    def test_known_template_values_are_refused_as_examples(self):
        for valeur in ("CHANGER-cette-valeur-" + mot(40), "django-insecure-" + mot(40), "votre-cle-ici-" + mot(40), "example_" + mot(45),
                       "<a renseigner " + mot(40) + ">", "${DJANGO_SECRET_KEY}" + mot(40)):
            with self.subTest(valeur=valeur[:10]):
                self.assertIn("valeur d'exemple", self.refus(valeur))

    def test_a_random_key_that_contains_a_decoy_fragment_is_accepted(self):
        for fragment in ("xxxx", "exemple", "votre", "password", "changeme", "test"):
            with self.subTest(fragment=fragment):
                controles.verifier_cle_secrete(mot(25) + fragment + mot(25))

    def test_a_hexadecimal_key_of_32_characters_is_accepted_when_it_has_enough_distinct_digits(self):
        controles.verifier_cle_secrete(mot(16, "0123456789abcdef") * 2)
        self.assertIn("caractères distincts", self.refus(("012345678" * 4)[:32]))
        self.assertIn("trop courte", self.refus(mot(15, "0123456789abcdef") + "a" * 16))

    def test_a_key_in_the_list_of_leaked_fingerprints_is_refused_without_being_echoed(self):
        valeur = mot(55)
        with self.assertRaises(RuntimeError) as contexte:
            controles.verifier_cle_secrete(valeur, compromises={hashlib.sha256(valeur.encode()).hexdigest()})
        self.assertIn("divulguée", str(contexte.exception))
        self.assertFalse(valeur in str(contexte.exception))

    def test_the_key_leaked_in_the_git_history_is_refused(self):
        """Lit la clé divulguée dans l'historique à l'exécution : la valeur n'est ni écrite, ni affichée, ni comparée par assertion lisible."""
        try:
            source = subprocess.run(["git", "show", f"{COMMIT_RACINE}:src/settings.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout  # noqa: S603, S607
        except (subprocess.CalledProcessError, FileNotFoundError):
            self.skipTest("historique Git absent (clone superficiel)")
        ligne = next((ligne for ligne in source.splitlines() if ligne.startswith("SECRET_KEY")), "")
        valeur = ligne.split("=", 1)[1].strip().strip("'\"") if "=" in ligne else ""
        if len(valeur) < 30:
            self.skipTest("clé historique introuvable")
        with self.assertRaises(RuntimeError) as contexte:
            controles.verifier_cle_secrete(valeur)
        self.assertIn("divulguée", str(contexte.exception))
        self.assertFalse(valeur in str(contexte.exception))

    def test_the_list_of_leaked_fingerprints_is_made_of_full_sha256_digests_only(self):
        entrees = controles.charger_empreintes_compromises()
        self.assertTrue(entrees)
        for entree in entrees:
            self.assertRegex(entree, r"^[0-9a-f]{64}$")


class HotesTests(unittest.TestCase):
    def test_valid_hosts_are_accepted(self):
        self.assertEqual(controles.hotes_autorises("exemple.fr, .exemple.fr,localhost,127.0.0.1,[::1],a-b.exemple.fr"),
                         ["exemple.fr", ".exemple.fr", "localhost", "127.0.0.1", "[::1]", "a-b.exemple.fr"])

    def test_invalid_hosts_are_refused(self):
        for invalide in ("*", "exemple.fr,*", "*.x.fr", ".com", ".fr", "https://exemple.fr", "exemple.fr:8000", "exemple.fr/chemin",
                         "exemple..fr", "-exemple.fr", "ex emple.fr", "", " , ", None):
            with self.subTest(hote=invalide):
                with self.assertRaises(RuntimeError) as contexte:
                    controles.hotes_autorises(invalide)
                self.assertIn("DJANGO_ALLOWED_HOSTS", str(contexte.exception))


class BaseTests(unittest.TestCase):
    def test_a_valid_postgresql_url_is_accepted_even_if_names_contain_template_words(self):
        mdp = mot(20)
        controles.verifier_choix_base({"DJANGO_DATABASE_URL": f"postgresql://exemple_utilisateur:{mdp}@db.interne:5432/votre_base?sslmode=require"})

    def test_an_explicit_sqlite_path_is_accepted_and_nothing_at_all_is_refused(self):
        controles.verifier_choix_base({"DJANGO_SQLITE_PATH": "/srv/donnees/base.sqlite3"})
        with self.assertRaises(RuntimeError):
            controles.verifier_choix_base({})
        with self.assertRaises(RuntimeError):
            controles.verifier_choix_base({"DJANGO_DATABASE_URL": "  ", "DJANGO_SQLITE_PATH": ""})

    def test_a_template_password_is_refused_without_echoing_the_url(self):
        url = "postgresql://abad:CHANGER-le-mot-de-passe@db.interne:5432/abad"
        with self.assertRaises(RuntimeError) as contexte:
            controles.verifier_choix_base({"DJANGO_DATABASE_URL": url})
        self.assertFalse("CHANGER-le-mot-de-passe" in str(contexte.exception))
        self.assertIn("DJANGO_DATABASE_URL", str(contexte.exception))
