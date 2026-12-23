"""Documents (GED) : stockage privé, téléchargement contrôlé, validation des fichiers, isolation entre comptes."""
import importlib
import io
import zipfile
import os
from html import unescape
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.apps import apps as django_apps
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import FICHE_PROPRIETAIRE_locat
from tests.factories import make

PRIVATE_ROOT = tempfile.mkdtemp(prefix="xxl-tests-private-")
PUBLIC_ROOT = tempfile.mkdtemp(prefix="xxl-tests-public-")
PDF = b"%PDF-1.4 contenu confidentiel du bail"


def vraie_image(format_):
    from PIL import Image
    tampon = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(tampon, format_)
    return tampon.getvalue()


def zip_en_memoire(*entrees):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as archive:
        for nom in entrees:
            archive.writestr(nom, "<x/>")
    return tampon.getvalue()


def tearDownModule():
    shutil.rmtree(PRIVATE_ROOT, ignore_errors=True)
    shutil.rmtree(PUBLIC_ROOT, ignore_errors=True)


@override_settings(PRIVATE_MEDIA_ROOT=PRIVATE_ROOT, MEDIA_ROOT=PUBLIC_ROOT, GED_TAILLE_MAX_OCTETS=2000)
class GedBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr", first_name="Alice")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr", first_name="Bob")

    def as_user(self, user):
        self.client.force_login(user)
        return self.client

    def upload(self, name="Bail Dupont", filename="bail.pdf", content=PDF, **extra):
        data = {"name": name, "fichier": SimpleUploadedFile(filename, content)}
        data.update(extra)
        return self.client.post(reverse("add_docGD"), data)

    def stored_document(self, user, name="Bail Dupont"):
        doc = FICHE_DOCUMENT(user=user, name=name)
        doc.fichier.save("bail.pdf", ContentFile(PDF), save=False)
        doc.save()
        return doc


class PrivateStorageTests(GedBase):
    def test_uploaded_files_are_stored_privately_under_unguessable_names(self):
        self.as_user(self.alice)
        self.upload()
        doc = FICHE_DOCUMENT.objects.get(name="Bail Dupont")
        self.assertTrue(Path(doc.fichier.path).is_file())
        self.assertTrue(doc.fichier.path.startswith(PRIVATE_ROOT))
        self.assertFalse(doc.fichier.path.startswith(PUBLIC_ROOT))
        self.assertRegex(doc.fichier.name, rf"^moduleGED/{self.alice.pk}/[0-9a-f]{{32}}\.pdf$")
        self.assertNotIn("bail", doc.fichier.name.lower())

    def test_stored_files_have_no_public_url(self):
        doc = self.stored_document(self.alice)
        with self.assertRaises(ValueError):
            doc.fichier.url

    def test_download_works_for_the_owner_only_and_forces_a_download(self):
        doc = self.stored_document(self.alice)
        url = reverse("telecharger_docGD", args=[doc.pk])
        self.assertEqual(self.client.get(url).status_code, 302)  # anonyme
        self.assertEqual(self.as_user(self.bob).get(url).status_code, 404)
        response = self.as_user(self.alice).get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), PDF)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("bail-dupont.pdf", response["Content-Disposition"])

    def test_missing_file_gives_a_clean_404_not_a_crash(self):
        doc = self.stored_document(self.alice)
        os.remove(doc.fichier.path)
        self.assertEqual(self.as_user(self.alice).get(reverse("telecharger_docGD", args=[doc.pk])).status_code, 404)

    def test_the_list_links_to_the_controlled_download(self):
        doc = self.stored_document(self.alice)
        html = self.as_user(self.alice).get(reverse("list_docGD")).content.decode()
        self.assertIn(reverse("telecharger_docGD", args=[doc.pk]), html)
        self.assertNotIn("/media/", html)

    def test_migration_moves_existing_public_files_to_the_private_storage(self):
        old = Path(PUBLIC_ROOT) / "moduleGED" / "ancien.pdf"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_bytes(PDF)
        FICHE_DOCUMENT.objects.create(user=self.alice, name="Ancien", fichier="moduleGED/ancien.pdf")
        migration = importlib.import_module("md_GED.migrations.0003_stockage_prive")
        migration.deplacer_les_fichiers_existants(django_apps, None)
        self.assertFalse(old.exists())
        self.assertEqual((Path(PRIVATE_ROOT) / "moduleGED" / "ancien.pdf").read_bytes(), PDF)


class UploadValidationTests(GedBase):
    def test_allowed_types_are_accepted(self):
        self.as_user(self.alice)
        contenus = {"bail.pdf": PDF, "photo.PNG": vraie_image("PNG"),
                    "etat.docx": zip_en_memoire("[Content_Types].xml", "word/document.xml"),
                    "tableau.xlsx": zip_en_memoire("[Content_Types].xml", "xl/workbook.xml")}
        for filename, contenu in contenus.items():
            with self.subTest(fichier=filename):
                self.assertEqual(self.upload(name=f"doc {filename}", filename=filename, content=contenu).status_code, 302)

    def test_dangerous_types_are_refused_with_a_clear_message(self):
        self.as_user(self.alice)
        for filename in ("virus.exe", "page.html", "image.svg", "script.php", "archive.sh", "sans-extension"):
            with self.subTest(fichier=filename):
                response = self.upload(name=f"x {filename}", filename=filename)
                self.assertEqual(response.status_code, 200)
                self.assertIn("type de fichier n'est pas accepté", unescape(response.content.decode()))
        self.assertFalse(FICHE_DOCUMENT.objects.exists())

    def test_too_large_and_empty_files_are_refused(self):
        self.as_user(self.alice)
        big = self.upload(name="gros", content=b"x" * 3000)
        self.assertEqual(big.status_code, 200)
        self.assertIn("dépasse", big.content.decode())
        empty = self.upload(name="vide", content=b"")
        self.assertEqual(empty.status_code, 200)
        self.assertFalse(FICHE_DOCUMENT.objects.exists())

    def test_the_form_hides_links_to_modules_that_do_not_exist_yet(self):
        html = self.as_user(self.alice).get(reverse("add_docGD")).content.decode()
        for hidden in ("bien", "copropriete", "contact", "bail", "immeuble", "autre_user"):
            self.assertNotIn(f'name="{hidden}"', html)
        self.assertIn('name="proprietaire"', html)

    def test_owner_choices_are_limited_to_the_account(self):
        mine = make(FICHE_PROPRIETAIRE_locat, self.alice)
        theirs = make(FICHE_PROPRIETAIRE_locat, self.bob)
        html = self.as_user(self.alice).get(reverse("add_docGD")).content.decode()
        self.assertIn(mine.name, html)
        self.assertNotIn(theirs.name, html)


class DocumentFlowTests(GedBase):
    def test_create_sets_the_owner_and_returns_to_the_list(self):
        self.as_user(self.alice)
        response = self.upload(follow=False)
        self.assertRedirects(response, reverse("list_docGD"))
        self.assertEqual(FICHE_DOCUMENT.objects.get(name="Bail Dupont").user, self.alice)

    def test_replacing_the_file_removes_the_old_one_from_disk(self):
        doc = self.stored_document(self.alice)
        old_path = doc.fichier.path
        self.as_user(self.alice)
        data = {"name": "Bail Dupont", "fichier": SimpleUploadedFile("nouveau.pdf", b"%PDF-1.4 nouveau")}
        self.assertRedirects(self.client.post(reverse("update_docGD", args=[doc.pk]), data), reverse("list_docGD"))
        doc.refresh_from_db()
        self.assertFalse(Path(old_path).exists())
        self.assertEqual(Path(doc.fichier.path).read_bytes(), b"%PDF-1.4 nouveau")

    def test_a_failure_to_remove_the_old_file_does_not_block_the_replacement_and_is_logged(self):
        doc = self.stored_document(self.alice)
        ancien = Path(doc.fichier.path)
        self.as_user(self.alice)
        data = {"name": "Bail Dupont", "fichier": SimpleUploadedFile("nouveau.pdf", b"%PDF-1.4 nouveau")}
        erreur = PermissionError(13, "Permission denied", "/var/interne/disque")
        with mock.patch("md_GED.storage.StockagePrive.delete", side_effect=erreur), self.assertLogs("md_GED.views", level="ERROR"):
            reponse = self.client.post(reverse("update_docGD", args=[doc.pk]), data, follow=True)
        self.assertEqual(reponse.status_code, 200)
        doc.refresh_from_db()
        self.assertEqual(Path(doc.fichier.path).read_bytes(), b"%PDF-1.4 nouveau")      # le nouveau fichier est bien en place
        self.assertTrue(ancien.exists())                                             # l'ancien reste (orphelin), journalisé
        self.assertNotIn("/var/interne", reponse.content.decode())
        self.assertNotIn("Permission denied", reponse.content.decode())

    def test_editing_without_a_new_file_keeps_the_file(self):
        doc = self.stored_document(self.alice)
        self.as_user(self.alice).post(reverse("update_docGD", args=[doc.pk]), {"name": "Nouveau nom"})
        doc.refresh_from_db()
        self.assertEqual(doc.name, "Nouveau nom")
        self.assertEqual(Path(doc.fichier.path).read_bytes(), PDF)

    def test_delete_asks_first_then_removes_the_row_and_the_file(self):
        doc = self.stored_document(self.alice)
        path = doc.fichier.path
        self.as_user(self.alice)
        url = reverse("supprimer_docGD", args=[doc.pk])
        self.assertIn("Cette action est définitive", self.client.get(url).content.decode())
        self.assertTrue(FICHE_DOCUMENT.objects.filter(pk=doc.pk).exists() and Path(path).exists())
        self.assertRedirects(self.client.post(url), reverse("list_docGD"))
        self.assertFalse(FICHE_DOCUMENT.objects.filter(pk=doc.pk).exists())
        self.assertFalse(Path(path).exists())

    def test_deleting_with_a_missing_file_still_removes_the_row(self):
        doc = self.stored_document(self.alice)
        os.remove(doc.fichier.path)
        self.as_user(self.alice).post(reverse("supprimer_docGD", args=[doc.pk]))
        self.assertFalse(FICHE_DOCUMENT.objects.filter(pk=doc.pk).exists())

    def test_other_accounts_cannot_touch_a_document(self):
        doc = self.stored_document(self.alice)
        self.as_user(self.bob)
        for name in ("update_docGD", "supprimer_docGD", "telecharger_docGD"):
            url = reverse(name, args=[doc.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {"name": "pirate"}).status_code, 404)
        self.assertTrue(FICHE_DOCUMENT.objects.filter(pk=doc.pk, name="Bail Dupont").exists())

    def test_empty_state_explains_what_to_do(self):
        html = self.as_user(self.bob).get(reverse("list_docGD")).content.decode()
        self.assertIn("Aucun document", html)
        self.assertIn(reverse("add_docGD"), html)


class ClasseurTests(GedBase):
    def test_pages_use_the_shared_shell(self):
        self.as_user(self.alice)
        for name in ("index_GED", "list_classGD", "add_classGD", "list_docGD", "add_docGD"):
            with self.subTest(page=name):
                html = self.client.get(reverse(name)).content.decode()
                self.assertIn('aria-label="Navigation principale"', html)
                self.assertIn("<h1", html)

    def test_classeur_name_is_unique_per_account(self):
        self.as_user(self.alice).post(reverse("add_classGD"), {"name": "Baux"})
        again = self.client.post(reverse("add_classGD"), {"name": "Baux"})
        self.assertEqual(again.status_code, 200)
        self.assertIn("existe déjà", again.content.decode())
        self.assertEqual(self.as_user(self.bob).post(reverse("add_classGD"), {"name": "Baux"}).status_code, 302)

    def test_a_classeur_with_documents_cannot_be_deleted(self):
        classeur = FICHE_CLASSEUR.objects.create(user=self.alice, name="Baux")
        doc = self.stored_document(self.alice)
        doc.classeur = classeur
        doc.save()
        self.as_user(self.alice)
        url = reverse("supprimer_classGD", args=[classeur.pk])
        self.assertIn("contient 1 document", self.client.get(url).content.decode())
        response = self.client.post(url, follow=True)
        self.assertTrue(FICHE_CLASSEUR.objects.filter(pk=classeur.pk).exists())
        self.assertIn("contient 1 document", response.content.decode())

    def test_an_empty_classeur_is_deleted_after_confirmation(self):
        classeur = FICHE_CLASSEUR.objects.create(user=self.alice, name="Vide")
        self.as_user(self.alice)
        url = reverse("supprimer_classGD", args=[classeur.pk])
        self.assertTrue(FICHE_CLASSEUR.objects.filter(pk=classeur.pk).exists())
        self.client.get(url)
        self.assertTrue(FICHE_CLASSEUR.objects.filter(pk=classeur.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("list_classGD"))
        self.assertFalse(FICHE_CLASSEUR.objects.filter(pk=classeur.pk).exists())

    def test_edit_a_classeur(self):
        classeur = FICHE_CLASSEUR.objects.create(user=self.alice, name="Baux")
        self.as_user(self.alice)
        url = reverse("update_classGD", args=[classeur.pk])
        self.assertIn('value="Baux"', self.client.get(url).content.decode())
        self.assertRedirects(self.client.post(url, {"name": "Contrats"}), reverse("list_classGD"))
        classeur.refresh_from_db()
        self.assertEqual(classeur.name, "Contrats")
