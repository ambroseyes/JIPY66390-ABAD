"""D4 (Scalingo) : déploiement par buildpack Python, fichiers dans un stockage objet S3, base fournie par la plateforme.

Aucun réseau : le stockage objet est simulé en mémoire par moto ; la base Scalingo n'est pas jointe.
"""
import json
import os
import re
import secrets
import subprocess
import sys
import unittest
from pathlib import Path

# moto ne simule que les adresses d'AWS : sans cette déclaration, une requête vers l'adresse Scaleway partirait sur le réseau.
ENDPOINT = "https://s3.fr-par.scw.cloud"
os.environ["MOTO_S3_CUSTOM_ENDPOINTS"] = ENDPOINT

import boto3  # noqa: E402 - après la déclaration ci-dessus, lue par moto à l'import
from django.contrib.auth.models import User  # noqa: E402
from django.core.files.base import ContentFile  # noqa: E402
from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from django.test import TestCase, override_settings  # noqa: E402
from django.urls import reverse  # noqa: E402
from moto import mock_aws  # noqa: E402

from md_GED.models import FICHE_DOCUMENT  # noqa: E402
from md_GED.storage import StockagePrive, StockagePriveS3, stockage_prive  # noqa: E402
from src.stockage import stockages_depuis_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BUCKET = "abad-tests"
REGION = "fr-par"
CLE, SECRET = "CLE-DE-TEST", secrets.token_hex(16)  # identifiant factice ; secret tiré à chaque exécution (simulés par moto)
ENV_S3 = {"DJANGO_FILE_STORAGE": "s3", "DJANGO_S3_BUCKET": BUCKET, "DJANGO_S3_ENDPOINT_URL": ENDPOINT,
          "DJANGO_S3_REGION": REGION, "DJANGO_S3_ACCESS_KEY_ID": CLE, "DJANGO_S3_SECRET_ACCESS_KEY": SECRET}
PDF = b"%PDF-1.4 bail confidentiel"


def settings_with(extra, names):
    """Lit des réglages dans un processus neuf, comme au démarrage d'un conteneur (production par défaut)."""
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "DJANGO_DEBUG": "false",
           "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_SQLITE_PATH": "/srv/donnees/base.sqlite3", "DJANGO_ALLOWED_HOSTS": "exemple.test", **extra}
    code = "import json, src.settings as s; print(json.dumps({n: repr(getattr(s, n, None)) for n in %r}))" % (names,)
    done = subprocess.run([sys.executable, "-c", code], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else "échec")
    return json.loads(done.stdout.strip().splitlines()[-1])


class DeploymentFilesTests(unittest.TestCase):
    def test_the_procfile_starts_gunicorn_on_the_platform_port_and_migrates_after_each_deployment(self):
        lignes = dict(l.split(":", 1) for l in (ROOT / "Procfile").read_text().splitlines() if l.strip())
        self.assertEqual(set(lignes), {"web", "postdeploy"})
        self.assertRegex(lignes["web"], r"gunicorn src\.wsgi:application .*--bind 0\.0\.0\.0:\$PORT")
        self.assertIn("--access-logfile -", lignes["web"])
        self.assertEqual(lignes["postdeploy"].strip(), "python manage.py migrate --noinput")

    def test_the_python_version_is_pinned_to_the_one_of_the_container_image(self):
        version = (ROOT / ".python-version").read_text().strip()
        self.assertEqual(version, "3.12")
        self.assertIn(f"FROM python:{version}-", (ROOT / "Dockerfile").read_text())

    def test_the_object_storage_dependencies_are_pinned_in_requirements(self):
        texte = (ROOT / "requirements.txt").read_text()
        for paquet in ("django-storages==", "boto3==", "botocore=="):
            with self.subTest(paquet=paquet):
                self.assertRegex(texte, rf"(?m)^{re.escape(paquet)}\d")

    def test_the_test_only_simulator_is_not_a_production_dependency(self):
        self.assertNotRegex((ROOT / "requirements.txt").read_text(), r"(?m)^moto==")


class StorageSettingsTests(unittest.TestCase):
    def test_files_stay_on_the_local_disk_by_default(self):
        conf = settings_with({}, ["FICHIERS_STOCKAGE", "STORAGES"])
        self.assertEqual(conf["FICHIERS_STOCKAGE"], "'filesystem'")
        self.assertIn("django.core.files.storage.FileSystemStorage", conf["STORAGES"])
        self.assertIn("staticfiles", conf["STORAGES"])

    def test_s3_puts_public_media_and_private_documents_under_separate_prefixes_of_a_private_bucket(self):
        stockages = stockages_depuis_env(ENV_S3)
        defaut, prive = stockages["default"], stockages["prive"]
        self.assertEqual(defaut["BACKEND"], "storages.backends.s3.S3Storage")
        self.assertEqual(prive["BACKEND"], "md_GED.storage.StockagePriveS3")
        for options in (defaut["OPTIONS"], prive["OPTIONS"]):
            self.assertEqual((options["bucket_name"], options["endpoint_url"], options["region_name"]), (BUCKET, ENDPOINT, REGION))
            self.assertEqual(options["default_acl"], "private")
            self.assertFalse(options["file_overwrite"])
            self.assertTrue(options["querystring_auth"])
        self.assertNotEqual(defaut["OPTIONS"]["location"], prive["OPTIONS"]["location"])

    def test_signed_links_to_public_media_expire_quickly(self):
        self.assertLessEqual(stockages_depuis_env(ENV_S3)["default"]["OPTIONS"]["querystring_expire"], 600)

    def test_each_missing_variable_is_named_and_no_value_is_ever_echoed(self):
        for nom in ("DJANGO_S3_BUCKET", "DJANGO_S3_ENDPOINT_URL", "DJANGO_S3_REGION",
                    "DJANGO_S3_ACCESS_KEY_ID", "DJANGO_S3_SECRET_ACCESS_KEY"):
            with self.subTest(variable=nom):
                env = {k: v for k, v in ENV_S3.items() if k != nom}
                with self.assertRaises(RuntimeError) as erreur:
                    stockages_depuis_env(env)
                self.assertIn(nom, str(erreur.exception))
                self.assertNotIn(SECRET, str(erreur.exception))

    def test_a_clear_text_endpoint_is_refused(self):
        with self.assertRaises(RuntimeError) as erreur:
            stockages_depuis_env({**ENV_S3, "DJANGO_S3_ENDPOINT_URL": "http://s3.exemple.test"})
        self.assertIn("https", str(erreur.exception))

    def test_an_unknown_storage_kind_stops_the_start(self):
        with self.assertRaises(RuntimeError) as erreur:
            settings_with({"DJANGO_FILE_STORAGE": "ftp"}, ["STORAGES"])
        self.assertIn("DJANGO_FILE_STORAGE", str(erreur.exception))

    def test_the_settings_load_with_s3_and_never_contain_the_secret_in_an_error(self):
        conf = settings_with(ENV_S3, ["FICHIERS_STOCKAGE"])
        self.assertEqual(conf["FICHIERS_STOCKAGE"], "'s3'")
        with self.assertRaises(RuntimeError) as erreur:
            settings_with({**ENV_S3, "DJANGO_S3_BUCKET": ""}, ["STORAGES"])
        self.assertNotIn(SECRET, str(erreur.exception))


class PlatformDatabaseAndEmailTests(unittest.TestCase):
    URL = "postgresql://u:p@base.osc-fr1.scalingo-dbs.com:31000/abad?sslmode=prefer"

    def test_the_platform_url_with_sslmode_prefer_is_upgraded_to_require_in_production(self):
        """Scalingo fournit `sslmode=prefer` (TLS facultatif) : en production on exige le chiffrement."""
        conf = settings_with({"DJANGO_DATABASE_URL": self.URL}, ["DATABASES"])
        self.assertIn("'sslmode': 'require'", conf["DATABASES"])

    def test_an_explicit_opt_out_stays_an_explicit_choice(self):
        conf = settings_with({"DJANGO_DATABASE_URL": self.URL.replace("prefer", "disable")}, ["DATABASES"])
        self.assertIn("'sslmode': 'disable'", conf["DATABASES"])

    def test_the_mail_server_is_chosen_by_the_environment(self):
        conf = settings_with({"DJANGO_EMAIL_HOST": "smtp.tem.scaleway.com", "DJANGO_EMAIL_PORT": "2587"},
                             ["EMAIL_HOST", "EMAIL_PORT"])
        self.assertEqual((conf["EMAIL_HOST"], conf["EMAIL_PORT"]), ("'smtp.tem.scaleway.com'", "2587"))

    def test_the_mail_server_defaults_are_unchanged(self):
        conf = settings_with({}, ["EMAIL_HOST", "EMAIL_PORT"])
        self.assertEqual((conf["EMAIL_HOST"], conf["EMAIL_PORT"]), ("'smtp.gmail.com'", "587"))

    def test_a_non_numeric_mail_port_stops_the_start(self):
        with self.assertRaises(RuntimeError) as erreur:
            settings_with({"DJANGO_EMAIL_PORT": "abc"}, ["EMAIL_PORT"])
        self.assertIn("DJANGO_EMAIL_PORT", str(erreur.exception))


S3_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    **{k: v for k, v in stockages_depuis_env(ENV_S3).items() if k != "default"},
}


@mock_aws
@override_settings(FICHIERS_STOCKAGE="s3", STORAGES=S3_STORAGES, GED_TAILLE_MAX_OCTETS=2000)
class PrivateDocumentsInObjectStorageTests(TestCase):
    """Bout en bout : envoi, téléchargement et suppression d'un document GED, à travers l'API S3 simulée."""

    def setUp(self):
        self.s3 = boto3.client("s3", endpoint_url=ENDPOINT, region_name=REGION,
                               aws_access_key_id=CLE, aws_secret_access_key=SECRET)
        self.s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
        self.champ = FICHE_DOCUMENT._meta.get_field("fichier")
        self.ancien_stockage = self.champ.storage
        self.champ.storage = stockage_prive()  # le champ est construit à l'import, avec le disque : on le rebranche ici
        self.addCleanup(setattr, self.champ, "storage", self.ancien_stockage)
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.bob = User.objects.create_user("bob", "bob@agence-b.fr")

    def cles(self):
        return [o["Key"] for o in self.s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])]

    def test_the_private_storage_is_the_s3_one_and_has_no_public_link(self):
        stockage = stockage_prive()
        self.assertIsInstance(stockage, StockagePriveS3)
        nom = stockage.save("moduleGED/1/essai.pdf", ContentFile(PDF))
        with self.assertRaises(ValueError):
            stockage.url(nom)

    def test_upload_lands_under_the_private_prefix_and_the_owner_downloads_it(self):
        self.client.force_login(self.alice)
        reponse = self.client.post(reverse("add_docGD"), {
            "name": "Bail Dupont", "fichier": SimpleUploadedFile("bail.pdf", PDF, content_type="application/pdf")})
        self.assertEqual(reponse.status_code, 302)
        document = FICHE_DOCUMENT.objects.get(name="Bail Dupont")
        (cle,) = self.cles()
        self.assertRegex(cle, rf"^prive/moduleGED/{self.alice.pk}/[0-9a-f]{{32}}\.pdf$")
        telechargement = self.client.get(reverse("telecharger_docGD", args=[document.pk]))
        self.assertEqual(telechargement.status_code, 200)
        self.assertEqual(b"".join(telechargement.streaming_content), PDF)
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse("telecharger_docGD", args=[document.pk])).status_code, 404)

    def test_the_stored_object_is_not_readable_by_everyone(self):
        nom = stockage_prive().save("moduleGED/1/essai.pdf", ContentFile(PDF))
        acl = self.s3.get_object_acl(Bucket=BUCKET, Key=f"prive/{nom}")
        publics = [g for g in acl["Grants"] if g["Grantee"].get("URI", "").endswith(("AllUsers", "AuthenticatedUsers"))]
        self.assertEqual(publics, [])

    def test_deleting_the_document_deletes_the_object(self):
        self.client.force_login(self.alice)
        self.client.post(reverse("add_docGD"), {
            "name": "À jeter", "fichier": SimpleUploadedFile("a.pdf", PDF, content_type="application/pdf")})
        document = FICHE_DOCUMENT.objects.get(name="À jeter")
        self.client.post(reverse("supprimer_docGD", args=[document.pk]))
        self.assertEqual(self.cles(), [])

    def test_a_missing_object_gives_a_clean_404(self):
        self.client.force_login(self.alice)
        self.client.post(reverse("add_docGD"), {
            "name": "Disparu", "fichier": SimpleUploadedFile("d.pdf", PDF, content_type="application/pdf")})
        document = FICHE_DOCUMENT.objects.get(name="Disparu")
        self.s3.delete_object(Bucket=BUCKET, Key=self.cles()[0])
        self.assertEqual(self.client.get(reverse("telecharger_docGD", args=[document.pk])).status_code, 404)


class FilesystemStaysTheDefaultTests(TestCase):
    def test_without_s3_the_private_storage_is_the_local_one(self):
        self.assertIsInstance(stockage_prive(), StockagePrive)
