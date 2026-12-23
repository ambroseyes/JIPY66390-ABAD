"""SEC-12 (SEC-11 du dossier) : un envoi trop gros est refusé AVANT d'être reçu en entier (413), au proxy et dans l'application."""
from pathlib import Path

from django.test import Client, SimpleTestCase, override_settings

RACINE = Path(__file__).resolve().parent.parent


class ProxyTests(SimpleTestCase):
    def test_every_caddyfile_caps_the_request_body(self):
        for chemin in ("deploy/local/Caddyfile", "deploy/demo/Caddyfile"):
            with self.subTest(chemin=chemin):
                texte = (RACINE / chemin).read_text(encoding="utf-8")
                self.assertRegex(texte, r"request_body\s*\{\s*max_size\s+\d+MB\s*\}")


@override_settings(GED_TAILLE_MAX_OCTETS=1000)
class ApplicationTests(SimpleTestCase):
    def envoyer(self, taille_annoncee, type_contenu="multipart/form-data; boundary=x", methode="post"):
        return getattr(Client(), methode)("/XXL-IMMO/md_GED/docsGD/ajouter", data=b"--x--", content_type=type_contenu, CONTENT_LENGTH=str(taille_annoncee))

    def test_an_oversized_multipart_body_is_refused_before_parsing(self):
        self.assertEqual(self.envoyer(50_000_000).status_code, 413)

    def test_a_malformed_content_length_on_a_multipart_body_is_refused(self):
        self.assertEqual(self.envoyer("abc").status_code, 400)

    def test_a_normal_sized_body_passes_through_to_the_application(self):
        self.assertNotIn(self.envoyer(5).status_code, (400, 413))

    def test_other_content_types_are_not_concerned(self):
        self.assertNotEqual(self.envoyer(50_000_000, "application/x-www-form-urlencoded").status_code, 413)
