"""SEC-12 : contrôles à l'envoi au-delà de la signature : bombes d'images et d'archives, macros, JavaScript des PDF, fichiers chiffrés, noms."""
import io
import struct
import zipfile
import zlib
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image

from core import controle_contenu
from core.controle_contenu import controler_contenu
from md_GED.validators import valider_fichier

PDF = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n"
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64


def zip_de(entrees, compression=zipfile.ZIP_DEFLATED):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", compression) as archive:
        for nom, contenu in entrees:
            archive.writestr(nom, contenu)
    return tampon.getvalue()


def docx(*en_plus):
    return zip_de([("[Content_Types].xml", "<x/>"), ("word/document.xml", "<w/>"), *en_plus])


def png_declare(largeur, hauteur):
    """PNG minimal dont seul l'en-tête déclare une taille immense (aucun pixel réel : sert à tester le refus AVANT décodage)."""
    def bloc(type_, donnees):
        return struct.pack(">I", len(donnees)) + type_ + donnees + struct.pack(">I", zlib.crc32(type_ + donnees))
    ihdr = struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", ihdr) + bloc(b"IDAT", zlib.compress(b"\x00")) + bloc(b"IEND", b"")


def refuse(extension, octets):
    with_error = False
    try:
        controler_contenu(io.BytesIO(octets), extension)
    except ValidationError:
        with_error = True
    return with_error


class ImagesTests(SimpleTestCase):
    def test_an_image_declaring_a_huge_pixel_count_is_refused_before_decoding(self):
        self.assertTrue(refuse("png", png_declare(30000, 30000)))

    def test_a_png_that_is_only_a_signature_is_not_an_image(self):
        self.assertTrue(refuse("png", b"\x89PNG\r\n\x1a\n" + b"0" * 16))

    def test_a_real_small_image_is_accepted(self):
        tampon = io.BytesIO()
        Image.new("RGB", (40, 30), "white").save(tampon, "PNG")
        self.assertFalse(refuse("png", tampon.getvalue()))


class ArchivesTests(SimpleTestCase):
    def test_declared_decompressed_size_is_bounded(self):
        bombe = zip_de([("[Content_Types].xml", "<x/>"), ("word/document.xml", "<w/>"), ("word/gros.bin", b"\x00" * 3_000_000)], zipfile.ZIP_STORED)
        self.assertFalse(refuse("docx", bombe))                         # témoin : sous la limite réelle
        with mock.patch.object(controle_contenu, "ZIP_DECOMPRESSE_MAX", 1_000_000):
            self.assertTrue(refuse("docx", bombe))

    def test_an_extreme_compression_ratio_is_refused(self):
        bombe = docx(("word/gros.bin", b"\x00" * 60_000_000))
        self.assertTrue(refuse("docx", bombe))

    def test_office_macros_are_refused(self):
        self.assertTrue(refuse("docx", docx(("word/vbaProject.bin", b"x"))))
        self.assertTrue(refuse("xlsx", zip_de([("[Content_Types].xml", "<x/>"), ("xl/workbook.xml", "<w/>"), ("xl/vbaProject.bin", b"x")])))
        odt = zip_de([("mimetype", "application/vnd.oasis.opendocument.text"), ("content.xml", "<c/>"), ("Scripts/python/x.py", "x")], zipfile.ZIP_STORED)
        self.assertTrue(refuse("odt", odt))

    def test_an_encrypted_entry_cannot_be_analysed_and_is_refused(self):
        brut = bytearray(docx())
        for marque in (b"PK\x03\x04", b"PK\x01\x02"):                    # bit 0 des drapeaux : entrée chiffrée
            decalage = 6 if marque == b"PK\x03\x04" else 8
            position = brut.find(marque)
            while position != -1:
                brut[position + decalage] |= 1
                position = brut.find(marque, position + 4)
        self.assertTrue(refuse("docx", bytes(brut)))

    def test_a_clean_office_document_is_still_accepted(self):
        self.assertFalse(refuse("docx", docx()))


class ContenusActifsTests(SimpleTestCase):
    def test_pdf_javascript_launch_and_embedded_files_are_refused(self):
        for actif in (b"/JavaScript", b"/JS (app.alert(1))", b"/Launch", b"/EmbeddedFile", b"/RichMedia", b"/AA << /O 1 0 R >>"):
            with self.subTest(actif=actif):
                self.assertTrue(refuse("pdf", PDF + actif))

    def test_obfuscated_pdf_names_are_normalised_before_the_scan(self):
        self.assertTrue(refuse("pdf", PDF + b"/J#61vaScript"))

    def test_an_encrypted_pdf_is_refused_because_it_cannot_be_analysed(self):
        self.assertTrue(refuse("pdf", PDF + b"/Encrypt 5 0 R"))

    def test_a_clean_pdf_is_accepted(self):
        self.assertFalse(refuse("pdf", PDF))

    def test_legacy_office_macros_are_refused(self):
        self.assertTrue(refuse("doc", OLE + b"_VBA_PROJECT_CUR"))
        self.assertTrue(refuse("xls", OLE + "VBA".encode("utf-16-le")))
        self.assertFalse(refuse("doc", OLE))


class NomsTests(SimpleTestCase):
    def test_control_characters_and_path_parts_in_the_sent_name_are_refused(self):
        for nom in ("bail\x00.pdf", "bail\x07.pdf", "dir\\bail.pdf", "bail\n.pdf", "bail\x7f.pdf"):
            with self.subTest(nom=repr(nom)):
                fichier = SimpleUploadedFile("bail.pdf", PDF)
                fichier.name = nom
                with self.assertRaises(ValidationError):
                    valider_fichier(fichier)

    def test_a_normal_name_is_accepted(self):
        valider_fichier(SimpleUploadedFile("Bail Dupont é.pdf", PDF))


class AutresPointsDEnvoiTests(SimpleTestCase):
    def test_ocr_photo_and_logo_entry_points_refuse_control_characters_in_the_name(self):
        from md_etat_lieu.forms import PhotoForm
        from md_locative import ocr
        tampon = io.BytesIO()
        Image.new("RGB", (8, 8), "white").save(tampon, "PNG")
        with self.assertRaises(ocr.DepotRefuse):
            ocr.controler_fichier("bail\x00.pdf", PDF)
        fichier = SimpleUploadedFile("a.png", tampon.getvalue())
        fichier.name = "a\x07.png"
        formulaire = PhotoForm({}, {"photo": fichier})
        self.assertFalse(formulaire.is_valid())


def pdf_binaire(graine, octets):
    """PDF plausible : en-tête, objet de flux dont le contenu est pseudo-aléatoire (compressé), pied. Généré à l'exécution, aucune donnée réelle."""
    import random
    contenu = random.Random(graine).randbytes(octets)
    return (b"%PDF-1.7\n1 0 obj\n<< /Length " + str(octets).encode() + b" /Filter /FlateDecode >>\nstream\n") + contenu + b"\nendstream\nendobj\ntrailer\n<< /Root 1 0 R >>\n%EOF\n"


class PdfBinairesTests(SimpleTestCase):
    def test_binary_pdfs_of_several_megabytes_are_accepted_on_many_seeds(self):
        for megaoctets in (1, 5, 9):
            for graine in range(8):
                with self.subTest(mo=megaoctets, graine=graine):
                    self.assertFalse(refuse("pdf", pdf_binaire(graine, megaoctets * 1024 * 1024)))

    def test_markers_inside_a_stream_are_not_taken_for_active_content(self):
        flux = b"%PDF-1.7\n1 0 obj\n<< /Length 30 >>\nstream\n/JS /AA /Launch /JavaScript\nendstream\nendobj\n"
        self.assertFalse(refuse("pdf", flux))

    def test_active_markers_outside_streams_are_still_refused_even_after_a_stream(self):
        base = pdf_binaire(1, 4096)
        for actif in (b"/JavaScript", b"/JS (x)", b"/Launch", b"/EmbeddedFile", b"/RichMedia", b"/AA << >>", b"/OpenAction 5 0 R", b"/Encrypt 5 0 R"):
            with self.subTest(actif=actif):
                self.assertTrue(refuse("pdf", base + b"2 0 obj << " + actif + b" >> endobj\n"))
                self.assertTrue(refuse("pdf", b"%PDF-1.7\n2 0 obj << " + actif + b" >> endobj\n" + base[9:]))

    def test_refusal_messages_name_the_cause_without_exploitable_detail(self):
        cas = (("pdf", PDF + b"/JavaScript", "contenu actif"), ("pdf", PDF + b"/Encrypt 5 0 R", "protégé"),
               ("docx", docx(("word/vbaProject.bin", b"x")), "macros"), ("png", png_declare(30000, 30000), "mégapixels"),
               ("docx", zip_de([("[Content_Types].xml", "<x/>"), ("word/document.xml", "<w/>"), ("word/g.bin", b"\x00" * 5_000_000)]), "décompress"))
        for extension, octets, mot in cas:
            with self.subTest(mot=mot):
                with mock.patch.object(controle_contenu, "ZIP_TAUX_SEUIL", 1000), self.assertRaises(ValidationError) as contexte:
                    controler_contenu(io.BytesIO(octets), extension)
                message = contexte.exception.messages[0]
                self.assertIn(mot, message)
                self.assertNotIn("JavaScript", message)
                self.assertNotIn("vbaProject", message)


class PillowGlobalTests(SimpleTestCase):
    def test_importing_the_content_control_does_not_change_the_global_pillow_limit(self):
        self.assertEqual(Image.MAX_IMAGE_PIXELS, 89478485)
