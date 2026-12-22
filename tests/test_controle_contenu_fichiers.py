"""SEC-11 : le CONTENU d'un fichier envoyé doit correspondre à son extension (octets magiques). Fichiers fabriqués en mémoire, jamais de vrai document."""
import io
import shutil
import tempfile
import zipfile
from html import unescape

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from core.controle_contenu import MESSAGE_CONTENU, controler_contenu
from md_GED.models import FICHE_DOCUMENT
from md_GED.validators import valider_fichier
from md_etat_lieu.forms import PhotoForm
from md_extranet.forms import ExtranetForm
from md_locative import ocr

OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64
PDF = b"%PDF-1.4 fictif"


def zip_de(entrees, premier=None):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_STORED) as archive:
        for nom, contenu in entrees:
            archive.writestr(nom, contenu)
    return tampon.getvalue()


def image(format_="PNG"):
    tampon = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(tampon, format_)
    return tampon.getvalue()


DOCX = zip_de([("[Content_Types].xml", "<x/>"), ("word/document.xml", "<w/>")])
XLSX = zip_de([("[Content_Types].xml", "<x/>"), ("xl/workbook.xml", "<w/>")])
ODT = zip_de([("mimetype", "application/vnd.oasis.opendocument.text"), ("content.xml", "<c/>")])
ODS = zip_de([("mimetype", "application/vnd.oasis.opendocument.spreadsheet"), ("content.xml", "<c/>")])

VALIDES = {
    "pdf": PDF, "png": image("PNG"), "jpg": image("JPEG"), "jpeg": image("JPEG"), "doc": OLE, "xls": OLE,
    "docx": DOCX, "xlsx": XLSX, "odt": ODT, "ods": ODS,
    "txt": "Bonjour é à ç".encode(), "csv": "a;b\n1;2\n".encode("cp1252") + "é".encode("cp1252"),
}
CONTREFACONS = {
    "pdf": (b"<html><script>x</script></html>", b"MZ\x90\x00\x03"),
    "png": (PDF, b"<html>"), "jpg": (image("PNG"), b"MZ"), "jpeg": (b"GIF89a", b"MZ"),
    "doc": (PDF, b"MZ"), "xls": (DOCX, b"<html>"),
    "docx": (XLSX, zip_de([("evil.exe", "MZ")]), PDF, zip_de([("../[Content_Types].xml", ""), ("word/a", "")])),
    "xlsx": (DOCX, zip_de([("run.sh", "#!/bin/sh")])),
    "odt": (ODS, zip_de([("content.xml", "<c/>"), ("mimetype", "application/vnd.oasis.opendocument.text")]), DOCX),
    "ods": (ODT, zip_de([("a.exe", "MZ")])),
    "txt": (b"abc\x00def", b"MZ\x90\x00\x03\x00"), "csv": (b"a;b\x00\x01\x02",),
}


class ControleContenuTests(SimpleTestCase):
    def test_every_allowed_type_is_accepted(self):
        for extension, octets in VALIDES.items():
            with self.subTest(extension=extension):
                controler_contenu(io.BytesIO(octets), extension)

    def test_every_forgery_is_refused_with_the_clear_message(self):
        for extension, fausses in CONTREFACONS.items():
            for octets in fausses:
                with self.subTest(extension=extension, debut=octets[:8]), self.assertRaisesMessage(ValidationError, MESSAGE_CONTENU):
                    controler_contenu(io.BytesIO(octets), extension)

    def test_an_empty_file_is_refused(self):
        with self.assertRaisesMessage(ValidationError, "vide"):
            controler_contenu(io.BytesIO(b""), "pdf")

    def test_a_corrupt_zip_and_an_unknown_extension_are_refused(self):
        for extension, octets in (("docx", b"PK\x03\x04 pas une archive"), ("exe", b"MZ"), ("zip", DOCX)):
            with self.subTest(extension=extension), self.assertRaises(ValidationError):
                controler_contenu(io.BytesIO(octets), extension)

    def test_the_cursor_is_back_at_zero_and_the_read_is_bounded(self):
        class Espion(io.BytesIO):
            lus = []

            def read(self, taille=-1):
                Espion.lus.append(taille)
                return super().read(taille)

        for extension, octets in (("pdf", PDF + b"x" * 100000), ("docx", DOCX), ("txt", b"a" * 100000)):
            Espion.lus = []
            flux = Espion(octets)
            controler_contenu(flux, extension)
            self.assertEqual(flux.tell(), 0, extension)
            self.assertNotIn(-1, Espion.lus, extension)
            self.assertNotIn(None, Espion.lus, extension)
        flux = io.BytesIO(b"MZ")
        with self.assertRaises(ValidationError):
            controler_contenu(flux, "pdf")
        self.assertEqual(flux.tell(), 0)


class PointsDEnvoiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def test_ged_validator_refuses_a_fake_pdf_and_accepts_a_real_one(self):
        valider_fichier(SimpleUploadedFile("a.pdf", PDF))
        for nom, octets in (("a.pdf", b"<html>"), ("b.docx", PDF), ("c.png", b"MZ")):
            with self.subTest(nom=nom), self.assertRaisesMessage(ValidationError, MESSAGE_CONTENU):
                valider_fichier(SimpleUploadedFile(nom, octets))

    @override_settings(GED_TAILLE_MAX_OCTETS=2000)
    def test_ged_upload_view_refuses_an_html_renamed_pdf(self):
        racine = tempfile.mkdtemp(prefix="xxl-ctrl-")
        self.addCleanup(shutil.rmtree, racine, True)
        with override_settings(PRIVATE_MEDIA_ROOT=racine):
            self.client.force_login(self.alice)
            reponse = self.client.post(reverse("add_docGD"), {"name": "Faux", "fichier": SimpleUploadedFile("faux.pdf", b"<html>x</html>")})
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(MESSAGE_CONTENU, unescape(reponse.content.decode()))
        self.assertFalse(FICHE_DOCUMENT.objects.exists())

    def test_ged_model_field_carries_the_validator_so_conformite_pieces_are_covered(self):
        from md_conformite.forms import PieceEcheanceForm
        validateurs = FICHE_DOCUMENT._meta.get_field("fichier").validators
        self.assertIn(valider_fichier, validateurs)
        self.assertEqual(PieceEcheanceForm.Meta.model, FICHE_DOCUMENT)
        self.assertEqual(PieceEcheanceForm.Meta.fields, ["name", "fichier"])

    def test_bail_deposit_refuses_forged_content(self):
        for nom, octets in (("bail.pdf", b"<html>"), ("scan.png", PDF), ("scan.jpg", b"MZ")):
            with self.subTest(nom=nom), self.assertRaisesMessage(ocr.DepotRefuse, MESSAGE_CONTENU):
                ocr.controler_fichier(nom, octets)
        self.assertEqual(ocr.controler_fichier("bail.pdf", PDF), "pdf")
        self.assertEqual(ocr.controler_fichier("scan.JPEG", image("JPEG")), "jpg")
        with self.assertRaisesMessage(ocr.DepotRefuse, "vide"):
            ocr.controler_fichier("bail.pdf", b"")

    def test_etat_des_lieux_photo_form_refuses_forged_and_foreign_types(self):
        def formulaire(nom, octets):
            return PhotoForm({}, {"photo": SimpleUploadedFile(nom, octets)})

        self.assertTrue(formulaire("p.png", image("PNG")).is_valid())
        self.assertTrue(formulaire("p.jpg", image("JPEG")).is_valid())
        faux = formulaire("p.png", b"<html>")
        self.assertFalse(faux.is_valid())
        self.assertIn(MESSAGE_CONTENU, faux.errors["photo"])
        self.assertFalse(formulaire("p.pdf", PDF).is_valid())

    def test_extranet_logo_refuses_a_forged_png_and_keeps_a_real_one(self):
        champs = ExtranetForm.base_fields
        self.assertIn("image_logo", champs)
        form = ExtranetForm.__new__(ExtranetForm)
        form.cleaned_data = {"image_logo": SimpleUploadedFile("logo.png", b"<html>")}
        with self.assertRaisesMessage(ValidationError, MESSAGE_CONTENU):
            form.clean_image_logo()
        reel = SimpleUploadedFile("logo.png", image("PNG"))
        form.cleaned_data = {"image_logo": reel}
        self.assertIs(form.clean_image_logo(), reel)
