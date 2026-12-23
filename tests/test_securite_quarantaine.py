"""SEC-12 : quarantaine (en attente / validé / refusé) et interface antivirus (désactivée par défaut ; AUCUN moteur n'est installé sur cette machine).

Les moteurs sont ici SIMULÉS (faux serveur clamd local, faux sous-processus) : ce qui est prouvé est le contrat de l'interface et le refus par défaut
quand l'analyse échoue, pas la détection d'un vrai virus.
"""
import io
import shutil
import socket
import subprocess
import tempfile
import threading
from io import StringIO
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from PIL import Image

from audit.models import Action, AuditEvent, Resultat
from core import antivirus
from core.antivirus import Verdict
from md_etat_lieu import service as edl_service
from md_etat_lieu.models import FICHE_ELEMENT
from md_GED.models import FICHE_DOCUMENT
from md_locative import ocr
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

PDF = b"%PDF-1.4 contenu"


def png():
    tampon = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(tampon, "PNG")
    return tampon.getvalue()


def faux_clamd(reponse: bytes):
    """Serveur TCP local qui lit un flux INSTREAM jusqu'au bloc de longueur 0 puis répond `reponse`."""
    serveur = socket.socket()
    serveur.bind(("127.0.0.1", 0))
    serveur.listen(1)

    def servir():
        connexion, _ = serveur.accept()
        with connexion:
            tampon = b""
            while not tampon.endswith(b"\x00\x00\x00\x00"):
                morceau = connexion.recv(65536)
                if not morceau:
                    break
                tampon += morceau
            connexion.sendall(reponse)
        serveur.close()

    threading.Thread(target=servir, daemon=True).start()
    return serveur.getsockname()[1]


class InterfaceTests(SimpleTestCase):
    def test_disabled_by_default_and_never_claims_an_analysis(self):
        self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.NON_CONFIGURE)
        self.assertFalse(antivirus.moteur_actif())

    @override_settings(ANTIVIRUS_BACKEND="clamd", ANTIVIRUS_CLAMD_HOTE="127.0.0.1")
    def test_clamd_clean_and_infected_verdicts(self):
        with override_settings(ANTIVIRUS_CLAMD_PORT=faux_clamd(b"stream: OK\x00")):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.PROPRE)
        with override_settings(ANTIVIRUS_CLAMD_PORT=faux_clamd(b"stream: Eicar-Test-Signature FOUND\x00")):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.INFECTE)

    @override_settings(ANTIVIRUS_BACKEND="clamd", ANTIVIRUS_CLAMD_HOTE="127.0.0.1")
    def test_clamd_errors_unreachable_or_unknown_replies_are_unavailable_never_clean(self):
        with override_settings(ANTIVIRUS_CLAMD_PORT=faux_clamd(b"INSTREAM size limit exceeded. ERROR\x00")):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.INDISPONIBLE)
        with override_settings(ANTIVIRUS_CLAMD_PORT=faux_clamd(b"n'importe quoi")):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.INDISPONIBLE)
        with socket.socket() as libre:
            libre.bind(("127.0.0.1", 0))
            port = libre.getsockname()[1]
        with override_settings(ANTIVIRUS_CLAMD_PORT=port):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.INDISPONIBLE)

    @override_settings(ANTIVIRUS_BACKEND="clamscan")
    def test_clamscan_exit_codes(self):
        for code, attendu in ((0, Verdict.PROPRE), (1, Verdict.INFECTE), (2, Verdict.INDISPONIBLE), (57, Verdict.INDISPONIBLE)):
            with self.subTest(code=code), mock.patch("core.antivirus.subprocess.run", return_value=subprocess.CompletedProcess([], code)):
                self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), attendu)
        with mock.patch("core.antivirus.subprocess.run", side_effect=FileNotFoundError("clamscan")):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.INDISPONIBLE)
        with mock.patch("core.antivirus.subprocess.run", side_effect=subprocess.TimeoutExpired("clamscan", 1)):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.INDISPONIBLE)

    @override_settings(ANTIVIRUS_BACKEND="inconnu")
    def test_an_unknown_backend_is_unavailable_not_clean(self):
        self.assertEqual(antivirus.analyser(io.BytesIO(PDF)), Verdict.INDISPONIBLE)

    def test_status_from_verdict_is_fail_secure_by_default_and_configurable(self):
        for verdict, secure, attendu in ((Verdict.PROPRE, True, "valide"), (Verdict.NON_CONFIGURE, True, "valide"),
                                         (Verdict.INDISPONIBLE, True, "en_attente"), (Verdict.INDISPONIBLE, False, "valide")):
            with self.subTest(verdict=verdict, secure=secure), override_settings(ANTIVIRUS_FAIL_SECURE=secure):
                self.assertEqual(antivirus.statut_pour(verdict), attendu)
        with self.assertRaises(ValidationError):
            antivirus.statut_pour(Verdict.INFECTE)


class QuarantaineTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        racine = tempfile.mkdtemp(prefix="lockimmo-quar-")
        self.addCleanup(shutil.rmtree, racine, True)
        reglage = override_settings(PRIVATE_MEDIA_ROOT=racine)
        reglage.enable()
        self.addCleanup(reglage.disable)

    def televerser(self, nom="Doc"):
        self.client.force_login(self.moi)
        return self.client.post(reverse("add_docGD"), {"name": nom, "fichier": SimpleUploadedFile("a.pdf", PDF)})

    def test_without_an_engine_a_checked_upload_is_validated_and_downloadable(self):
        self.assertEqual(self.televerser().status_code, 302)
        document = FICHE_DOCUMENT.objects.get()
        self.assertEqual(document.statut_controle, "valide")
        self.assertEqual(self.client.get(reverse("telecharger_docGD", args=[document.pk])).status_code, 200)

    def test_an_infected_upload_is_refused_and_nothing_is_stored(self):
        with override_settings(ANTIVIRUS_BACKEND="x"), mock.patch("core.antivirus.analyser", return_value=Verdict.INFECTE):
            reponse = self.televerser()
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(FICHE_DOCUMENT.objects.exists())

    def test_an_unanalysable_upload_waits_in_quarantine_and_cannot_be_downloaded(self):
        with override_settings(ANTIVIRUS_BACKEND="x"), mock.patch("core.antivirus.analyser", return_value=Verdict.INDISPONIBLE):
            self.assertEqual(self.televerser().status_code, 302)
        document = FICHE_DOCUMENT.objects.get()
        self.assertEqual(document.statut_controle, "en_attente")
        self.assertEqual(self.client.get(reverse("telecharger_docGD", args=[document.pk])).status_code, 403)
        evenement = AuditEvent.objects.filter(action=Action.REFUS_ACCES, resultat=Resultat.REFUS).latest("pk")
        self.assertEqual(evenement.details["motif"], "fichier_non_valide")

    def test_a_refused_file_is_never_served(self):
        document = make(FICHE_DOCUMENT, self.moi, name="x")
        document.fichier.save("x.pdf", ContentFile(PDF))
        FICHE_DOCUMENT.objects.filter(pk=document.pk).update(statut_controle="refuse")
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(reverse("telecharger_docGD", args=[document.pk])).status_code, 403)

    def test_photos_and_bail_deposits_follow_the_same_rule(self):
        make(FICHE_ELEMENT, self.moi, designation="Cuisine", ordre=1)
        bail = self.bail(designation="Bail Lilas", date_debut=jour(1, 1, 2026))
        edl, _ = edl_service.preparer(self.moi, bail.pk, "entree", jour(1, 2, 2026))
        with override_settings(ANTIVIRUS_BACKEND="x"), mock.patch("core.antivirus.analyser", return_value=Verdict.INDISPONIBLE):
            photo, _ = edl_service.ajouter_photo(self.moi, edl.pieces.get().pk, "a.png", png())
            depot, _ = ocr.deposer(self.moi, bail.pk, "bail.pdf", PDF)
        self.assertEqual((photo.statut_controle, depot.statut_controle), ("en_attente", "en_attente"))
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(reverse("photo_etat_lieux", args=[photo.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("telecharger_depot_bail", args=[depot.pk])).status_code, 403)

    def test_the_review_command_validates_or_refuses_pending_files_with_the_engine_verdict(self):
        propre = make(FICHE_DOCUMENT, self.moi, name="propre")
        propre.fichier.save("p.pdf", ContentFile(PDF))
        infecte = make(FICHE_DOCUMENT, self.moi, name="infecte")
        infecte.fichier.save("i.pdf", ContentFile(PDF + b" i"))
        FICHE_DOCUMENT.objects.update(statut_controle="en_attente")

        def faux(flux):
            return Verdict.INFECTE if flux.read().endswith(b" i") else Verdict.PROPRE

        with override_settings(ANTIVIRUS_BACKEND="x"), mock.patch("core.antivirus.analyser", side_effect=faux):
            sortie = StringIO()
            call_command("analyser_fichiers_en_attente", stdout=sortie)
        self.assertEqual(FICHE_DOCUMENT.objects.get(pk=propre.pk).statut_controle, "valide")
        self.assertEqual(FICHE_DOCUMENT.objects.get(pk=infecte.pk).statut_controle, "refuse")
        self.assertNotIn("p.pdf", sortie.getvalue())

    def test_the_review_command_does_nothing_without_an_engine(self):
        document = make(FICHE_DOCUMENT, self.moi, name="x")
        document.fichier.save("x.pdf", ContentFile(PDF))
        FICHE_DOCUMENT.objects.update(statut_controle="en_attente")
        call_command("analyser_fichiers_en_attente", stdout=StringIO())
        self.assertEqual(FICHE_DOCUMENT.objects.get(pk=document.pk).statut_controle, "en_attente")

    def test_the_list_offers_no_download_link_for_a_pending_file(self):
        document = make(FICHE_DOCUMENT, self.moi, name="attente")
        document.fichier.save("x.pdf", ContentFile(PDF))
        FICHE_DOCUMENT.objects.update(statut_controle="en_attente")
        self.client.force_login(self.moi)
        page = self.client.get(reverse("list_docGD")).content.decode()
        self.assertNotIn(reverse("telecharger_docGD", args=[document.pk]), page)
        self.assertIn("En attente d&#x27;analyse", page.replace("&#39;", "&#x27;"))


class JournalEtDoubleAnalyseTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        racine = tempfile.mkdtemp(prefix="lockimmo-quar2-")
        self.addCleanup(shutil.rmtree, racine, True)
        reglage = override_settings(PRIVATE_MEDIA_ROOT=racine)
        reglage.enable()
        self.addCleanup(reglage.disable)

    @override_settings(ANTIVIRUS_BACKEND="clamscan")
    def test_every_unavailable_verdict_is_logged_with_the_error_type_only(self):
        with self.assertLogs("core.antivirus", "WARNING") as sortie, mock.patch("core.antivirus.subprocess.run", side_effect=FileNotFoundError("/chemin/secret/clamscan")):
            self.assertEqual(antivirus.analyser(io.BytesIO(PDF + b"contenu-prive")), Verdict.INDISPONIBLE)
        texte = "\n".join(sortie.output)
        self.assertIn("FileNotFoundError", texte)
        self.assertNotIn("secret", texte)
        self.assertNotIn("contenu-prive", texte)

    @override_settings(ANTIVIRUS_BACKEND="clamd", ANTIVIRUS_CLAMD_HOTE="127.0.0.1")
    def test_unknown_clamd_reply_and_unknown_backend_are_logged_too(self):
        with self.assertLogs("core.antivirus", "WARNING"), override_settings(ANTIVIRUS_CLAMD_PORT=faux_clamd(b"n'importe quoi")):
            antivirus.analyser(io.BytesIO(PDF))
        with self.assertLogs("core.antivirus", "WARNING"), override_settings(ANTIVIRUS_BACKEND="inconnu"):
            antivirus.analyser(io.BytesIO(PDF))

    def test_the_review_command_counts_unreadable_files_apart(self):
        document = make(FICHE_DOCUMENT, self.moi, name="illisible")
        document.fichier.save("x.pdf", ContentFile(PDF))
        FICHE_DOCUMENT.objects.update(statut_controle="en_attente")
        sortie = StringIO()
        with override_settings(ANTIVIRUS_BACKEND="x"), mock.patch("core.antivirus.analyser", return_value=Verdict.INDISPONIBLE), \
                mock.patch("django.db.models.fields.files.FieldFile.open", side_effect=OSError("disque")):
            call_command("analyser_fichiers_en_attente", stdout=sortie)
        self.assertIn("illisibles : 1", sortie.getvalue())
        self.assertIn("inchangés : 0", sortie.getvalue())

    def test_an_upload_is_analysed_once_not_twice(self):
        self.client.force_login(self.moi)
        with override_settings(ANTIVIRUS_BACKEND="x"), mock.patch("core.antivirus.analyser", return_value=Verdict.PROPRE) as analyse:
            self.client.post(reverse("add_docGD"), {"name": "Doc", "fichier": SimpleUploadedFile("a.pdf", PDF)})
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 1)
        self.assertEqual(analyse.call_count, 1)
