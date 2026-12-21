"""PIG-2 : graphe des relations d'un bien. Chaque relation est CONFIRMÉE (ce que disent les liens stockés, à la lettre) ou SUGGÉRÉE
(une affirmation plus forte que les liens : propriété, bail ou mandat reliés à un bien par une adresse écrite à la main, locataire par ce bail).
Aucune relation n'est inventée ; tout est borné à l'agence de l'utilisateur ; un bien (table globale) n'est visible que si une fiche de l'agence le cite.
"""
from django.contrib.auth.models import AnonymousUser

from core.graphe import CONFIRMEE, SUGGEREE, bien_visible, biens_visibles, chronologie_etendue, normaliser, relations_du_bien
from md_locative.models import EcheanceLoyer, FICHE_BIEN_LOCATIVE_locat
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

TYPES_SUGGERES = {"proprietaire", "bail", "locataire", "mandat"}


class NormalisationTests(BaseGraphe):
    def test_text_is_compared_without_case_accents_punctuation_or_extra_spaces(self):
        self.assertEqual(normaliser("  12, Rue des  Lilas! "), normaliser("12 rue des lilas"))
        self.assertEqual(normaliser("Épinay – Résidence"), normaliser("epinay residence"))
        self.assertNotEqual(normaliser("12 rue des Lilas"), normaliser("21 rue des Lilas"))
        self.assertEqual(normaliser(None), "")


class RelationsConfirmeesTests(BaseGraphe):
    def test_every_stored_link_to_the_property_is_listed_as_confirmed_with_its_target(self):
        dossier, sinistre = self.dossier(designation="Toiture"), self.sinistre(designation="Fuite")
        pret, doc = self.pret(designation="Prêt A"), self.document(name="Diagnostic", bien=self.bien)
        relations = relations_du_bien(self.moi, self.bien)
        par_type = {}
        for r in relations:
            par_type.setdefault(r.type, []).append(r)
        for type_, fiche in (("dossier_travaux", dossier), ("sinistre", sinistre), ("pret", pret), ("document", doc)):
            with self.subTest(type=type_):
                (r,) = par_type[type_]
                self.assertEqual((r.statut, r.cible_id), (CONFIRMEE, str(fiche.pk)))
                self.assertEqual(r.cible_type, fiche._meta.label_lower)
        self.assertEqual(par_type["dossier_travaux"][0].cible_libelle, "Toiture")

    def test_works_children_are_confirmed_through_the_file_or_the_claim_of_the_property(self):
        dossier, sinistre = self.dossier(), self.sinistre()
        intervention, ordre = self.intervention(dossier, sinistre), self.ordre(dossier, sinistre)
        f = self.fournisseur()
        devis, avis = self.devis(dossier, f), self.demande_avis(dossier, f)
        par_type = self.types_des(relations_du_bien(self.moi, self.bien))
        for type_, fiche in (("intervention", intervention), ("ordre_de_service", ordre), ("devis", devis), ("demande_avis", avis)):
            with self.subTest(type=type_):
                self.assertEqual((par_type[type_].statut, par_type[type_].cible_id), (CONFIRMEE, str(fiche.pk)))

    def test_a_supplier_is_linked_with_the_exact_reason_never_as_having_done_the_work(self):
        dossier, sinistre, f = self.dossier(), self.sinistre(), self.fournisseur("Plomberie Martin")
        self.devis(dossier, f)
        self.artisan(dossier, sinistre, f)
        prestataires = [r for r in relations_du_bien(self.moi, self.bien) if r.type == "prestataire"]
        self.assertEqual({r.source for r in prestataires}, {"a remis un devis pour un dossier de travaux du bien", "est l'artisan d'un dossier de travaux du bien"})
        self.assertTrue(all(r.statut == CONFIRMEE and r.cible_libelle == "Plomberie Martin" for r in prestataires))

    def test_a_property_without_any_record_has_no_relation(self):
        autre = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.assertEqual(relations_du_bien(self.moi, autre), ())
        self.assertEqual(relations_du_bien(self.moi, None), ())


class RelationsSuggereesTests(BaseGraphe):
    def test_owner_is_suggested_from_the_records_that_cite_both_and_never_confirmed(self):
        prop = self.proprietaire(name="Mme Durand")
        self.dossier(proprietaire=prop)
        self.sinistre(proprietaire=prop)
        (r,) = [r for r in relations_du_bien(self.moi, self.bien) if r.type == "proprietaire"]
        self.assertEqual((r.statut, r.cible_id, r.cible_libelle), (SUGGEREE, str(prop.pk), "Mme Durand"))
        self.assertIn("dossier_travaux", r.source)
        self.assertIn("sinistre", r.source)

    def test_a_lease_is_suggested_when_its_address_equals_the_property_name_ignoring_case_and_accents(self):
        bail = self.bail(adresse="12, RUE des lilas")
        self.bail(adresse="45 avenue de la Gare")
        (r,) = [r for r in relations_du_bien(self.moi, self.bien) if r.type == "bail"]
        self.assertEqual((r.statut, r.cible_id), (SUGGEREE, str(bail.pk)))
        self.assertIn("adresse", r.source)

    def test_the_tenant_of_a_suggested_lease_is_suggested_too_with_the_path_explained(self):
        locataire = self.locataire(name="M. Petit")
        self.bail(locataire=locataire)
        (r,) = [r for r in relations_du_bien(self.moi, self.bien) if r.type == "locataire"]
        self.assertEqual((r.statut, r.cible_id, r.cible_libelle), (SUGGEREE, str(locataire.pk), "M. Petit"))
        self.assertIn("bail", r.source)

    def test_a_mandate_is_suggested_by_its_address(self):
        mandat = self.mandat()
        (r,) = [r for r in relations_du_bien(self.moi, self.bien) if r.type == "mandat"]
        self.assertEqual((r.statut, r.cible_id), (SUGGEREE, str(mandat.pk)))

    def test_nothing_is_suggested_without_a_real_match(self):
        self.bail(adresse="ailleurs")
        self.mandat(adresse="")
        self.assertEqual([r for r in relations_du_bien(self.moi, self.bien) if r.type in TYPES_SUGGERES], [])

    def test_an_empty_address_never_matches_a_property_with_an_empty_name(self):
        sans_nom = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="")
        self.bail(adresse="")
        self.mandat(adresse="")
        self.assertEqual(relations_du_bien(self.moi, sans_nom), ())

    def test_a_suggestion_is_never_labelled_confirmed_and_a_stored_link_never_suggested(self):
        prop = self.proprietaire()
        self.dossier(proprietaire=prop)
        self.bail(locataire=self.locataire())
        self.mandat()
        self.document(bien=self.bien)
        for r in relations_du_bien(self.moi, self.bien):
            with self.subTest(type=r.type):
                self.assertEqual(r.statut, SUGGEREE if r.type in TYPES_SUGGERES else CONFIRMEE)

    def test_confirmed_relations_come_first_then_suggested(self):
        self.dossier(proprietaire=self.proprietaire())
        self.bail()
        statuts = [r.statut for r in relations_du_bien(self.moi, self.bien)]
        self.assertEqual(statuts, sorted(statuts, key=lambda s: s != CONFIRMEE))


class IsolationTests(BaseGraphe):
    def test_another_agency_sharing_the_property_row_sees_none_of_my_relations(self):
        self.dossier(proprietaire=self.proprietaire())
        self.bail(locataire=self.locataire())
        self.document(bien=self.bien)
        self.assertEqual(relations_du_bien(self.etranger, self.bien), ())

    def test_each_agency_sees_only_its_own_relations_on_the_shared_property(self):
        mien, leur = self.dossier(designation="Mien"), self.dossier(owner=self.etranger, designation="Leur")
        self.assertEqual([r.cible_id for r in relations_du_bien(self.moi, self.bien)], [str(mien.pk)])
        self.assertEqual([r.cible_id for r in relations_du_bien(self.etranger, self.bien)], [str(leur.pk)])

    def test_a_colleague_of_the_agency_sees_the_agency_relations(self):
        d = self.dossier()
        self.assertEqual([r.cible_id for r in relations_du_bien(self.collegue, self.bien)], [str(d.pk)])

    def test_a_quote_or_intervention_of_a_foreign_file_is_never_shown(self):
        dossier_etranger = self.dossier(owner=self.etranger)
        sinistre_etranger = self.sinistre(owner=self.etranger)
        self.devis(dossier_etranger, self.fournisseur())
        self.intervention(dossier_etranger, sinistre_etranger)
        self.assertEqual(relations_du_bien(self.moi, self.bien), ())

    def test_an_owner_of_another_agency_cited_by_one_of_my_records_is_never_revealed(self):
        proprietaire_etranger = self.proprietaire(owner=self.etranger, name="Propriétaire d'une autre agence")
        self.dossier(proprietaire=proprietaire_etranger)
        self.assertEqual([r for r in relations_du_bien(self.moi, self.bien) if r.type == "proprietaire"], [])

    def test_a_tenant_of_another_agency_attached_to_my_lease_is_never_revealed(self):
        self.bail(locataire=self.locataire(owner=self.etranger, name="Locataire d'une autre agence"))
        types = [r.type for r in relations_du_bien(self.moi, self.bien)]
        self.assertIn("bail", types)
        self.assertNotIn("locataire", types)

    def test_an_intervention_is_hidden_when_only_its_claim_belongs_to_another_agency(self):
        self.intervention(self.dossier(), self.sinistre(owner=self.etranger))
        self.assertNotIn("intervention", [r.type for r in relations_du_bien(self.moi, self.bien)])

    def test_a_lease_of_another_agency_is_not_matched_to_my_property(self):
        self.bail(owner=self.etranger)
        self.assertEqual(relations_du_bien(self.moi, self.bien), ())

    def test_anonymous_and_missing_users_see_nothing(self):
        self.dossier()
        for qui in (AnonymousUser(), None):
            self.assertEqual(relations_du_bien(qui, self.bien), ())
            self.assertFalse(bien_visible(qui, self.bien))


class VisibiliteTests(BaseGraphe):
    def test_a_property_is_visible_to_its_own_agency_and_to_others_only_when_a_record_of_theirs_cites_it(self):
        # L1 pilote : un bien appartient à une agence (référentiel B) ; le sien est visible sans fiche qui le cite, celui d'une autre ne l'est jamais sans citation.
        etranger_bien = make(FICHE_BIEN_LOCATIVE_locat, self.etranger)
        self.assertTrue(bien_visible(self.moi, self.bien))
        self.assertTrue(bien_visible(self.collegue, self.bien))
        self.assertFalse(bien_visible(self.etranger, self.bien))
        self.assertFalse(bien_visible(self.moi, etranger_bien))
        self.assertEqual(list(biens_visibles(self.moi)), [self.bien])
        self.document(owner=self.etranger, bien=self.bien)
        self.assertTrue(bien_visible(self.etranger, self.bien), "cité par une fiche de son agence : relation historique conservée")

    def test_every_kind_of_record_makes_a_property_visible(self):
        for creer in (self.dossier, self.sinistre, self.pret):
            bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
            creer(bien=bien)
            self.assertTrue(bien_visible(self.moi, bien), creer.__name__)


class ChronologieEtendueTests(BaseGraphe):
    def test_stored_events_stay_confirmed_and_text_matched_ones_are_flagged_suggested(self):
        self.sinistre(date=jour(2, 10))
        bail = self.bail(date_debut=jour(1, 5), date_fin=jour(12, 31))
        self.mandat(date_deb=jour(1, 2), date_fin=jour(6, 30))
        self.echeance_loyer(bail, date_dernier_reglement=jour(3, 3))
        evenements = chronologie_etendue(self.moi, self.bien)
        statuts = {e.categorie: e.statut_relation for e in evenements}
        self.assertEqual(statuts["sinistre"], CONFIRMEE)
        for categorie in ("bail_debut", "bail_fin", "mandat_debut", "mandat_fin", "paiement"):
            with self.subTest(categorie=categorie):
                self.assertEqual(statuts[categorie], SUGGEREE)
        self.assertEqual([e.date for e in evenements], sorted(e.date for e in evenements))

    def test_an_unpaid_installment_is_not_a_payment_event(self):
        bail = self.bail()
        self.echeance_loyer(bail, date_dernier_reglement=None)
        self.assertNotIn("paiement", [e.categorie for e in chronologie_etendue(self.moi, self.bien)])

    def test_a_payment_recorded_by_another_agency_against_my_lease_is_not_shown(self):
        bail = self.bail()
        make(EcheanceLoyer, self.etranger, bail=bail, date_dernier_reglement=jour(3, 3))
        self.assertNotIn("paiement", [e.categorie for e in chronologie_etendue(self.moi, self.bien)])

    def test_foreign_leases_and_payments_never_appear(self):
        autre = self.bail(owner=self.etranger)
        self.echeance_loyer(autre, date_dernier_reglement=jour(3, 3))
        self.assertEqual(chronologie_etendue(self.moi, self.bien), ())


class VolumeTests(BaseGraphe):
    def _requetes(self, taille):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation=f"Bien volumineux {taille}")
        f = self.fournisseur(f"Fournisseur {taille}")
        for i in range(taille):
            dossier, sinistre = self.dossier(bien=bien), self.sinistre(bien=bien)
            self.devis(dossier, f)
            self.intervention(dossier, sinistre)
            self.document(bien=bien)
        with CaptureQueriesContext(connection) as contexte:
            relations = relations_du_bien(self.moi, bien)
        return len(contexte), len(relations)

    def test_the_number_of_queries_does_not_grow_with_the_number_of_records(self):
        petit_requetes, petit = self._requetes(2)
        grand_requetes, grand = self._requetes(60)
        self.assertEqual(petit_requetes, grand_requetes, "une requête par type de relation, jamais une par fiche")
        self.assertGreater(grand, petit * 10)
        self.assertLessEqual(grand_requetes, 20)
