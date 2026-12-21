"""PIG-2 : qualité des données. Chaque anomalie est un FAIT lu dans les fiches de l'agence (jamais une supposition), avec la fiche en cause, sa
gravité et la raison. Lecture seule ; bornée à l'agence ; le nombre de requêtes ne dépend pas du volume.
"""
from django.contrib.auth.models import AnonymousUser

from core.qualite_donnees import analyser_qualite
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_locative.models import FICHE_BIEN_LOCATIVE_locat
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make
from tests.support_graphe import AUJOURDHUI, BaseGraphe, jour


class Base(BaseGraphe):
    def codes(self, user=None):
        return [a.code for a in analyser_qualite(user or self.moi, aujourd_hui=AUJOURDHUI)]

    def anomalies(self, code, user=None):
        return [a for a in analyser_qualite(user or self.moi, aujourd_hui=AUJOURDHUI) if a.code == code]


class ContratsEtDocumentsTests(Base):
    def test_a_lease_whose_address_matches_no_property_of_the_agency_is_reported(self):
        self.dossier()
        sans_bien = self.bail(adresse="9 impasse inconnue")
        self.bail(adresse="12 RUE des lilas")
        (a,) = self.anomalies("contrat_sans_bien")
        self.assertEqual((a.objet_id, a.objet_type, a.gravite), (str(sans_bien.pk), sans_bien._meta.label_lower, "haute"))

    def test_a_lease_is_not_matched_to_a_property_only_another_agency_uses(self):
        self.bien.delete()      # L1 : un bien est à une agence ; le bien de la fixture (agence A) rapprocherait ce bail de lui-même
        bien_etranger = make(FICHE_BIEN_LOCATIVE_locat, self.etranger, designation="12 rue des Lilas")
        self.dossier(owner=self.etranger, bien=bien_etranger)
        bail = self.bail()
        self.assertEqual([a.objet_id for a in self.anomalies("contrat_sans_bien")], [str(bail.pk)])

    def test_a_document_attached_to_nothing_is_reported_but_not_one_attached_to_a_property(self):
        orphelin = self.document(name="Scan sans rattachement")
        self.document(name="Diagnostic", bien=self.bien)
        (a,) = self.anomalies("document_orphelin")
        self.assertEqual((a.objet_id, a.libelle_objet), (str(orphelin.pk), "Scan sans rattachement"))

    def test_works_file_without_property_and_loan_without_any_attachment_are_reported(self):
        d = make(FICHE_DOSSIER_TRAVAUX, self.moi, bien=None)
        p = make(FICHE_PRET_IMMOBILIER, self.moi, bien=None)
        self.dossier()
        self.pret()
        self.assertEqual([a.objet_id for a in self.anomalies("dossier_sans_bien")], [str(d.pk)])
        self.assertEqual([a.objet_id for a in self.anomalies("pret_sans_rattachement")], [str(p.pk)])


class PersonnesEtDoublonsTests(Base):
    def test_an_owner_without_address_is_incomplete_and_a_complete_one_is_not(self):
        incomplet = self.proprietaire(name="Sans adresse", adress="")
        self.proprietaire(name="Complet", adress="1 rue X")
        (a,) = self.anomalies("proprietaire_incomplet")
        self.assertEqual(a.objet_id, str(incomplet.pk))
        self.assertIn("adresse", a.detail)

    def test_two_owners_with_the_same_name_in_the_agency_are_a_duplicate_group_listing_every_identifier(self):
        a1, a2 = self.proprietaire(name="Jean  DUPONT"), self.proprietaire(owner=self.collegue, name="jean dupont")
        self.proprietaire(name="Marie Autre")
        (a,) = self.anomalies("doublon_proprietaire")
        self.assertEqual(a.objet_id, str(min(a1.pk, a2.pk)))
        self.assertIn(str(a1.pk), a.detail)
        self.assertIn(str(a2.pk), a.detail)

    def test_the_same_name_in_another_agency_is_not_a_duplicate(self):
        self.proprietaire(name="Jean Dupont")
        self.proprietaire(owner=self.etranger, name="Jean Dupont")
        self.assertEqual(self.anomalies("doublon_proprietaire"), [])

    def test_two_property_rows_with_the_same_name_both_used_by_the_agency_are_a_duplicate(self):
        # Depuis B, deux biens de même nom ne coexistent plus dans une agence : le doublon qui reste est un bien ORPHELIN (sans agence, hérité de la reprise) que l'agence cite.
        jumeau = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="12 RUE des Lilas", organisation=None)
        self.dossier()
        self.dossier(bien=jumeau)
        (a,) = self.anomalies("doublon_bien")
        self.assertIn(str(self.bien.pk), a.detail)
        self.assertIn(str(jumeau.pk), a.detail)

    def test_a_same_named_property_used_only_by_another_agency_is_not_reported_to_me(self):
        jumeau = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="12 rue des lilas", organisation=None)        # orphelin hérité de la reprise
        self.dossier()
        self.dossier(owner=self.etranger, bien=jumeau)
        self.assertEqual(self.anomalies("doublon_bien"), [])


class IncoherencesTests(Base):
    def test_a_works_file_or_a_mandate_ending_before_it_starts_is_contradictory(self):
        dossier = self.dossier(date_deb=jour(6, 1), date_fin=jour(1, 1))
        mandat = self.mandat(date_deb=jour(6, 1), date_fin=jour(1, 1))
        self.dossier(date_deb=jour(1, 1), date_fin=jour(6, 1))
        self.assertEqual({a.objet_id for a in self.anomalies("dates_incoherentes")}, {str(dossier.pk), str(mandat.pk)})

    def test_the_database_already_forbids_a_lease_ending_before_it_starts_so_it_is_not_rechecked(self):
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.bail(date_debut=jour(6, 1), date_fin=jour(1, 1))

    def test_a_finished_works_file_whose_end_date_is_in_the_future_is_contradictory(self):
        futur = self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=jour(12, 24))
        self.dossier(statut="terminee", date_deb=jour(1, 1), date_fin=jour(11, 1))
        self.dossier(statut="en_cours", date_deb=jour(1, 1), date_fin=jour(12, 24))
        self.assertEqual([a.objet_id for a in self.anomalies("statut_contradictoire")], [str(futur.pk)])

    def test_a_works_reference_used_twice_in_the_agency_is_reported_once_for_the_group(self):
        a, b = self.dossier(reference_travaux="REF-1"), self.dossier(owner=self.collegue, reference_travaux="REF-1")
        self.dossier(reference_travaux="REF-2")
        (r,) = self.anomalies("reference_en_double")
        self.assertIn(str(a.pk), r.detail)
        self.assertIn(str(b.pk), r.detail)

    def test_the_same_reference_in_another_agency_is_not_a_duplicate(self):
        self.dossier(reference_travaux="REF-1")
        self.dossier(owner=self.etranger, reference_travaux="REF-1")
        self.assertEqual(self.anomalies("reference_en_double"), [])


class PerimetreEtOrdreTests(Base):
    def test_nothing_is_reported_for_anonymous_and_nothing_leaks_between_agencies(self):
        self.bail(adresse="inconnue")
        self.document(name="orphelin")
        self.assertEqual(analyser_qualite(AnonymousUser(), aujourd_hui=AUJOURDHUI), ())
        self.assertEqual(analyser_qualite(None, aujourd_hui=AUJOURDHUI), ())
        self.assertEqual(analyser_qualite(self.etranger, aujourd_hui=AUJOURDHUI), ())

    def test_a_colleague_sees_the_agency_anomalies(self):
        self.document(name="orphelin")
        self.assertEqual(self.codes(self.collegue), ["document_orphelin"])

    def test_anomalies_are_ordered_by_severity_then_code_then_identifier(self):
        self.document(name="o1")
        self.bail(adresse="inconnue")
        self.proprietaire(name="X", adress="")
        ordre = {"haute": 0, "moyenne": 1, "faible": 2}
        cles = [(ordre[a.gravite], a.code, int(a.objet_id)) for a in analyser_qualite(self.moi, aujourd_hui=AUJOURDHUI)]
        self.assertEqual(cles, sorted(cles))
        self.assertEqual(cles[0][0], 0)

    def test_a_clean_agency_has_no_anomaly(self):
        self.dossier(reference_travaux="R1", date_deb=jour(1, 1), date_fin=jour(2, 1), statut="terminee")
        self.document(bien=self.bien)
        self.proprietaire(adress="1 rue X")
        self.assertEqual(analyser_qualite(self.moi, aujourd_hui=AUJOURDHUI), ())


class VolumeTests(Base):
    def _mesure(self, n):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        for i in range(n):
            self.proprietaire(name=f"Propriétaire {i % (n // 2 or 1)}", adress="" if i % 3 == 0 else "adresse")
            self.document(name=f"Doc {n}-{i}")
            # unique par compte en base : les doublons ne peuvent exister qu'entre collègues d'une même agence
            self.dossier(owner=self.moi if i % 2 else self.collegue, reference_travaux=f"R{n}-{i // 2}")
        with CaptureQueriesContext(connection) as contexte:
            resultat = analyser_qualite(self.moi, aujourd_hui=AUJOURDHUI)
        return len(contexte), resultat

    def test_queries_stay_constant_while_the_data_grows_and_duplicates_are_still_found(self):
        petites, _ = self._mesure(4)
        grandes, resultat = self._mesure(300)
        self.assertEqual(petites, grandes)
        codes = {a.code for a in resultat}
        self.assertTrue({"doublon_proprietaire", "reference_en_double", "document_orphelin", "proprietaire_incomplet"} <= codes)
