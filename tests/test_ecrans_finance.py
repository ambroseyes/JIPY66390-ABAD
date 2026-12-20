"""D-FIN-6 : écrans en lecture seule du grand livre (balance, détail d'un compte), du relevé des règlements et du rapprochement.

Chaque écran : réservé aux connectés avec le droit de lecture, limité à l'agence, période erronée ou panne de base = message lisible (jamais
une page 500), et les chiffres affichés sont exactement ceux des services (aucun calcul dans la vue).
"""
from decimal import Decimal
from unittest import mock

from django.urls import reverse

from core.pannes import MESSAGE_INDISPONIBLE
from md_cptable.grand_livre import EcritureRefuseeError, ouvrir_periode, passer_ecriture
from md_cptable.models import (
    FICHE_CLASSE_COMPTABLE,
    FICHE_COMPTE_COMPTABLE,
    FICHE_JOURNAL_COMPTABLE,
)
from md_locative.models import EcheanceLoyer
from md_locative.reglements import ReglementRefuseError, enregistrer_reglement
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

PARAMETRES = {"debut": "2026-01-01", "fin": "2026-12-31"}


class BaseEcrans(BaseGraphe):
    def setUp(self):
        super().setUp()
        classe = make(FICHE_CLASSE_COMPTABLE, self.moi)
        self.banque = make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=classe, code=512, designation="Banque")
        self.loyers = make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=classe, code=706, designation="Loyers")
        self.journal = make(FICHE_JOURNAL_COMPTABLE, self.moi)
        ouvrir_periode(self.moi, jour(1, 1), jour(12, 31))
        passer_ecriture(self.moi, self.journal, jour(6, 1), "Loyer juin",
                        [(self.banque, Decimal("125.50"), Decimal(0)), (self.loyers, Decimal(0), Decimal("125.50"))])
        self.client.force_login(self.moi)


class AccesTests(BaseEcrans):
    URLS = ("grand_livre", "releve_reglements", "rapprochement_reglements")

    def test_an_anonymous_visitor_is_sent_to_the_login(self):
        self.client.logout()
        for nom in self.URLS:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 302)

    def test_a_read_only_member_can_read_every_screen(self):
        self.client.force_login(self.lecteur)
        for nom in self.URLS:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom), PARAMETRES).status_code, 200)

    def test_only_get_is_accepted(self):
        for nom in self.URLS:
            with self.subTest(nom):
                self.assertEqual(self.client.post(reverse(nom), PARAMETRES).status_code, 405)

    def test_a_user_without_the_read_permission_gets_a_403(self):
        with mock.patch("md_cptable.views_grand_livre.peut", return_value=False), \
                mock.patch("md_locative.views_finance.peut", return_value=False):
            for nom in self.URLS:
                with self.subTest(nom):
                    self.assertEqual(self.client.get(reverse(nom), PARAMETRES).status_code, 403)


class GrandLivreTests(BaseEcrans):
    def test_the_balance_shows_the_service_figures_and_that_it_balances(self):
        reponse = self.client.get(reverse("grand_livre"), PARAMETRES)
        self.assertContains(reponse, "Banque")
        self.assertContains(reponse, "125,50")
        self.assertContains(reponse, "équilibrée")

    def test_another_agency_sees_nothing_of_this_ledger(self):
        self.client.force_login(self.etranger)
        reponse = self.client.get(reverse("grand_livre"), PARAMETRES)
        self.assertNotContains(reponse, "Banque")

    def test_an_account_detail_lists_the_lines_that_make_up_the_figure(self):
        reponse = self.client.get(reverse("detail_compte_grand_livre", args=[self.banque.pk]), PARAMETRES)
        self.assertContains(reponse, "Loyer juin")
        self.assertContains(reponse, "125,50")

    def test_the_detail_of_a_foreign_account_is_a_404(self):
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.get(reverse("detail_compte_grand_livre", args=[self.banque.pk]), PARAMETRES).status_code, 404)

    def test_a_missing_period_defaults_to_the_current_year_and_a_bad_one_is_a_message_not_an_error(self):
        self.assertEqual(self.client.get(reverse("grand_livre")).status_code, 200)
        for mauvais in ({"debut": "pas-une-date", "fin": "2026-12-31"}, {"debut": "2026-12-31", "fin": "2026-01-01"}):
            with self.subTest(mauvais):
                reponse = self.client.get(reverse("grand_livre"), mauvais)
                self.assertEqual(reponse.status_code, 200)
                self.assertContains(reponse, "période")

    def test_a_database_outage_shows_the_readable_message(self):
        with mock.patch("md_cptable.views_grand_livre.balance", side_effect=EcritureRefuseeError(MESSAGE_INDISPONIBLE)):
            reponse = self.client.get(reverse("grand_livre"), PARAMETRES)
        self.assertContains(reponse, "momentanément indisponible")


class ReglementsTests(BaseEcrans):
    def setUp(self):
        super().setUp()
        bail = self.bail()
        echeance = EcheanceLoyer.objects.create(user=self.moi, bail=bail, numero=1, date_echeance=jour(6, 1), montant=Decimal("700.00"))
        enregistrer_reglement(echeance.pk, Decimal("300.00"), jour(6, 5), "cle-ecran-1", self.moi, aujourd_hui=jour(12, 1))

    def test_the_statement_shows_collected_cancelled_and_net(self):
        reponse = self.client.get(reverse("releve_reglements"), PARAMETRES)
        self.assertContains(reponse, "300,00")
        self.assertContains(reponse, "Encaissé")

    def test_the_reconciliation_screen_is_empty_when_everything_matches_and_lists_a_gap(self):
        self.assertContains(self.client.get(reverse("rapprochement_reglements")), "Aucun écart")
        EcheanceLoyer.objects.filter(user=self.moi).update(montant_regle=Decimal("500.00"))
        reponse = self.client.get(reverse("rapprochement_reglements"))
        self.assertContains(reponse, "500,00")

    def test_a_database_outage_shows_the_readable_message_on_both_screens(self):
        with mock.patch("md_locative.views_finance.releve", side_effect=ReglementRefuseError(MESSAGE_INDISPONIBLE)):
            self.assertContains(self.client.get(reverse("releve_reglements"), PARAMETRES), "momentanément indisponible")
        with mock.patch("md_locative.views_finance.rapprocher", side_effect=ReglementRefuseError(MESSAGE_INDISPONIBLE)):
            self.assertContains(self.client.get(reverse("rapprochement_reglements")), "momentanément indisponible")

    def test_an_inverted_period_is_a_message(self):
        reponse = self.client.get(reverse("releve_reglements"), {"debut": "2026-12-31", "fin": "2026-01-01"})
        self.assertContains(reponse, "période")


class PanneReelleDeBaseTests(BaseEcrans):
    """Une vraie `OperationalError` (pas une erreur métier simulée) sous chaque écran : message lisible, jamais de page 500, détail non divulgué."""

    def test_a_real_database_error_inside_each_service_is_translated_by_the_service_and_shown(self):
        from django.db import OperationalError
        panne = OperationalError("detail-secret-de-base")
        cas = (("md_cptable.grand_livre.LigneEcriture.objects", "grand_livre", None),
               ("md_locative.reglements.MouvementLoyer.objects", "releve_reglements", None),
               ("md_locative.reglements.EcheanceLoyer.objects", "rapprochement_reglements", None))
        for cible, nom, _ in cas:
            with self.subTest(nom), mock.patch(cible) as objets, self.assertLogs(level="ERROR"):
                objets.filter.side_effect = panne
                objets.all.side_effect = panne   # le périmètre d'agence part de `.all()` : la panne doit se déclarer aussi par là
                reponse = self.client.get(reverse(nom), PARAMETRES)
            self.assertContains(reponse, "momentanément indisponible")
            self.assertNotContains(reponse, "detail-secret-de-base")

    def test_the_account_lookup_of_the_detail_screen_translates_a_real_error_into_a_503_with_the_readable_message(self):
        from django.db import OperationalError
        with mock.patch("md_cptable.views_grand_livre.FICHE_COMPTE_COMPTABLE.objects") as objets, self.assertLogs(level="ERROR"):
            objets.filter.side_effect = OperationalError("detail-secret-de-base")
            reponse = self.client.get(reverse("detail_compte_grand_livre", args=[self.banque.pk]), PARAMETRES)
        self.assertContains(reponse, "momentanément indisponible", status_code=503)
        self.assertNotContains(reponse, "detail-secret-de-base", status_code=503)
