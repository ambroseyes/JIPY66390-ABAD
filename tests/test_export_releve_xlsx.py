"""INV-19 : export Excel (.xlsx) du relevé des règlements.

Même exigence que le CSV : l'export dit exactement ce que dit l'écran (lignes et totaux du service `releve`). En plus : les montants sont de
vrais nombres, les dates de vraies dates, et un texte qui ressemble à une formule reste du texte.
"""
import io
from datetime import date
from decimal import Decimal
from unittest import mock

from django.urls import reverse
from openpyxl import load_workbook

from core.pannes import MESSAGE_INDISPONIBLE
from md_locative.reglements import ReglementRefuseError, annuler_reglement, releve
from tests.support_graphe import jour
from tests.test_export_releve_csv import BaseExport

PERIODE = {"debut": "2026-01-01", "fin": "2026-12-31"}
URL = "releve_reglements_xlsx"
TYPE_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ETIQUETTES_TOTAUX = ("Total encaissé", "Total annulé", "Net")


def feuille(reponse):
    classeur = load_workbook(io.BytesIO(reponse.content))  # sans data_only : une formule resterait visible comme texte « =… »
    return classeur.active


def separer(ws):
    lignes = [[cellule.value for cellule in ligne] for ligne in ws.iter_rows()]
    en_tete, corps = lignes[0], lignes[1:]
    totaux = {ligne[0]: ligne for ligne in corps if ligne[0] in ETIQUETTES_TOTAUX}
    mouvements = [ligne for ligne in corps if ligne[0] not in ETIQUETTES_TOTAUX]
    return en_tete, mouvements, totaux


class AccesTests(BaseExport):
    def test_an_anonymous_visitor_is_sent_to_the_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse(URL), PERIODE).status_code, 302)

    def test_a_read_only_member_can_export(self):
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(reverse(URL), PERIODE).status_code, 200)

    def test_only_get_is_accepted(self):
        self.assertEqual(self.client.post(reverse(URL), PERIODE).status_code, 405)

    def test_a_user_without_the_read_permission_gets_a_403(self):
        with mock.patch("md_locative.views_finance.peut", return_value=False):
            self.assertEqual(self.client.get(reverse(URL), PERIODE).status_code, 403)


class ContenuTests(BaseExport):
    def test_it_is_a_downloadable_workbook_named_after_the_period(self):
        reponse = self.client.get(reverse(URL), PERIODE)
        self.assertEqual(reponse["Content-Type"], TYPE_XLSX)
        self.assertEqual(reponse["Content-Disposition"], 'attachment; filename="releve-reglements-2026-01-01-2026-12-31.xlsx"')

    def test_it_has_one_row_per_journal_line_and_the_figures_of_the_service(self):
        _, mouvements, totaux = separer(feuille(self.client.get(reverse(URL), PERIODE)))
        attendu = releve(self.moi, jour(1, 1), jour(12, 31))
        self.assertEqual(len(mouvements), len(attendu.lignes))
        self.assertEqual(Decimal(str(totaux["Total encaissé"][-1])), attendu.encaisse)
        self.assertEqual(Decimal(str(totaux["Total annulé"][-1])), attendu.annule)
        self.assertEqual(Decimal(str(totaux["Net"][-1])), attendu.net)

    def test_amounts_are_real_numbers_and_dates_are_real_dates(self):
        en_tete, mouvements, totaux = separer(feuille(self.client.get(reverse(URL), PERIODE)))
        colonne_montant, colonne_date = en_tete.index("Montant (EUR)"), en_tete.index("Date de valeur")
        for ligne in mouvements:
            self.assertIsInstance(ligne[colonne_montant], (int, float, Decimal), ligne)
            self.assertIsInstance(ligne[colonne_date], date, ligne)
        self.assertEqual({ligne[colonne_montant] for ligne in mouvements}, {300, 125.5})
        self.assertIsInstance(totaux["Net"][-1], (int, float, Decimal))

    def test_the_totals_match_the_exported_rows_and_the_csv(self):
        annuler_reglement(self.premier.mouvement.pk, "Chèque rejeté", self.moi)
        en_tete, mouvements, totaux = separer(feuille(self.client.get(reverse(URL), PERIODE)))
        colonne_montant, colonne_sens = en_tete.index("Montant (EUR)"), en_tete.index("Sens")
        encaisse = sum((Decimal(str(m[colonne_montant])) for m in mouvements if m[colonne_sens] == "Règlement"), Decimal("0.00"))
        annule = sum((Decimal(str(m[colonne_montant])) for m in mouvements if m[colonne_sens] == "Annulation"), Decimal("0.00"))
        self.assertEqual(Decimal(str(totaux["Total encaissé"][-1])), encaisse)
        self.assertEqual(Decimal(str(totaux["Total annulé"][-1])), annule)
        self.assertEqual(Decimal(str(totaux["Net"][-1])), encaisse - annule)
        csv_net = self.client.get(reverse("releve_reglements_csv"), PERIODE).content.decode("utf-8-sig").splitlines()[-1].split(";")[-1]
        self.assertEqual(Decimal(csv_net), Decimal(str(totaux["Net"][-1])))

    def test_the_period_limits_the_rows_like_the_screen(self):
        _, mouvements, totaux = separer(feuille(self.client.get(reverse(URL), {"debut": "2026-06-10", "fin": "2026-06-30"})))
        self.assertEqual(len(mouvements), 1)
        self.assertEqual(Decimal(str(totaux["Net"][-1])), Decimal("125.5"))


class SecuriteTests(BaseExport):
    def test_another_agency_exports_none_of_these_lines(self):
        self.client.force_login(self.etranger)
        _, mouvements, totaux = separer(feuille(self.client.get(reverse(URL), PERIODE)))
        self.assertEqual(mouvements, [])
        self.assertEqual(totaux["Net"][-1], 0)

    def test_a_text_that_looks_like_a_formula_stays_text(self):
        formule = '=HYPERLINK("http://exemple.invalide","cliquez")'
        self.echeance.bail.designation = formule
        self.echeance.bail.save()
        ws = feuille(self.client.get(reverse(URL), PERIODE))
        en_tete, mouvements, _ = separer(ws)
        colonne_bail = en_tete.index("Bail")
        self.assertTrue(all(ligne[colonne_bail] == formule for ligne in mouvements))
        for ligne in ws.iter_rows(min_row=2):
            cellule = ligne[colonne_bail]
            if cellule.value == formule:
                self.assertEqual(cellule.data_type, "s", "une cellule de type formule serait exécutée par Excel")


class ErreursTests(BaseExport):
    def test_an_invalid_period_is_a_400_with_a_readable_message(self):
        reponse = self.client.get(reverse(URL), {"debut": "2026-12-31", "fin": "2026-01-01"})
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("période", reponse.content.decode())

    def test_a_database_outage_is_a_503_with_the_readable_message(self):
        with mock.patch("md_locative.views_finance.releve", side_effect=ReglementRefuseError(MESSAGE_INDISPONIBLE)):
            reponse = self.client.get(reverse(URL), PERIODE)
        self.assertEqual(reponse.status_code, 503)
        self.assertIn("momentanément indisponible", reponse.content.decode())

    def test_a_character_forbidden_in_a_workbook_is_a_readable_500_and_is_logged(self):
        """Cas réel, sans simulation : un caractère de contrôle saisi dans une désignation est accepté en base mais interdit dans un .xlsx."""
        self.echeance.bail.designation = "Bail\x07piégé"
        self.echeance.bail.save()
        with self.assertLogs("md_locative.views_finance", level="ERROR"):
            reponse = self.client.get(reverse(URL), PERIODE)
        self.assertEqual(reponse.status_code, 500)
        self.assertIn("ne peut pas être exporté", reponse.content.decode())
        self.assertEqual(self.client.get(reverse("releve_reglements_csv"), PERIODE).status_code, 200, "le CSV, lui, passe")


class LienTests(BaseExport):
    def test_the_screen_offers_the_excel_export_for_the_displayed_period(self):
        reponse = self.client.get(reverse("releve_reglements"), PERIODE)
        self.assertContains(reponse, f'{reverse(URL)}?debut=2026-01-01&amp;fin=2026-12-31')
