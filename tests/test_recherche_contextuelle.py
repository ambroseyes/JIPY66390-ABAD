"""PIG-2 : recherches contextualisées sur les données réelles de l'agence. Chaque question de la mission est traitée comme les données
la permettent ; une question sans donnée pour y répondre (budget de travaux) est volontairement absente, pas simulée.
"""
import datetime

from django.contrib.auth.models import AnonymousUser

from core.recherche import (baux_arrivant_a_echeance, biens_avec_incidents_recurrents, biens_du_prestataire, biens_sans_document,
                            rechercher)
from md_locative.models import FICHE_BIEN_LOCATIVE_locat
from tests.factories import make
from tests.support_graphe import AUJOURDHUI, BaseGraphe, jour


class BauxTests(BaseGraphe):
    def test_leases_ending_inside_the_window_are_listed_soonest_first_and_the_boundaries_are_inclusive(self):
        tard = self.bail(designation="Tard", date_debut=jour(1, 1), date_fin=AUJOURDHUI + datetime.timedelta(days=90))
        tot = self.bail(designation="Tôt", date_debut=jour(1, 1), date_fin=AUJOURDHUI)
        self.bail(designation="Trop tard", date_debut=jour(1, 1), date_fin=AUJOURDHUI + datetime.timedelta(days=91))
        self.bail(designation="Déjà fini", date_debut=jour(1, 1), date_fin=AUJOURDHUI - datetime.timedelta(days=1))
        self.assertEqual([b.pk for b in baux_arrivant_a_echeance(self.moi, AUJOURDHUI)], [tot.pk, tard.pk])

    def test_the_window_is_a_parameter_and_open_ended_leases_are_never_listed(self):
        proche = self.bail(date_debut=jour(1, 1), date_fin=AUJOURDHUI + datetime.timedelta(days=10))
        self.bail(date_debut=jour(1, 1), date_fin=None)
        self.assertEqual([b.pk for b in baux_arrivant_a_echeance(self.moi, AUJOURDHUI, jours=15)], [proche.pk])
        self.assertEqual(baux_arrivant_a_echeance(self.moi, AUJOURDHUI, jours=5), [])

    def test_another_agency_and_anonymous_see_none(self):
        self.bail(date_debut=jour(1, 1), date_fin=AUJOURDHUI)
        self.assertEqual(baux_arrivant_a_echeance(self.etranger, AUJOURDHUI), [])
        self.assertEqual(baux_arrivant_a_echeance(AnonymousUser(), AUJOURDHUI), [])
        self.assertEqual(len(baux_arrivant_a_echeance(self.collegue, AUJOURDHUI)), 1)


class IncidentsRecurrentsTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.plomberie, self.electricite = self.type_incident("Plomberie"), self.type_incident("Électricité")

    def fuite(self, date, bien=None, type_=None, owner=None):
        return self.sinistre(owner=owner, bien=bien, date=date, type_incident=type_ or self.plomberie)

    def test_a_property_with_repeated_incidents_of_the_same_type_inside_the_window_is_found_with_its_incidents(self):
        a, b = self.fuite(jour(3, 1)), self.fuite(jour(9, 1))
        self.fuite(jour(10, 1), type_=self.electricite)
        (r,) = biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI)
        self.assertEqual((r.bien, r.type_incident, r.nombre), (self.bien, "Plomberie", 2))
        self.assertEqual({s.pk for s in r.sinistres}, {a.pk, b.pk})

    def test_below_the_minimum_or_outside_the_window_nothing_is_reported(self):
        self.fuite(jour(9, 1))
        self.fuite(AUJOURDHUI - datetime.timedelta(days=400))
        self.assertEqual(biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI), [])
        self.assertEqual(len(biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI, minimum=1)), 1)

    def test_the_type_filter_matches_by_name_without_case_sensitivity(self):
        self.fuite(jour(3, 1))
        self.fuite(jour(9, 1))
        self.assertEqual(len(biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI, type_contient="PLOMB")), 1)
        self.assertEqual(biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI, type_contient="toiture"), [])

    def test_incidents_of_two_different_properties_are_not_added_together(self):
        autre = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.fuite(jour(3, 1))
        self.fuite(jour(9, 1), bien=autre)
        self.assertEqual(biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI), [])

    def test_incidents_of_another_agency_never_count_toward_mine(self):
        self.fuite(jour(3, 1))
        self.fuite(jour(9, 1), owner=self.etranger)
        self.assertEqual(biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI), [])
        self.assertEqual(biens_avec_incidents_recurrents(self.etranger, aujourd_hui=AUJOURDHUI), [])


class PrestataireTests(BaseGraphe):
    def test_properties_of_a_supplier_come_with_the_stored_reason(self):
        f = self.fournisseur()
        autre_bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.devis(self.dossier(), f)
        self.demande_avis(self.dossier(bien=autre_bien), f)
        sinistre = self.sinistre()
        self.artisan(self.dossier(), sinistre, f)
        resultat = {lien.bien.pk: set(lien.sources) for lien in biens_du_prestataire(self.moi, f)}
        self.assertEqual(resultat, {self.bien.pk: {"devis", "artisan"}, autre_bien.pk: {"demande_avis"}})

    def test_another_supplier_other_agencies_and_anonymous_give_nothing(self):
        f, autre = self.fournisseur(), self.fournisseur("Autre")
        self.devis(self.dossier(owner=self.etranger), f)
        self.devis(self.dossier(), autre)
        self.assertEqual(biens_du_prestataire(self.moi, f), [])
        self.assertEqual(biens_du_prestataire(AnonymousUser(), autre), [])
        self.assertEqual(biens_du_prestataire(self.moi, None), [])


class SansDocumentTests(BaseGraphe):
    def test_properties_used_by_the_agency_without_any_document_are_listed_honestly_as_such(self):
        avec = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.dossier(bien=avec)
        self.document(bien=avec)
        self.dossier()
        self.assertEqual(biens_sans_document(self.moi), [self.bien])

    def test_a_document_of_another_agency_does_not_count_and_unused_properties_are_not_listed(self):
        self.dossier()
        self.document(owner=self.etranger, bien=self.bien)
        propre = make(FICHE_BIEN_LOCATIVE_locat, self.moi)    # L1 : un bien de l'agence sans aucun document est listé (il n'a pas de document)
        self.assertEqual(biens_sans_document(self.moi), [self.bien, propre])
        self.assertEqual(biens_sans_document(self.etranger), [])


class RechercheLibreTests(BaseGraphe):
    def test_a_term_finds_matching_records_of_every_kind_in_the_agency_only(self):
        self.dossier(designation="Réfection toiture Lilas")
        self.bail(designation="Bail Lilas")
        prop = self.proprietaire(name="Mme Lilas", adress="1 rue X")
        self.document(name="Contrat lilas.pdf", bien=self.bien)
        f = self.fournisseur("Couverture Lilas")
        self.devis(self.dossier(), f)
        self.proprietaire(owner=self.etranger, name="M. Lilas Étranger")
        resultats = rechercher(self.moi, "lilas")
        self.assertEqual({r.categorie for r in resultats["biens"]}, {"biens"})
        self.assertEqual([r.objet_id for r in resultats["proprietaires"]], [str(prop.pk)])
        for categorie in ("biens", "dossiers", "baux", "documents", "fournisseurs"):
            with self.subTest(categorie=categorie):
                self.assertTrue(resultats[categorie], categorie)
        self.assertNotIn("Étranger", " ".join(r.libelle for lot in resultats.values() for r in lot))

    def test_a_property_of_another_agency_nobody_cites_is_never_found(self):
        make(FICHE_BIEN_LOCATIVE_locat, self.etranger, designation="Villa secrète")
        self.assertEqual(rechercher(self.moi, "secrète")["biens"], [])

    def test_an_own_property_is_found_even_when_no_record_cites_it(self):   # L1 : un bien appartient à une agence
        make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="Villa secrète")
        self.assertEqual(len(rechercher(self.moi, "secrète")["biens"]), 1)

    def test_too_short_or_empty_terms_return_nothing_and_anonymous_gets_nothing(self):
        self.dossier()
        for terme in ("", " ", "a", None):
            self.assertEqual(sum(len(v) for v in rechercher(self.moi, terme).values()), 0)
        self.assertEqual(sum(len(v) for v in rechercher(AnonymousUser(), "lilas").values()), 0)

    def test_each_category_is_capped(self):
        for i in range(8):
            self.proprietaire(name=f"Martin {i}")
        self.assertEqual(len(rechercher(self.moi, "martin", limite=5)["proprietaires"]), 5)

    def test_special_characters_are_taken_literally(self):
        self.proprietaire(name="100% Martin")
        self.assertEqual(len(rechercher(self.moi, "100%")["proprietaires"]), 1)
        self.assertEqual(rechercher(self.moi, "' OR 1=1 --")["proprietaires"], [])


class VolumeTests(BaseGraphe):
    def _requetes(self, n):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        f = self.fournisseur(f"Fournisseur {n}")
        for i in range(n):
            bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation=f"Résidence {n}-{i}")
            dossier = self.dossier(bien=bien)
            self.devis(dossier, f)
            self.sinistre(bien=bien, type_incident=self.type_incident("Plomberie"), date=jour(9, 1))
            self.bail(designation=f"Bail {n}-{i}", date_debut=jour(1, 1), date_fin=AUJOURDHUI)
            self.proprietaire(name=f"Résidence propriétaire {n}-{i}")
        with CaptureQueriesContext(connection) as c:
            baux_arrivant_a_echeance(self.moi, AUJOURDHUI)
            biens_sans_document(self.moi)
            biens_du_prestataire(self.moi, f)
            biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI, minimum=1)
            rechercher(self.moi, "résidence")
        return len(c)

    def test_queries_do_not_grow_with_the_amount_of_data(self):
        self.assertEqual(self._requetes(3), self._requetes(120))
