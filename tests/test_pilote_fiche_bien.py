"""L1 pilote, INV-01/03/08 : fiche bien à 360° — contexte, solde et origine de chaque montant, pièces et échéances de conformité, prochaine action autorisée.

Le solde vient du journal des règlements (jamais d'un texte saisi) ; chaque montant renvoie à son explication (INV-14). Le lien bail-bien reste « suggéré »
(adresse écrite). Les pièces et échéances d'une autre agence n'apparaissent jamais.
"""
import datetime
from decimal import Decimal

from django.core.files.base import ContentFile
from django.urls import reverse

from core.fiche_bien import situation_du_bien
from core.graphe import biens_visibles
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import EcheanceLoyer, FICHE_BIEN_LOCATIVE_locat
from md_locative.reglements import enregistrer_reglement
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

AUJOURDHUI = datetime.date(2026, 12, 15)


class BaseFiche(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.bail_a = self.bail(designation="Bail Lilas")
        self.echeance = make(EcheanceLoyer, self.moi, bail=self.bail_a, numero=1, montant=Decimal("1250.00"), montant_regle=Decimal("0.00"),
                             date_echeance=jour(11, 1))
        enregistrer_reglement(self.echeance.pk, Decimal("800.00"), jour(11, 5), "banque-001", self.moi, AUJOURDHUI)

    def piece_de_conformite(self, owner=None, bien=None, **champs):
        echeance = make(EcheanceConformite, owner or self.moi, intitule="Diagnostic électricité", date_echeance=jour(11, 20))
        document = make(FICHE_DOCUMENT, owner or self.moi, name="diag-elec.pdf", bien=bien or self.bien)
        FICHE_DOCUMENT.objects.filter(pk=document.pk).update(echeance_conformite=echeance)
        return echeance, document


class SituationTests(BaseFiche):
    def test_a_property_of_the_agency_is_visible_even_when_no_other_record_cites_it(self):
        self.assertTrue(biens_visibles(self.moi).filter(pk=self.bien.pk).exists())
        self.assertFalse(biens_visibles(self.etranger).filter(pk=self.bien.pk).exists())

    def test_the_balance_comes_from_the_journal_with_its_origin(self):
        s = situation_du_bien(self.moi, self.bien, AUJOURDHUI)
        self.assertEqual((s.du, s.regle, s.reste, s.arriere), (Decimal("1250.00"), Decimal("800.00"), Decimal("450.00"), Decimal("450.00")))
        ligne = s.baux[0].echeances[0]
        self.assertEqual(ligne.reste, Decimal("450.00"))
        self.assertEqual(ligne.url_explication, reverse("solde_loyer", args=[self.echeance.pk]))
        self.assertTrue(s.baux[0].relation_suggeree)

    def test_a_settled_due_date_is_not_listed_as_open(self):
        enregistrer_reglement(self.echeance.pk, Decimal("450.00"), jour(12, 9), "banque-002", self.moi, AUJOURDHUI)
        s = situation_du_bien(self.moi, self.bien, AUJOURDHUI)
        self.assertEqual((s.reste, s.arriere), (Decimal("0.00"), Decimal("0.00")))
        self.assertEqual(s.baux[0].echeances, ())

    def test_the_next_action_is_the_reminder_for_a_writer_and_the_explanation_for_a_reader(self):
        ecriture = situation_du_bien(self.moi, self.bien, AUJOURDHUI).prochaine_action
        lecture = situation_du_bien(self.lecteur, self.bien, AUJOURDHUI).prochaine_action
        self.assertEqual(ecriture.url, reverse("liste_relances"))
        self.assertEqual(lecture.url, reverse("solde_loyer", args=[self.echeance.pk]))

    def test_no_pending_item_means_no_action_and_no_invented_one(self):
        enregistrer_reglement(self.echeance.pk, Decimal("450.00"), jour(12, 9), "banque-002", self.moi, AUJOURDHUI)
        self.assertIsNone(situation_du_bien(self.moi, self.bien, AUJOURDHUI).prochaine_action)

    def test_conformity_pieces_and_due_dates_linked_to_the_property_are_listed(self):
        echeance, document = self.piece_de_conformite()
        s = situation_du_bien(self.moi, self.bien, AUJOURDHUI)
        self.assertEqual([p.nom for p in s.pieces], ["diag-elec.pdf"])
        self.assertEqual([c.echeance.pk for c in s.conformite], [echeance.pk])
        self.assertEqual(s.conformite[0].statut, EcheanceConformite.EN_RETARD)

    def test_an_overdue_conformity_due_date_is_the_action_when_no_rent_is_pending(self):
        enregistrer_reglement(self.echeance.pk, Decimal("450.00"), jour(12, 9), "banque-002", self.moi, AUJOURDHUI)
        echeance, _ = self.piece_de_conformite()
        action = situation_du_bien(self.moi, self.bien, AUJOURDHUI).prochaine_action
        self.assertEqual(action.url, reverse("detail_echeance_conformite", args=[echeance.pk]))

    def test_another_agency_gets_nothing(self):
        self.piece_de_conformite()
        s = situation_du_bien(self.etranger, self.bien, AUJOURDHUI)
        self.assertIsNone(s)


class VueTests(BaseFiche):
    def test_the_page_shows_the_balance_the_explanation_link_and_the_pieces(self):
        self.piece_de_conformite()
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("graphe_bien", args=[self.bien.pk])).content.decode()
        for attendu in ("450,00", reverse("solde_loyer", args=[self.echeance.pk]), "diag-elec.pdf", "Diagnostic électricité", "Prochaine action"):
            self.assertIn(attendu, contenu)

    def test_another_agency_gets_a_404_and_no_figure(self):
        self.client.force_login(self.etranger)
        reponse = self.client.get(reverse("graphe_bien", args=[self.bien.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertNotIn("450", reponse.content.decode())

    def test_the_property_list_links_to_the_360_sheet(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("liste_biens")).content.decode()
        self.assertIn(reverse("graphe_bien", args=[self.bien.pk]), contenu)
