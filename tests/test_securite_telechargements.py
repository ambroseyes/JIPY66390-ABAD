"""SEC-12 : tout téléchargement de fichier privé passe par une vue qui contrôle l'agence ET le droit de lecture, et répond en pièce jointe
au type forcé (jamais HTML ni SVG servis en ligne), `nosniff`, sans mise en cache."""
import io
import shutil
import tempfile

from django.core.files.base import ContentFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from core.models import Membre, RoleDefini
from md_etat_lieu import service as edl_service
from md_etat_lieu.models import FICHE_ELEMENT
from md_GED.models import FICHE_DOCUMENT
from md_locative import ocr
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour, membre

PDF = b"%PDF-1.4 contenu prive"


def png():
    tampon = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(tampon, "PNG")
    return tampon.getvalue()


class BaseTelechargement(BaseGraphe):
    def setUp(self):
        super().setUp()
        racine = tempfile.mkdtemp(prefix="lockimmo-sec12-")
        self.addCleanup(shutil.rmtree, racine, True)
        reglage = override_settings(PRIVATE_MEDIA_ROOT=racine)
        reglage.enable()
        self.addCleanup(reglage.disable)

    def doc(self, nom="x.pdf", contenu=PDF):
        d = make(FICHE_DOCUMENT, self.moi, name=nom)
        d.fichier.save(nom, ContentFile(contenu))
        return d

    def sans_droit_de_lecture(self):
        role = RoleDefini.objects.create(organisation=self.agence, code="vide", nom="Vide")
        user = membre("sansdroit", self.agence)
        Membre.objects.filter(user=user).update(role_agence=role)
        return user


class EnTetesTests(BaseTelechargement):
    def verifier_en_tetes(self, r, type_attendu):
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Disposition"].startswith("attachment"))
        self.assertEqual(r["Content-Type"], type_attendu)
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", r["Cache-Control"])
        self.assertIn("sandbox", r["Content-Security-Policy"])

    def test_ged_download_has_hardened_headers(self):
        self.client.force_login(self.moi)
        self.verifier_en_tetes(self.client.get(reverse("telecharger_docGD", args=[self.doc().pk])), "application/pdf")

    def test_html_and_svg_are_never_served_with_an_active_type(self):
        self.client.force_login(self.moi)
        for nom in ("piege.html", "piege.svg", "piege.xhtml"):
            with self.subTest(nom=nom):
                d = self.doc(nom, b"<script>alert(1)</script>")
                self.verifier_en_tetes(self.client.get(reverse("telecharger_docGD", args=[d.pk])), "application/octet-stream")

    def test_edl_photo_and_bail_deposit_have_hardened_headers(self):
        make(FICHE_ELEMENT, self.moi, designation="Cuisine", ordre=1)
        bail = self.bail(designation="Bail Lilas", date_debut=jour(1, 1, 2026))
        edl, _ = edl_service.preparer(self.moi, bail.pk, "entree", jour(1, 2, 2026))
        photo, _ = edl_service.ajouter_photo(self.moi, edl.pieces.get().pk, "a.png", png())
        depot = ocr.deposer(self.moi, bail.pk, "bail.pdf", PDF)[0]
        self.client.force_login(self.moi)
        self.verifier_en_tetes(self.client.get(reverse("photo_etat_lieux", args=[photo.pk])), "image/png")
        self.verifier_en_tetes(self.client.get(reverse("telecharger_depot_bail", args=[depot.pk])), "application/pdf")


class AutorisationTests(BaseTelechargement):
    def test_anonymous_other_agency_are_refused_and_reader_of_same_agency_is_served(self):
        url = reverse("telecharger_docGD", args=[self.doc().pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_a_member_whose_role_lacks_read_permission_is_refused_on_ged_download(self):
        url = reverse("telecharger_docGD", args=[self.doc().pk])
        self.client.force_login(self.sans_droit_de_lecture())
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_a_member_whose_role_lacks_read_permission_is_refused_on_edl_photo(self):
        make(FICHE_ELEMENT, self.moi, designation="Cuisine", ordre=1)
        bail = self.bail(designation="Bail Lilas", date_debut=jour(1, 1, 2026))
        edl, _ = edl_service.preparer(self.moi, bail.pk, "entree", jour(1, 2, 2026))
        photo, _ = edl_service.ajouter_photo(self.moi, edl.pieces.get().pk, "a.png", png())
        self.client.force_login(self.sans_droit_de_lecture())
        self.assertEqual(self.client.get(reverse("photo_etat_lieux", args=[photo.pk])).status_code, 403)

    def test_a_refused_read_leaves_an_audit_trace_without_content(self):
        from audit.models import Action, AuditEvent, Resultat
        d = self.doc()
        self.client.force_login(self.sans_droit_de_lecture())
        self.client.get(reverse("telecharger_docGD", args=[d.pk]))
        evenement = AuditEvent.objects.filter(action=Action.REFUS_ACCES, resultat=Resultat.REFUS).latest("pk")
        self.assertEqual(evenement.details["motif"], "lecture_non_autorisee")
        self.assertNotIn("x.pdf", str(evenement.details))
