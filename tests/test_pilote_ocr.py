"""L1 pilote, INV-05 : dépôt privé d'un bail, lecture assistée, champs incertains, correction et confirmation EXPLICITE.

Preuve avec un vrai PDF fictif généré par reportlab (couche texte : lu sans moteur externe). Un scan est déclaré « moteur absent » (aucun moteur d'OCR n'est
installé ici : le chemin Tesseract n'est testé que par contrat, avec un moteur simulé, et reste NON VÉRIFIÉ sur un vrai scan). Le bail ne change qu'à la confirmation.
"""
import datetime
import io
import shutil
import tempfile
from decimal import Decimal
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from reportlab.pdfgen import canvas

from core.machine import PermissionRefusee
from md_locative import ocr
from md_locative.models import ChampBailExtrait, DepotBail
from tests.support_graphe import BaseGraphe

LIGNES_PAGE_1 = ["CONTRAT DE LOCATION FICTIF", "Le present bail prend effet le 01/02/2026 pour une duree de trois ans.",
                 "Le bail se termine le 31/01/2029.", "Loyer mensuel hors charges : 1 250,00 EUR",
                 "Provision pour charges : 90,00 EUR", "Depot de garantie : 1 250,00 EUR"]
LIGNES_PAGE_2 = ["Conditions particulieres.", "Rappel : date de fin du bail 31 janvier 2030 (a verifier)."]


def pdf(pages, compression=1):
    tampon = io.BytesIO()
    page = canvas.Canvas(tampon, pageCompression=compression)
    for lignes in pages:
        y = 800
        for ligne in lignes:
            page.drawString(40, y, ligne)
            y -= 18
        page.showPage()
    page.save()
    return tampon.getvalue()


def png():
    from PIL import Image
    tampon = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(tampon, "PNG")
    return tampon.getvalue()


class BaseOcr(BaseGraphe):
    def setUp(self):
        super().setUp()
        racine = tempfile.mkdtemp(prefix="lockimmo-ocr-")
        self.addCleanup(shutil.rmtree, racine, True)
        reglage = override_settings(PRIVATE_MEDIA_ROOT=racine)
        reglage.enable()
        self.addCleanup(reglage.disable)
        self.bail_a = self.bail(designation="Bail Lilas", date_debut=datetime.date(2025, 1, 1), date_fin=datetime.date(2027, 12, 31),
                                loyer_mensuel=Decimal("900.00"))

    def deposer(self, octets=None, nom="bail.pdf", user=None):
        return ocr.deposer(user or self.moi, self.bail_a.pk, nom, octets if octets is not None else pdf([LIGNES_PAGE_1, LIGNES_PAGE_2]))

    def champ(self, depot, nom):
        return depot.champs.get(champ=nom)

    def recharger(self):
        self.bail_a.refresh_from_db()
        return self.bail_a


class ControleTests(BaseOcr):
    def test_a_forbidden_extension_is_refused(self):
        with self.assertRaises(ocr.DepotRefuse):
            self.deposer(b"MZ....", "virus.exe")

    def test_an_empty_file_is_refused(self):
        with self.assertRaises(ocr.DepotRefuse):
            self.deposer(b"", "vide.pdf")

    def test_a_content_that_does_not_match_the_extension_is_refused(self):
        with self.assertRaises(ocr.DepotRefuse):
            self.deposer(b"<html>pas un pdf</html>", "faux.pdf")

    def test_an_oversized_file_is_refused(self):
        with override_settings(GED_TAILLE_MAX_OCTETS=100):
            with self.assertRaises(ocr.DepotRefuse):
                self.deposer(pdf([LIGNES_PAGE_1]))

    def test_nothing_is_stored_when_the_file_is_refused(self):
        with self.assertRaises(ocr.DepotRefuse):
            self.deposer(b"", "vide.pdf")
        self.assertEqual(DepotBail.objects.count(), 0)

    def test_a_reader_cannot_deposit(self):
        with self.assertRaises(PermissionRefusee):
            self.deposer(user=self.lecteur)

    def test_a_lease_of_another_agency_is_not_found(self):
        with self.assertRaises(ocr.DepotRefuse):
            self.deposer(user=self.etranger)


class LectureTests(BaseOcr):
    def test_a_real_text_pdf_is_read_without_any_external_engine(self):
        depot, creee = self.deposer()
        self.assertTrue(creee)
        self.assertEqual((depot.statut, depot.moteur, depot.nombre_pages), (DepotBail.ANALYSE, ocr.MOTEUR_TEXTE_PDF, 2))

    def test_proposed_values_come_with_the_source_page_and_excerpt(self):
        depot, _ = self.deposer()
        debut, loyer = self.champ(depot, "date_debut"), self.champ(depot, "loyer_mensuel")
        self.assertEqual((debut.valeur_proposee, debut.page, debut.confiance), ("2026-02-01", 1, ChampBailExtrait.SURE))
        self.assertIn("01/02/2026", debut.extrait)
        self.assertEqual((loyer.valeur_proposee, loyer.page), ("1250.00", 1))
        self.assertEqual(self.champ(depot, "charges_mensuelles").valeur_proposee, "90.00")
        self.assertEqual(self.champ(depot, "depot_garantie").valeur_proposee, "1250.00")

    def test_two_different_end_dates_make_the_field_uncertain_and_keep_the_first_source(self):
        depot, _ = self.deposer()
        fin = self.champ(depot, "date_fin")
        self.assertEqual((fin.valeur_proposee, fin.page, fin.confiance), ("2029-01-31", 1, ChampBailExtrait.INCERTAIN))

    def test_default_pdf_compression_ascii85_and_flate_is_read_too(self):
        depot, _ = self.deposer(pdf([LIGNES_PAGE_1], compression=1))
        self.assertEqual(self.champ(depot, "loyer_mensuel").valeur_proposee, "1250.00")
        depot2, _ = self.deposer(pdf([LIGNES_PAGE_1 + ["Mention"]], compression=0))
        self.assertEqual(self.champ(depot2, "loyer_mensuel").valeur_proposee, "1250.00")

    def test_the_same_amount_for_rent_and_charges_is_flagged_suspect(self):
        depot, _ = self.deposer(pdf([["Loyer mensuel : 500,00 EUR", "Charges mensuelles : 500,00 EUR"]]))
        self.assertEqual(self.champ(depot, "loyer_mensuel").confiance, ChampBailExtrait.INCERTAIN)

    def test_rent_stated_without_charges_does_not_feed_the_charges_field(self):
        depot, _ = self.deposer(pdf([["Loyer mensuel hors charges de 1 000,00 EUR"]]))
        self.assertEqual(self.champ(depot, "charges_mensuelles").valeur_proposee, "")
        self.assertEqual(self.champ(depot, "charges_mensuelles").confiance, ChampBailExtrait.ABSENT)

    def test_a_pdf_without_any_pattern_gives_empty_fields_to_fill(self):
        depot, _ = self.deposer(pdf([["Rien d'utile ici"]]))
        self.assertEqual({c.confiance for c in depot.champs.all()}, {ChampBailExtrait.ABSENT})

    def test_depositing_the_same_file_twice_returns_the_first_deposit(self):
        octets = pdf([LIGNES_PAGE_1, LIGNES_PAGE_2])     # un PDF généré deux fois diffère (horodatage) : un même FICHIER est déposé deux fois
        premier, _ = self.deposer(octets)
        second, creee = self.deposer(octets)
        self.assertFalse(creee)
        self.assertEqual(second.pk, premier.pk)
        self.assertEqual(DepotBail.objects.count(), 1)
        self.assertEqual(ChampBailExtrait.objects.count(), 5)

    def test_the_file_is_kept_in_the_private_storage_with_its_fingerprint(self):
        depot, _ = self.deposer()
        self.assertEqual(len(depot.empreinte), 64)
        self.assertNotIn("bail.pdf", depot.fichier.name)
        with self.assertRaises(ValueError):
            depot.fichier.url

    def test_the_lease_is_unchanged_by_the_reading(self):
        self.deposer()
        bail = self.recharger()
        self.assertEqual((bail.date_debut, bail.date_fin, bail.loyer_mensuel, bail.depot_garantie),
                         (datetime.date(2025, 1, 1), datetime.date(2027, 12, 31), Decimal("900.00"), Decimal("0.00")))


class MoteurAbsentTests(BaseOcr):
    def test_a_scan_without_engine_is_declared_unavailable_never_simulated(self):
        with mock.patch("md_locative.ocr.moteur_ocr_disponible", return_value=False):
            depot, _ = self.deposer(png(), "scan.png")
        self.assertEqual(depot.statut, DepotBail.MOTEUR_ABSENT)
        self.assertIn("indisponible", depot.message)
        self.assertEqual({c.valeur_proposee for c in depot.champs.all()}, {""})

    def test_a_scanned_pdf_without_text_layer_is_the_same_case(self):
        sans_texte = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF"
        depot, _ = self.deposer(sans_texte, "scan.pdf")
        self.assertEqual(depot.statut, DepotBail.MOTEUR_ABSENT)

    def test_values_typed_by_hand_follow_the_same_confirmation_path(self):
        with mock.patch("md_locative.ocr.moteur_ocr_disponible", return_value=False):
            depot, _ = self.deposer(png(), "scan.png")
        champ = ocr.confirmer(self.moi, self.champ(depot, "loyer_mensuel").pk, "1 100,50")
        self.assertEqual((champ.valeur_confirmee, self.recharger().loyer_mensuel), ("1100.50", Decimal("1100.50")))

    def test_the_engine_contract_when_one_is_present_is_only_tested_with_a_simulated_engine(self):
        with mock.patch("md_locative.ocr.moteur_ocr_disponible", return_value=True), \
                mock.patch("md_locative.ocr.pages_de_l_image", return_value=[(1, "Loyer mensuel : 700,00 EUR")]):
            depot, _ = self.deposer(png(), "scan.png")
        self.assertEqual((depot.statut, depot.moteur, self.champ(depot, "loyer_mensuel").valeur_proposee), (DepotBail.ANALYSE, "tesseract", "700.00"))

    def test_an_engine_that_crashes_leaves_a_clear_failure_and_empty_fields(self):
        with mock.patch("md_locative.ocr.moteur_ocr_disponible", return_value=True), \
                mock.patch("md_locative.ocr.pages_de_l_image", side_effect=RuntimeError("secret interne")):
            depot, _ = self.deposer(png(), "scan.png")
        self.assertEqual(depot.statut, DepotBail.ECHEC)
        self.assertNotIn("secret", depot.message)


class ConfirmationTests(BaseOcr):
    def setUp(self):
        super().setUp()
        self.depot, _ = self.deposer()

    def test_the_contractual_value_is_unchanged_until_an_explicit_confirmation(self):
        self.assertEqual(self.recharger().date_fin, datetime.date(2027, 12, 31))
        self.assertEqual(self.champ(self.depot, "date_fin").statut, ChampBailExtrait.PROPOSE)

    def test_confirming_the_proposal_writes_the_lease_and_keeps_who_when_and_the_previous_value(self):
        champ = ocr.confirmer(self.moi, self.champ(self.depot, "date_debut").pk)
        self.assertEqual(self.recharger().date_debut, datetime.date(2026, 2, 1))
        self.assertEqual((champ.statut, champ.confirme_par, champ.valeur_precedente), (ChampBailExtrait.CONFIRME, self.moi, "2025-01-01"))
        self.assertIsNotNone(champ.confirme_le)

    def test_an_uncertain_field_can_be_corrected_then_confirmed(self):
        champ = ocr.confirmer(self.moi, self.champ(self.depot, "date_fin").pk, "31/01/2030")
        self.assertEqual((champ.valeur_confirmee, self.recharger().date_fin), ("2030-01-31", datetime.date(2030, 1, 31)))
        self.assertEqual(champ.valeur_proposee, "2029-01-31")      # la proposition d'origine reste consultable

    def test_a_confirmed_field_cannot_be_confirmed_twice(self):
        pk = self.champ(self.depot, "loyer_mensuel").pk
        ocr.confirmer(self.moi, pk)
        with self.assertRaises(ocr.DepotRefuse):
            ocr.confirmer(self.moi, pk, "5,00")

    def test_an_invalid_value_is_refused_and_nothing_changes(self):
        for champ, valeur in (("date_fin", "31/02/2030"), ("loyer_mensuel", "-5"), ("loyer_mensuel", "abc"), ("depot_garantie", "12,345")):
            with self.assertRaises(ocr.DepotRefuse, msg=(champ, valeur)):
                ocr.confirmer(self.moi, self.champ(self.depot, champ).pk, valeur)
        self.assertEqual(self.recharger().loyer_mensuel, Decimal("900.00"))

    def test_an_end_date_before_the_start_is_refused(self):
        with self.assertRaises(ocr.DepotRefuse):
            ocr.confirmer(self.moi, self.champ(self.depot, "date_fin").pk, "01/01/2020")
        self.assertEqual(self.recharger().date_fin, datetime.date(2027, 12, 31))

    def test_a_field_without_any_value_cannot_be_confirmed_blindly(self):
        depot, _ = self.deposer(pdf([["Rien d'utile ici"]]))
        with self.assertRaises(ocr.DepotRefuse):
            ocr.confirmer(self.moi, self.champ(depot, "loyer_mensuel").pk)

    def test_a_rejected_proposal_leaves_the_lease_untouched(self):
        champ = ocr.rejeter(self.moi, self.champ(self.depot, "loyer_mensuel").pk)
        self.assertEqual((champ.statut, self.recharger().loyer_mensuel), (ChampBailExtrait.REJETE, Decimal("900.00")))

    def test_a_reader_cannot_confirm(self):
        with self.assertRaises(PermissionRefusee):
            ocr.confirmer(self.lecteur, self.champ(self.depot, "loyer_mensuel").pk)

    def test_another_agency_cannot_confirm_or_reject_the_field(self):
        pk = self.champ(self.depot, "loyer_mensuel").pk
        with self.assertRaises(ocr.DepotRefuse):
            ocr.confirmer(self.etranger, pk)
        with self.assertRaises(ocr.DepotRefuse):
            ocr.rejeter(self.etranger, pk)
        self.assertEqual(self.recharger().loyer_mensuel, Decimal("900.00"))


class VuesTests(BaseOcr):
    def televerser(self, octets=None, nom="bail.pdf", user=None):
        self.client.force_login(user or self.moi)
        fichier = SimpleUploadedFile(nom, octets if octets is not None else pdf([LIGNES_PAGE_1, LIGNES_PAGE_2]), content_type="application/pdf")
        return self.client.post(reverse("depot_bail", args=[self.bail_a.pk]), {"fichier": fichier})

    def test_depositing_through_the_screen_redirects_to_the_review_page(self):
        reponse = self.televerser()
        depot = DepotBail.objects.get()
        self.assertRedirects(reponse, reverse("lecture_bail", args=[depot.pk]))

    def test_the_review_page_shows_page_excerpt_uncertainty_and_the_current_value(self):
        self.televerser()
        depot = DepotBail.objects.get()
        contenu = self.client.get(reverse("lecture_bail", args=[depot.pk])).content.decode()
        for attendu in ("page 1", "01/02/2026", "Incertain", "2027", "couche texte"):
            self.assertIn(attendu, contenu)

    def test_the_page_says_honestly_when_no_engine_could_read_the_file(self):
        with mock.patch("md_locative.ocr.moteur_ocr_disponible", return_value=False):
            self.televerser(png(), "scan.png")
        depot = DepotBail.objects.get()
        self.assertIn("indisponible", self.client.get(reverse("lecture_bail", args=[depot.pk])).content.decode())

    def test_confirming_through_the_screen_updates_the_lease(self):
        self.televerser()
        depot = DepotBail.objects.get()
        champ = self.champ(depot, "loyer_mensuel")
        self.client.post(reverse("confirmer_champ_bail", args=[champ.pk]), {"valeur": "1 300,00"})
        self.assertEqual(self.recharger().loyer_mensuel, Decimal("1300.00"))

    def test_a_refused_file_shows_the_reason_and_stores_nothing(self):
        reponse = self.televerser(b"MZ", "virus.exe")
        self.assertContains(reponse, "Format refusé")
        self.assertEqual(DepotBail.objects.count(), 0)

    def test_a_reader_sees_the_review_page_without_any_action(self):
        self.televerser()
        depot = DepotBail.objects.get()
        self.client.force_login(self.lecteur)
        reponse = self.client.get(reverse("lecture_bail", args=[depot.pk]))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("Confirmer", reponse.content.decode())
        champ = self.champ(depot, "loyer_mensuel")
        self.client.post(reverse("confirmer_champ_bail", args=[champ.pk]))
        self.assertEqual(self.recharger().loyer_mensuel, Decimal("900.00"))

    def test_another_agency_gets_404_on_review_download_and_confirmation(self):
        self.televerser()
        depot = DepotBail.objects.get()
        champ = self.champ(depot, "loyer_mensuel")
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.get(reverse("lecture_bail", args=[depot.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("telecharger_depot_bail", args=[depot.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("confirmer_champ_bail", args=[champ.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("depot_bail", args=[self.bail_a.pk])).status_code, 404)
        self.assertEqual(self.recharger().loyer_mensuel, Decimal("900.00"))

    def test_the_private_download_is_an_attachment_for_the_agency_only(self):
        self.televerser()
        depot = DepotBail.objects.get()
        reponse = self.client.get(reverse("telecharger_depot_bail", args=[depot.pk]))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("attachment", reponse["Content-Disposition"])
        self.assertEqual(b"".join(reponse.streaming_content)[:5], b"%PDF-")

    def test_anonymous_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(reverse("depot_bail", args=[self.bail_a.pk])).status_code, 302)

    def test_the_deposit_page_lists_formats_and_size_before_sending(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("depot_bail", args=[self.bail_a.pk])).content.decode()
        for attendu in ("PDF", "10 Mo", "valider"):
            self.assertIn(attendu, contenu)
