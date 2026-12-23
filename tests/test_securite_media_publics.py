"""SEC-12 : `/media/` (service des médias en DEBUG) ne sert QUE les logos publics (`extranet/`) : aucun autre fichier de MEDIA_ROOT, aucun contenu actif."""
import importlib
import shutil
import tempfile
from pathlib import Path

from django.test import Client, SimpleTestCase, override_settings
from django.urls import clear_url_caches, resolve

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16


class MediaPublicsTests(SimpleTestCase):
    def setUp(self):
        self.racine = tempfile.mkdtemp(prefix="lockimmo-media-")
        self.addCleanup(shutil.rmtree, self.racine, True)
        for chemin, contenu in (("extranet/logo.png", PNG), ("extranet/piege.html", b"<script>1</script>"), ("extranet/piege.svg", b"<svg onload=1/>"),
                                ("sinistre/01-01-2026/photo.png", PNG), ("secret.txt", b"secret")):
            fichier = Path(self.racine) / chemin
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_bytes(contenu)
        reglage = override_settings(MEDIA_ROOT=self.racine, DEBUG=True, ROOT_URLCONF="src.urls")
        reglage.enable()
        import src.urls
        importlib.reload(src.urls)
        clear_url_caches()
        self.addCleanup(lambda: (importlib.reload(src.urls), clear_url_caches()))
        self.addCleanup(reglage.disable)      # LIFO : la remise des réglages précède le rechargement des routes

    def test_the_media_route_is_the_restricted_view_not_the_generic_static_server(self):
        self.assertEqual(resolve("/media/extranet/logo.png").func.__module__, "core.media_publics")

    def test_only_public_logos_are_served_with_a_forced_image_type(self):
        reponse = Client().get("/media/extranet/logo.png")
        self.assertEqual((reponse.status_code, reponse["Content-Type"], reponse["X-Content-Type-Options"]), (200, "image/png", "nosniff"))

    def test_everything_else_under_media_root_is_not_served(self):
        for chemin in ("sinistre/01-01-2026/photo.png", "secret.txt", "extranet/piege.html", "extranet/piege.svg", "extranet/inexistant.png"):
            with self.subTest(chemin=chemin):
                self.assertEqual(Client().get(f"/media/{chemin}").status_code, 404)

    def test_path_traversal_is_refused(self):
        for chemin in ("extranet/../secret.txt", "extranet/%2e%2e/secret.txt", "extranet/..%2fsecret.txt"):
            with self.subTest(chemin=chemin):
                self.assertEqual(Client().get(f"/media/{chemin}").status_code, 404)
