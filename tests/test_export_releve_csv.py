"""INV-19 : export CSV du relevé des règlements.

L'export dit exactement ce que dit l'écran : mêmes lignes, mêmes totaux, calculés par le service `releve` (aucun calcul dans la vue ni dans
l'export). Il est limité à l'agence, réservé aux connectés avec le droit de lecture, et neutralise les formules de tableur.
"""
import csv
import io
from decimal import Decimal
from unittest import mock

from django.urls import reverse

from core.pannes import MESSAGE_INDISPONIBLE
from md_locative.models import EcheanceLoyer
from md_locative.reglements import (
    ReglementRefuseError,
    ReleveInvalide,
    annuler_reglement,
    enregistrer_reglement,
    releve,
)
from tests.support_graphe import BaseGraphe, jour

PERIODE = {"debut": "2026-01-01", "fin": "2026-12-31"}
URL = "releve_reglements_csv"
SEPARATEUR = ";"
ETIQUETTES_TOTAUX = ("Total encaissé", "Total annulé", "Net")


def lire(reponse):
    """Les lignes du CSV, sans l'en-tête. Le BOM est retiré : il sert à Excel, pas aux données."""
    texte = reponse.content.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(texte), delimiter=SEPARATEUR))


def separer(lignes):
    """(en-tête, lignes de règlement, totaux par étiquette)."""
    en_tete, corps = lignes[0], lignes[1:]
    totaux = {ligne[0]: ligne for ligne in corps if ligne and ligne[0] in ETIQUETTES_TOTAUX}
    mouvements = [ligne for ligne in corps if ligne and ligne[0] not in ETIQUETTES_TOTAUX]
    return en_tete, mouvements, totaux


class BaseExport(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.echeance = EcheanceLoyer.objects.create(user=self.moi, bail=self.bail(), numero=1, date_echeance=jour(6, 1), montant=Decimal("700.00"))
        self.premier = enregistrer_reglement(self.echeance.pk, Decimal("300.00"), jour(6, 5), "cle-export-1", self.moi, aujourd_hui=jour(12, 1))
        self.second = enregistrer_reglement(self.echeance.pk, Decimal("125.50"), jour(6, 20), "cle-export-2", self.moi, aujourd_hui=jour(12, 1))
        self.client.force_login(self.moi)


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
    def test_it_is_a_downloadable_utf8_csv_named_after_the_period(self):
        reponse = self.client.get(reverse(URL), PERIODE)
        self.assertEqual(reponse["Content-Type"], "text/csv; charset=utf-8")
        self.assertEqual(reponse["Content-Disposition"], 'attachment; filename="releve-reglements-2026-01-01-2026-12-31.csv"')
        self.assertTrue(reponse.content.startswith(b"\xef\xbb\xbf"), "le BOM permet à Excel de lire les accents")

    def test_it_has_one_row_per_journal_line_and_the_figures_of_the_service(self):
        _, mouvements, totaux = separer(lire(self.client.get(reverse(URL), PERIODE)))
        attendu = releve(self.moi, jour(1, 1), jour(12, 31))
        self.assertEqual(len(mouvements), len(attendu.lignes))
        self.assertEqual(Decimal(totaux["Total encaissé"][-1]), attendu.encaisse)
        self.assertEqual(Decimal(totaux["Total annulé"][-1]), attendu.annule)
        self.assertEqual(Decimal(totaux["Net"][-1]), attendu.net)
        self.assertEqual(attendu.net, Decimal("425.50"))

    def test_the_totals_are_exactly_the_sum_of_the_exported_rows(self):
        annuler_reglement(self.premier.mouvement.pk, "Chèque rejeté", self.moi)
        en_tete, mouvements, totaux = separer(lire(self.client.get(reverse(URL), PERIODE)))
        colonne_montant, colonne_sens = en_tete.index("Montant (EUR)"), en_tete.index("Sens")
        encaisse = sum((Decimal(m[colonne_montant]) for m in mouvements if m[colonne_sens] == "Règlement"), Decimal("0.00"))
        annule = sum((Decimal(m[colonne_montant]) for m in mouvements if m[colonne_sens] == "Annulation"), Decimal("0.00"))
        self.assertEqual(Decimal(totaux["Total encaissé"][-1]), encaisse)
        self.assertEqual(Decimal(totaux["Total annulé"][-1]), annule)
        self.assertEqual(Decimal(totaux["Net"][-1]), encaisse - annule)
        self.assertEqual(annule, Decimal("300.00"))

    def test_amounts_keep_two_decimals_and_dates_are_iso(self):
        en_tete, mouvements, _ = separer(lire(self.client.get(reverse(URL), PERIODE)))
        montants = {m[en_tete.index("Montant (EUR)")] for m in mouvements}
        self.assertEqual(montants, {"300.00", "125.50"})
        self.assertEqual({m[en_tete.index("Date de valeur")] for m in mouvements}, {"2026-06-05", "2026-06-20"})

    def test_the_period_limits_the_rows_like_the_screen(self):
        _, mouvements, totaux = separer(lire(self.client.get(reverse(URL), {"debut": "2026-06-10", "fin": "2026-06-30"})))
        self.assertEqual(len(mouvements), 1)
        self.assertEqual(Decimal(totaux["Net"][-1]), Decimal("125.50"))

    def test_the_screen_and_the_export_show_the_same_net(self):
        net = releve(self.moi, jour(1, 1), jour(12, 31)).net
        self.assertContains(self.client.get(reverse("releve_reglements"), PERIODE), f"{net}".replace(".", ","))
        _, _, totaux = separer(lire(self.client.get(reverse(URL), PERIODE)))
        self.assertEqual(Decimal(totaux["Net"][-1]), net)

    def test_an_empty_period_gives_a_header_and_zero_totals(self):
        _, mouvements, totaux = separer(lire(self.client.get(reverse(URL), {"debut": "2025-01-01", "fin": "2025-12-31"})))
        self.assertEqual(mouvements, [])
        self.assertEqual(Decimal(totaux["Net"][-1]), Decimal("0.00"))


class IsolationEtSecuriteTests(BaseExport):
    def test_another_agency_exports_none_of_these_lines(self):
        self.client.force_login(self.etranger)
        _, mouvements, totaux = separer(lire(self.client.get(reverse(URL), PERIODE)))
        self.assertEqual(mouvements, [])
        self.assertEqual(Decimal(totaux["Net"][-1]), Decimal("0.00"))

    def test_a_cell_starting_like_a_formula_is_neutralised(self):
        self.echeance.bail.designation = '=HYPERLINK("http://exemple.invalide","cliquez")'
        self.echeance.bail.save()
        en_tete, mouvements, _ = separer(lire(self.client.get(reverse(URL), PERIODE)))
        for ligne in mouvements:
            self.assertTrue(ligne[en_tete.index("Bail")].startswith("'="), ligne)

    def test_every_text_cell_starting_with_a_formula_sign_is_neutralised(self):
        from md_locative.export_releve import cellule_sure
        for signe in ("=", "+", "-", "@", "\t", "\r"):
            with self.subTest(signe=repr(signe)):
                self.assertEqual(cellule_sure(f"{signe}1+1"), f"'{signe}1+1")
        self.assertEqual(cellule_sure("Bail du 12 rue des Lilas"), "Bail du 12 rue des Lilas")


class ErreursTests(BaseExport):
    def test_an_invalid_period_is_a_400_with_a_readable_message(self):
        reponse = self.client.get(reverse(URL), {"debut": "2026-12-31", "fin": "2026-01-01"})
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("période", reponse.content.decode())

    def test_a_malformed_date_is_a_400(self):
        self.assertEqual(self.client.get(reverse(URL), {"debut": "pas-une-date"}).status_code, 400)

    def test_a_database_outage_is_a_503_with_the_readable_message(self):
        with mock.patch("md_locative.views_finance.releve", side_effect=ReglementRefuseError(MESSAGE_INDISPONIBLE)):
            reponse = self.client.get(reverse(URL), PERIODE)
        self.assertEqual(reponse.status_code, 503)
        self.assertIn("momentanément indisponible", reponse.content.decode())


class EntreeInvalideDuServiceTests(BaseExport):
    """D-R-06 : une entrée invalide qui atteint le service n'est jamais présentée comme une panne (503)."""

    def test_the_service_raises_a_distinct_error_for_an_inverted_period_and_an_unknown_nature(self):
        for appel in ({"debut": jour(12, 31, 2026), "fin": jour(1, 1, 2026)}, {"debut": jour(1, 1, 2026), "fin": jour(12, 31, 2026), "sens": "x"}):
            with self.assertRaises(ReleveInvalide):
                releve(self.moi, **appel)

    def test_an_invalid_input_raised_by_the_service_is_a_400_without_retry_after(self):
        with mock.patch("md_locative.views_finance.releve", side_effect=ReleveInvalide("La période est inversée : le début suit la fin.")):
            reponse = self.client.get(reverse(URL), PERIODE)
        self.assertEqual(reponse.status_code, 400)
        self.assertNotIn("Retry-After", reponse.headers)

    def test_an_unknown_lease_is_a_404_without_retry_after(self):
        reponse = self.client.get(reverse(URL), {**PERIODE, "bail": 999999})
        self.assertEqual(reponse.status_code, 404)
        self.assertNotIn("Retry-After", reponse.headers)
        self.assertIn("Bail introuvable", reponse.content.decode())


class EncodageTests(BaseExport):
    def test_a_value_that_cannot_be_encoded_is_a_readable_500_and_is_logged(self):
        impossible = UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")
        with mock.patch("md_locative.views_finance.csv_du_releve", side_effect=impossible), \
                self.assertLogs("md_locative.views_finance", level="ERROR") as journal:
            reponse = self.client.get(reverse(URL), PERIODE)
        self.assertEqual(reponse.status_code, 500)
        self.assertEqual(reponse["Content-Type"], "text/plain; charset=utf-8")
        self.assertIn("ne peut pas être exporté", reponse.content.decode())
        self.assertNotIn("surrogates", reponse.content.decode(), "aucun détail technique dans la réponse")
        self.assertTrue(any("surrogates" in ligne for ligne in journal.output), "le détail va au journal")


class LienTests(BaseExport):
    def test_the_screen_offers_the_export_for_the_displayed_period(self):
        reponse = self.client.get(reverse("releve_reglements"), PERIODE)
        self.assertContains(reponse, f'{reverse(URL)}?debut=2026-01-01&amp;fin=2026-12-31')
