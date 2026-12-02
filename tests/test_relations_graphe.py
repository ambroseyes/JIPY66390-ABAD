"""PIG-1 : relations immobilières lues dans les liens existants (aucune table nouvelle), toujours bornées à l'agence.

Les tables `BIEN`, `IMMEUBLE`, `PROPRIETAIRE` ne portent aucun propriétaire de ligne pour les biens : le périmètre se déduit donc de la fiche
qui RÉFÉRENCE le bien (dossier de travaux, sinistre, ordre de service, prêt, document). Un bien partagé par deux comptes n'expose jamais
les fiches de l'autre compte.
"""
import datetime
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser, User
from django.test import TestCase

from core.models import Membre, Organisation
from core.relations import (STATUTS_TRAVAUX_EN_ATTENTE, biens_lies_au_proprietaire, chronologie_du_bien, cout_des_ordres_de_service,
                            travaux_en_attente)
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_PROPRIETAIRE_locat
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_INTERVENTION, FICHE_ORDRE_SERVICE, FICHE_SINISTRE
from tests.factories import make


def jour(mois, quantieme):
    return datetime.date(2026, mois, quantieme)


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="Agence A")
        self.moi = self.membre("moi", self.agence)
        self.collegue = self.membre("collegue", self.agence)
        self.etranger = self.membre("etranger", Organisation.objects.create(nom="Agence B"))
        self.bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi)

    @staticmethod
    def membre(nom, agence):
        user = User.objects.create_user(nom, f"{nom}@x.fr")
        Membre.objects.filter(user=user).update(organisation=agence)
        return user

    def dossier(self, owner, bien=None, **champs):
        return make(FICHE_DOSSIER_TRAVAUX, owner, bien=bien or self.bien, **champs)

    def sinistre(self, owner, bien=None, **champs):
        return make(FICHE_SINISTRE, owner, bien=bien or self.bien, **champs)


class ChronologieTests(Base):
    def test_every_kind_of_event_is_listed_in_date_order_with_its_origin(self):
        dossier = self.dossier(self.moi, date_deb=jour(3, 1), date_fin=jour(3, 20), statut="en_cours")
        sinistre = self.sinistre(self.moi, date=jour(2, 10), statut="ouvert")
        intervention = make(FICHE_INTERVENTION, self.moi, dossier_travaux=dossier, sinistre=sinistre, date_interv=jour(3, 5))
        ordre = make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=dossier, sinistre=sinistre, date_creation=jour(3, 2),
                     montant_os=Decimal("100.10"))
        pret = make(FICHE_PRET_IMMOBILIER, self.moi, bien=self.bien, date_pret=jour(1, 15))

        evenements = chronologie_du_bien(self.moi, self.bien)

        self.assertEqual([(e.date, e.categorie) for e in evenements], [
            (jour(1, 15), "pret"), (jour(2, 10), "sinistre"), (jour(3, 1), "travaux_debut"), (jour(3, 2), "ordre_de_service"),
            (jour(3, 5), "intervention"), (jour(3, 20), "travaux_fin")])
        origine = {e.categorie: (e.objet, e.identifiant) for e in evenements}
        self.assertEqual(origine["pret"], ("md_finance.FICHE_PRET_IMMOBILIER", pret.pk))
        self.assertEqual(origine["sinistre"], ("md_travaux.FICHE_SINISTRE", sinistre.pk))
        self.assertEqual(origine["travaux_debut"], ("md_travaux.FICHE_DOSSIER_TRAVAUX", dossier.pk))
        self.assertEqual(origine["intervention"], ("md_travaux.FICHE_INTERVENTION", intervention.pk))
        self.assertEqual(origine["ordre_de_service"], ("md_travaux.FICHE_ORDRE_SERVICE", ordre.pk))

    def test_events_of_the_same_day_keep_the_documented_order(self):
        dossier = self.dossier(self.moi, date_deb=jour(3, 1), date_fin=jour(3, 20))
        sinistre = self.sinistre(self.moi, date=jour(2, 1))
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=dossier, sinistre=sinistre, date_creation=jour(3, 1))
        make(FICHE_INTERVENTION, self.moi, dossier_travaux=dossier, sinistre=sinistre, date_interv=jour(3, 20))
        categories = [e.categorie for e in chronologie_du_bien(self.moi, self.bien)]
        self.assertEqual(categories, ["sinistre", "travaux_debut", "ordre_de_service", "intervention", "travaux_fin"])

    def test_events_of_another_property_are_not_mixed_in(self):
        autre = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        self.sinistre(self.moi, bien=autre, date=jour(5, 5))
        self.assertEqual(chronologie_du_bien(self.moi, self.bien), ())

    def test_a_colleague_of_the_agency_sees_the_agency_records(self):
        sinistre = self.sinistre(self.moi, date=jour(2, 10))
        evenements = chronologie_du_bien(self.collegue, self.bien)
        self.assertEqual([e.identifiant for e in evenements], [sinistre.pk])

    def test_another_agency_sharing_the_same_property_row_sees_nothing_of_mine(self):
        self.sinistre(self.moi, date=jour(2, 10))
        make(FICHE_PRET_IMMOBILIER, self.moi, bien=self.bien, date_pret=jour(1, 15))
        self.assertEqual(chronologie_du_bien(self.etranger, self.bien), ())

    def test_each_agency_sees_only_its_own_records_on_a_shared_property(self):
        mien = self.sinistre(self.moi, date=jour(2, 10))
        leur = self.sinistre(self.etranger, date=jour(2, 11))
        self.assertEqual([e.identifiant for e in chronologie_du_bien(self.moi, self.bien)], [mien.pk])
        self.assertEqual([e.identifiant for e in chronologie_du_bien(self.etranger, self.bien)], [leur.pk])

    def test_an_intervention_is_hidden_when_its_parent_belongs_to_another_agency(self):
        dossier_mien = self.dossier(self.moi, date_deb=jour(3, 1), date_fin=jour(3, 20))
        sinistre_etranger = self.sinistre(self.etranger, date=jour(2, 10))
        make(FICHE_INTERVENTION, self.moi, dossier_travaux=dossier_mien, sinistre=sinistre_etranger, date_interv=jour(3, 5))
        categories = [e.categorie for e in chronologie_du_bien(self.moi, self.bien)]
        self.assertEqual(categories, ["travaux_debut", "travaux_fin"])

    def test_anonymous_and_missing_user_see_nothing(self):
        self.sinistre(self.moi, date=jour(2, 10))
        self.assertEqual(chronologie_du_bien(AnonymousUser(), self.bien), ())
        self.assertEqual(chronologie_du_bien(None, self.bien), ())


class SansBienTests(Base):
    def test_no_property_means_no_event_and_no_cost(self):
        self.sinistre(self.moi, date=jour(2, 10))
        self.assertEqual(chronologie_du_bien(self.moi, None), ())
        self.assertEqual(cout_des_ordres_de_service(self.moi, None), Decimal("0.00"))


class CoutTests(Base):
    def cout(self, user, bien=None):
        return cout_des_ordres_de_service(user, bien or self.bien)

    def test_cost_is_the_exact_decimal_sum_of_the_work_orders_of_the_property(self):
        dossier = self.dossier(self.moi)
        sinistre = self.sinistre(self.moi)
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=dossier, sinistre=sinistre, montant_os=Decimal("100.10"))
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=dossier, sinistre=sinistre, montant_os=Decimal("200.20"))
        self.assertEqual(self.cout(self.moi), Decimal("300.30"))

    def test_no_work_order_costs_zero_with_two_decimals(self):
        self.assertEqual(self.cout(self.moi), Decimal("0.00"))

    def test_other_properties_and_other_agencies_are_not_counted(self):
        autre_bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        dossier, sinistre = self.dossier(self.moi), self.sinistre(self.moi)
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=dossier, sinistre=sinistre, montant_os=Decimal("50.00"))
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=self.dossier(self.moi, bien=autre_bien),
             sinistre=self.sinistre(self.moi, bien=autre_bien), montant_os=Decimal("999.00"))
        make(FICHE_ORDRE_SERVICE, self.etranger, dossier_travaux=self.dossier(self.etranger),
             sinistre=self.sinistre(self.etranger), montant_os=Decimal("777.00"))
        self.assertEqual(self.cout(self.moi), Decimal("50.00"))
        self.assertEqual(self.cout(self.etranger), Decimal("777.00"))

    def test_a_work_order_of_mine_is_not_counted_when_one_of_its_parents_belongs_to_another_agency(self):
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=self.dossier(self.etranger), sinistre=self.sinistre(self.moi),
             montant_os=Decimal("40.00"))
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=self.dossier(self.moi), sinistre=self.sinistre(self.etranger),
             montant_os=Decimal("60.00"))
        self.assertEqual(self.cout(self.moi), Decimal("0.00"))

    def test_a_work_order_linked_through_both_the_file_and_the_claim_is_counted_once(self):
        dossier, sinistre = self.dossier(self.moi), self.sinistre(self.moi)
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=dossier, sinistre=sinistre, montant_os=Decimal("10.00"))
        self.assertEqual(self.cout(self.moi), Decimal("10.00"))

    def test_anonymous_costs_nothing(self):
        make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=self.dossier(self.moi), sinistre=self.sinistre(self.moi), montant_os=Decimal("5.00"))
        self.assertEqual(self.cout(AnonymousUser()), Decimal("0.00"))


class TravauxEnAttenteTests(Base):
    def test_only_waiting_statuses_are_returned_grouped_by_property(self):
        autre_bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi)
        a = self.dossier(self.moi, statut="en_attente")
        b = self.dossier(self.moi, statut="prevision", bien=autre_bien)
        self.dossier(self.moi, statut="en_cours")
        self.dossier(self.moi, statut="terminee")
        resultat = travaux_en_attente(self.moi)
        self.assertEqual({bien.pk: [d.pk for d in dossiers] for bien, dossiers in resultat}, {self.bien.pk: [a.pk], autre_bien.pk: [b.pk]})

    def test_the_waiting_statuses_are_the_documented_ones(self):
        self.assertEqual(set(STATUTS_TRAVAUX_EN_ATTENTE), {"prevision", "en_attente"})

    def test_a_works_file_without_property_is_not_attributed_to_any(self):
        make(FICHE_DOSSIER_TRAVAUX, self.moi, bien=None, statut="en_attente")
        self.assertEqual(travaux_en_attente(self.moi), [])

    def test_another_agency_works_are_excluded_and_colleagues_included(self):
        mien = self.dossier(self.collegue, statut="en_attente")
        self.dossier(self.etranger, statut="en_attente")
        resultat = travaux_en_attente(self.moi)
        self.assertEqual([[d.pk for d in dossiers] for _, dossiers in resultat], [[mien.pk]])


class BiensDuProprietaireTests(Base):
    def setUp(self):
        super().setUp()
        self.proprietaire = make(FICHE_PROPRIETAIRE_locat, self.moi)
        self.autre_proprietaire = make(FICHE_PROPRIETAIRE_locat, self.moi)

    def liens(self, user=None, proprietaire=None):
        return {lien.bien.pk: set(lien.sources) for lien in biens_lies_au_proprietaire(user or self.moi, proprietaire or self.proprietaire)}

    def test_properties_are_derived_from_every_record_that_links_owner_and_property(self):
        b2, b3, b4 = (make(FICHE_BIEN_LOCATIVE_locat, self.moi) for _ in range(3))
        self.dossier(self.moi, proprietaire=self.proprietaire)
        self.sinistre(self.moi, bien=b2, proprietaire=self.proprietaire)
        make(FICHE_PRET_IMMOBILIER, self.moi, bien=b3, proprio=self.proprietaire)
        make(FICHE_DOCUMENT, self.moi, bien=b4, proprietaire=self.proprietaire)
        self.assertEqual(self.liens(), {self.bien.pk: {"dossier_travaux"}, b2.pk: {"sinistre"}, b3.pk: {"pret"}, b4.pk: {"document"}})

    def test_one_property_linked_twice_lists_both_sources_once(self):
        self.dossier(self.moi, proprietaire=self.proprietaire)
        self.sinistre(self.moi, proprietaire=self.proprietaire)
        self.assertEqual(self.liens(), {self.bien.pk: {"dossier_travaux", "sinistre"}})

    def test_a_property_linked_to_another_owner_is_not_listed(self):
        self.dossier(self.moi, proprietaire=self.autre_proprietaire)
        self.assertEqual(self.liens(), {})

    def test_records_of_another_agency_never_create_a_link(self):
        self.dossier(self.etranger, proprietaire=self.proprietaire)
        self.assertEqual(self.liens(), {})

    def test_an_owner_outside_the_agency_perimeter_gives_nothing(self):
        # Un dossier de MON agence cite un propriétaire d'une autre agence : ce lien ne doit rien révéler sur ce propriétaire.
        proprietaire_ailleurs = make(FICHE_PROPRIETAIRE_locat, self.etranger)
        self.dossier(self.moi, proprietaire=proprietaire_ailleurs)
        self.assertEqual(self.liens(user=self.moi, proprietaire=proprietaire_ailleurs), {})

    def test_an_owner_without_account_gives_nothing(self):
        orphelin = make(FICHE_PROPRIETAIRE_locat, self.moi, user=None)
        self.dossier(self.moi, proprietaire=orphelin)
        self.assertEqual(self.liens(proprietaire=orphelin), {})

    def test_anonymous_gets_nothing(self):
        self.dossier(self.moi, proprietaire=self.proprietaire)
        self.assertEqual(self.liens(user=AnonymousUser()), {})
