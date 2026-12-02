"""UI-1 : le tableau de bord présente des indicateurs RÉELLEMENT calculés sur les données de l'agence, chacun menant à un écran où agir.

Définitions (chacune testée) : biens suivis = biens cités par une fiche de l'agence ; baux en cours = début passé et fin absente ou à venir ;
baux à échéance = fin dans les 90 jours ; loyers en retard = échéance passée et non soldée, montant restant exact ; loyers réglés ce mois-ci =
échéances dont le dernier règlement date de ce mois ; sinistres ouverts ; travaux en retard = non terminés et fin dépassée ; anomalies = contrôles de gravité
haute ; biens sans document. Ne figurent PAS : tâches et alertes de maintenance (aucun écran pour agir dessus : une information non actionnable).
"""
import datetime
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import resolve, reverse

from annonces.home import construire_accueil
from annonces.indicateurs import construire_indicateurs
from core.models import Membre
from md_locative.models import EcheanceLoyer, FICHE_BIEN_LOCATIVE_locat
from tests.factories import make
from tests.support_graphe import BaseGraphe

AUJOURDHUI = datetime.date(2026, 12, 15)


def jour(mois, quantieme, annee=2026):
    return datetime.date(annee, mois, quantieme)


class Base(BaseGraphe):
    def indicateurs(self, user=None):
        return {i.cle: i for i in construire_indicateurs(user or self.moi, AUJOURDHUI)}

    def echeance(self, bail, montant, regle, echeance, dernier_reglement=None, owner=None):
        return make(EcheanceLoyer, owner or self.moi, bail=bail, montant=Decimal(montant), montant_regle=Decimal(regle),
                    date_echeance=echeance, date_dernier_reglement=dernier_reglement)


class PatrimoineEtOccupationTests(Base):
    def test_properties_followed_are_those_cited_by_a_record_of_the_agency(self):
        autre = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.dossier()
        self.dossier(bien=autre)
        make(FICHE_BIEN_LOCATIVE_locat, self.moi)  # jamais cité : non suivi
        self.dossier(owner=self.etranger, bien=make(FICHE_BIEN_LOCATIVE_locat, self.moi))
        self.assertEqual(self.indicateurs()["biens_suivis"].valeur, 2)

    def test_running_leases_need_a_past_start_and_no_end_or_a_future_end(self):
        self.bail(designation="en cours", date_debut=jour(1, 1), date_fin=jour(12, 31))
        self.bail(designation="sans fin", date_debut=jour(1, 1), date_fin=None)
        self.bail(designation="dernier jour", date_debut=jour(1, 1), date_fin=AUJOURDHUI)
        self.bail(designation="futur", date_debut=jour(12, 20), date_fin=jour(12, 31, 2027))
        self.bail(designation="fini", date_debut=jour(1, 1), date_fin=jour(11, 30))
        self.bail(designation="sans début", date_debut=None, date_fin=None)
        self.assertEqual(self.indicateurs()["baux_en_cours"].valeur, 3)

    def test_leases_ending_within_ninety_days_are_counted_with_inclusive_bounds(self):
        self.bail(designation="a", date_debut=jour(1, 1), date_fin=AUJOURDHUI)
        self.bail(designation="b", date_debut=jour(1, 1), date_fin=AUJOURDHUI + datetime.timedelta(days=90))
        self.bail(designation="c", date_debut=jour(1, 1), date_fin=AUJOURDHUI + datetime.timedelta(days=91))
        self.bail(designation="d", date_debut=jour(1, 1), date_fin=None)
        indicateur = self.indicateurs()["baux_a_echeance"]
        self.assertEqual(indicateur.valeur, 2)
        self.assertEqual(indicateur.niveau, "attention")

    def test_nothing_ending_soon_is_reassuring_rather_than_alarming(self):
        self.assertEqual(self.indicateurs()["baux_a_echeance"].niveau, "ok")


class FinancesTests(Base):
    def test_late_rents_count_the_unsettled_past_installments_with_the_exact_remaining_amount(self):
        bail = self.bail()
        self.echeance(bail, "500.00", "200.00", jour(11, 5))      # reste 300,00
        self.echeance(bail, "100.10", "0.00", jour(12, 1))        # reste 100,10
        self.echeance(bail, "500.00", "500.00", jour(10, 5))       # soldée : jamais en retard
        self.echeance(bail, "500.00", "0.00", jour(12, 31))        # à venir
        self.echeance(bail, "500.00", "0.00", AUJOURDHUI)          # le jour même : pas en retard
        indicateur = self.indicateurs()["loyers_en_retard"]
        self.assertEqual(indicateur.valeur, 2)
        self.assertEqual(indicateur.montant, Decimal("400.10"))
        self.assertEqual(indicateur.niveau, "alerte")

    def test_without_late_rent_the_indicator_says_zero_and_is_green(self):
        indicateur = self.indicateurs()["loyers_en_retard"]
        self.assertEqual((indicateur.valeur, indicateur.montant, indicateur.niveau), (0, Decimal("0.00"), "ok"))

    def test_rents_settled_this_month_sum_the_installments_whose_last_payment_is_this_month(self):
        bail = self.bail()
        self.echeance(bail, "500.00", "500.00", jour(12, 5), dernier_reglement=jour(12, 6))
        self.echeance(bail, "300.20", "100.10", jour(12, 7), dernier_reglement=jour(12, 14))
        self.echeance(bail, "500.00", "500.00", jour(11, 5), dernier_reglement=jour(11, 28))
        self.echeance(bail, "500.00", "500.00", jour(9, 5), dernier_reglement=jour(12, 6, 2025))
        self.assertEqual(self.indicateurs()["loyers_regles_mois"].montant, Decimal("600.10"))

    def test_other_agencies_money_never_counts(self):
        bail_etranger = self.bail(owner=self.etranger)
        self.echeance(bail_etranger, "900.00", "0.00", jour(11, 1), owner=self.etranger)
        self.echeance(bail_etranger, "900.00", "900.00", jour(12, 1), dernier_reglement=jour(12, 2), owner=self.etranger)
        indicateurs = self.indicateurs()
        self.assertEqual((indicateurs["loyers_en_retard"].valeur, indicateurs["loyers_regles_mois"].montant), (0, Decimal("0.00")))
        self.assertEqual(self.indicateurs(self.etranger)["loyers_en_retard"].montant, Decimal("900.00"))


class ActivitesTests(Base):
    def test_open_claims_and_late_works_are_counted_with_their_rules(self):
        self.sinistre(statut="ouvert")
        self.sinistre(statut="ouvert")
        self.sinistre(statut="fermer")
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(12, 1))
        self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=jour(12, 1))
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=AUJOURDHUI)
        indicateurs = self.indicateurs()
        self.assertEqual(indicateurs["sinistres_ouverts"].valeur, 2)
        self.assertEqual(indicateurs["travaux_en_retard"].valeur, 1)
        self.assertEqual(indicateurs["travaux_en_retard"].niveau, "alerte")

    def test_only_high_severity_data_anomalies_are_counted_as_actions_to_take(self):
        self.bail(designation="orphelin", adresse="adresse inconnue")   # haute : contrat sans bien
        self.document(name="orphelin")                                    # moyenne : pas comptée ici
        self.dossier()                                                     # cite le bien : « 12 rue des Lilas »
        indicateur = self.indicateurs()["anomalies_donnees"]
        self.assertEqual(indicateur.valeur, 1)
        self.assertEqual(indicateur.niveau, "attention")

    def test_properties_without_any_document_are_counted_and_a_document_removes_them(self):
        self.dossier()
        self.assertEqual(self.indicateurs()["biens_sans_document"].valeur, 1)
        self.document(bien=self.bien)
        self.assertEqual(self.indicateurs()["biens_sans_document"].valeur, 0)


class DroitsEtCoherenceTests(Base):
    def test_a_visitor_a_missing_user_and_a_user_without_agency_get_no_indicator(self):
        self.dossier()
        Membre.objects.filter(user=self.collegue).delete()
        for qui in (AnonymousUser(), None, self.collegue):
            self.assertEqual(construire_indicateurs(qui, AUJOURDHUI), ())

    def test_a_reader_sees_the_indicators_of_the_agency(self):
        self.dossier()
        self.assertEqual(self.indicateurs(self.lecteur)["biens_suivis"].valeur, 1)

    def test_another_agency_sees_none_of_my_data(self):
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
        self.sinistre(statut="ouvert")
        indicateurs = self.indicateurs(self.etranger)
        for cle in ("biens_suivis", "sinistres_ouverts", "travaux_en_retard"):
            self.assertEqual(indicateurs[cle].valeur, 0, cle)

    def test_every_indicator_is_explained_and_leads_to_a_real_screen(self):
        self.dossier()
        indicateurs = construire_indicateurs(self.moi, AUJOURDHUI)
        self.assertEqual(len({i.cle for i in indicateurs}), len(indicateurs))
        for i in indicateurs:
            with self.subTest(indicateur=i.cle):
                self.assertTrue(i.libelle and i.detail)
                self.assertIn(i.niveau, {"neutre", "ok", "attention", "alerte"})
                resolve(i.url.split("?")[0])

    def test_nothing_that_cannot_be_acted_on_is_shown(self):
        cles = {i.cle for i in construire_indicateurs(self.moi, AUJOURDHUI)}
        self.assertEqual(cles & {"taches", "alertes_maintenance"}, set())

    def test_the_number_of_queries_does_not_depend_on_the_amount_of_data(self):
        def mesure(n):
            for i in range(n):
                bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation=f"Immeuble {n}-{i}")
                self.dossier(bien=bien, statut="en_cours", date_deb=jour(1, 1), date_fin=jour(6, 1))
                self.sinistre(bien=bien, statut="ouvert")
                bail = self.bail(designation=f"Bail {n}-{i}", adresse=f"Immeuble {n}-{i}", date_debut=jour(1, 1), date_fin=jour(12, 31))
                self.echeance(bail, "100.00", "0.00", jour(11, 1))
            with CaptureQueriesContext(connection) as contexte:
                construire_indicateurs(self.moi, AUJOURDHUI)
            return len(contexte)
        self.assertEqual(mesure(2), mesure(60))


class AccueilTests(Base):
    def test_the_home_object_carries_the_indicators(self):
        self.dossier()
        self.assertEqual(construire_accueil(self.moi, AUJOURDHUI).indicateurs, construire_indicateurs(self.moi, AUJOURDHUI))

    def test_the_home_page_shows_each_indicator_as_a_link_with_its_value_and_the_exact_amount(self):
        self.dossier()
        self.echeance(self.bail(), "500.00", "200.00", jour(11, 5))
        self.client.force_login(self.moi)
        html = self.client.get(reverse("index_annones")).content.decode()
        self.assertIn("Vue d'ensemble", html)
        self.assertIn(reverse("liste_relances"), html)
        self.assertIn("300,00", html)
        self.assertIn('aria-labelledby="titre-indicateurs"', html)

    def test_a_new_account_without_data_sees_the_onboarding_not_empty_indicators(self):
        self.client.force_login(self.moi)
        html = self.client.get(reverse("index_annones")).content.decode()
        self.assertNotIn("Vue d'ensemble", html)
        self.assertIn("Ajouter un mandat", html)
